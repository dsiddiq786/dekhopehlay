#!/usr/bin/env python3
"""
Fake AR GLB Generator v2

Creates a 2.5D "photoreal" GLB from a single image.
Fixes from v1:
- Background removal using rembg
- Mask-weighted depth (no background curl)
- Border pinning to prevent edge warping
- Perfect UV alignment
- RGBA cutout texture

Usage:
    python generate_glb.py --input burger.jpg --output burger.glb
"""

import argparse
import sys
import os
from pathlib import Path
import numpy as np
from PIL import Image, ImageEnhance, ImageFilter
import io
import struct
import json
from scipy import ndimage

# Check for GPU
try:
    import torch
    HAS_TORCH = True
    DEVICE = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"[INFO] PyTorch available, using device: {DEVICE}")
except ImportError:
    HAS_TORCH = False
    DEVICE = "cpu"
    print("[WARN] PyTorch not available")

# Check for rembg
try:
    from rembg import remove as remove_bg
    HAS_REMBG = True
    print("[INFO] rembg available for background removal")
except ImportError:
    HAS_REMBG = False
    print("[WARN] rembg not available, will skip background removal")


def remove_background(img: Image.Image) -> tuple:
    """
    Remove background from image using rembg (U2Net).
    
    Returns:
        (rgba_cutout, mask) - both as PIL Images
    """
    if not HAS_REMBG:
        # Fallback: create a simple center-weighted mask
        print("[WARN] Using fallback mask (no rembg)")
        w, h = img.size
        mask = Image.new('L', (w, h), 255)
        rgba = img.convert('RGBA')
        return rgba, mask
    
    print("[INFO] Removing background with rembg...")
    
    # Remove background - returns RGBA image
    rgba = remove_bg(img)
    
    # Extract alpha channel as mask
    if rgba.mode == 'RGBA':
        mask = rgba.split()[3]
    else:
        mask = Image.new('L', rgba.size, 255)
    
    return rgba, mask


def create_border_falloff(shape: tuple, margin_percent: float = 0.05) -> np.ndarray:
    """
    Create a soft falloff mask that pins edges to zero.
    
    Args:
        shape: (height, width)
        margin_percent: percentage of image to use as border margin
        
    Returns:
        np.ndarray with 1.0 in center, 0.0 at edges, smooth transition
    """
    h, w = shape
    margin_h = int(h * margin_percent)
    margin_w = int(w * margin_percent)
    
    # Ensure minimum margin
    margin_h = max(margin_h, 3)
    margin_w = max(margin_w, 3)
    
    # Create distance-from-edge map
    mask = np.ones((h, w), dtype=np.float32)
    
    # Top edge falloff
    for i in range(margin_h):
        mask[i, :] = i / margin_h
    
    # Bottom edge falloff
    for i in range(margin_h):
        factor = i / margin_h
        mask[h - 1 - i, :] = np.minimum(mask[h - 1 - i, :], factor)
    
    # Left edge falloff
    for j in range(margin_w):
        mask[:, j] = mask[:, j] * (j / margin_w)
    
    # Right edge falloff
    for j in range(margin_w):
        mask[:, w - 1 - j] = mask[:, w - 1 - j] * (j / margin_w)
    
    # Smooth the mask
    mask = ndimage.gaussian_filter(mask, sigma=2)
    
    return mask


def estimate_depth_midas(img: Image.Image) -> np.ndarray:
    """
    Estimate depth using MiDaS model.
    Returns normalized depth map (0-1, higher = closer).
    """
    import torch
    
    print("[INFO] Loading MiDaS model...")
    
    try:
        midas = torch.hub.load("intel-isl/MiDaS", "MiDaS_small", trust_repo=True)
    except Exception as e:
        print(f"[WARN] Failed to load MiDaS: {e}")
        return estimate_depth_fallback(img)
    
    midas.to(DEVICE)
    midas.eval()
    
    # Load transforms
    midas_transforms = torch.hub.load("intel-isl/MiDaS", "transforms", trust_repo=True)
    transform = midas_transforms.small_transform
    
    # Convert PIL to numpy
    img_np = np.array(img.convert('RGB'))
    
    # Transform
    input_batch = transform(img_np).to(DEVICE)
    
    # Predict
    print("[INFO] Estimating depth...")
    with torch.no_grad():
        prediction = midas(input_batch)
        prediction = torch.nn.functional.interpolate(
            prediction.unsqueeze(1),
            size=img_np.shape[:2],
            mode="bicubic",
            align_corners=False,
        ).squeeze()
    
    depth = prediction.cpu().numpy()
    
    # Normalize to 0-1
    depth_min = depth.min()
    depth_max = depth.max()
    if depth_max - depth_min > 0:
        depth = (depth - depth_min) / (depth_max - depth_min)
    else:
        depth = np.zeros_like(depth)
    
    return depth


def estimate_depth_fallback(img: Image.Image) -> np.ndarray:
    """
    Simple fallback depth estimation.
    """
    print("[INFO] Using fallback depth estimation")
    
    gray = img.convert('L')
    gray_np = np.array(gray, dtype=np.float32) / 255.0
    
    h, w = gray_np.shape
    y, x = np.ogrid[:h, :w]
    center_y, center_x = h / 2, w / 2
    
    dist = np.sqrt((x - center_x)**2 + (y - center_y)**2)
    dist = dist / dist.max()
    
    depth = 1.0 - dist * 0.3
    depth = depth * 0.7 + gray_np * 0.3
    depth = (depth - depth.min()) / (depth.max() - depth.min() + 1e-6)
    
    return depth


def process_depth_with_mask(
    depth: np.ndarray,
    mask: np.ndarray,
    depth_strength: float = 0.02,
    border_margin: float = 0.03,
) -> np.ndarray:
    """
    Process depth map with mask weighting and border pinning.
    
    This is the KEY fix for preventing curl and smear:
    1. Apply mask to limit depth to foreground only
    2. Add border falloff to pin edges
    3. Recenter depth around median
    4. Apply conservative strength
    
    Args:
        depth: Raw depth map (H, W), 0-1
        mask: Foreground mask (H, W), 0-1
        depth_strength: Displacement strength (0.01-0.05)
        border_margin: Border falloff margin (0.02-0.05)
    
    Returns:
        Processed depth ready for displacement
    """
    # Ensure same shape
    if depth.shape != mask.shape:
        print(f"[WARN] Depth shape {depth.shape} != mask shape {mask.shape}, resizing mask")
        mask_img = Image.fromarray((mask * 255).astype(np.uint8))
        mask_img = mask_img.resize((depth.shape[1], depth.shape[0]), Image.LANCZOS)
        mask = np.array(mask_img, dtype=np.float32) / 255.0
    
    # Normalize mask to 0-1
    mask = mask.astype(np.float32)
    if mask.max() > 1:
        mask = mask / 255.0
    
    # Smooth the depth to reduce noise
    depth_smooth = ndimage.gaussian_filter(depth, sigma=1.5)
    
    # Apply foreground mask (background becomes 0)
    depth_masked = depth_smooth * mask
    
    # Create border falloff to pin edges
    border_falloff = create_border_falloff(depth.shape, border_margin)
    
    # Combine mask with border falloff
    combined_mask = mask * border_falloff
    
    # Feather the mask edges
    combined_mask = ndimage.gaussian_filter(combined_mask, sigma=2)
    
    # Apply combined mask to depth
    depth_final = depth_smooth * combined_mask
    
    # Recenter: subtract median of foreground region
    foreground_pixels = depth_final[combined_mask > 0.5]
    if len(foreground_pixels) > 0:
        median_depth = np.median(foreground_pixels)
        depth_final = depth_final - median_depth * combined_mask
    
    # Clamp to reasonable range
    p05 = np.percentile(depth_final[combined_mask > 0.1], 5) if np.any(combined_mask > 0.1) else 0
    p95 = np.percentile(depth_final[combined_mask > 0.1], 95) if np.any(combined_mask > 0.1) else 1
    depth_final = np.clip(depth_final, p05, p95)
    
    # Renormalize to 0-1
    if depth_final.max() - depth_final.min() > 0:
        depth_final = (depth_final - depth_final.min()) / (depth_final.max() - depth_final.min())
    
    # Apply strength multiplier
    depth_final = depth_final * depth_strength
    
    print(f"[INFO] Depth processed: range [{depth_final.min():.4f}, {depth_final.max():.4f}]")
    
    return depth_final


def create_mesh_from_depth(
    depth: np.ndarray,
    img: Image.Image,
    mesh_resolution: int = 100,
) -> tuple:
    """
    Create a mesh from processed depth map.
    
    CRITICAL FIXES:
    - Perfect UV alignment (1:1 mapping)
    - Aspect ratio preserved
    - Displacement from processed depth
    
    Args:
        depth: Processed depth map (already scaled)
        img: RGBA image for texture
        mesh_resolution: Grid resolution
    
    Returns:
        vertices, faces, uvs, texture_data
    """
    h, w = depth.shape
    img_w, img_h = img.size
    
    # Calculate aspect ratio
    aspect = w / h
    
    # Grid dimensions - match image aspect
    grid_w = mesh_resolution
    grid_h = max(2, int(mesh_resolution / aspect))
    
    print(f"[INFO] Creating mesh: {grid_w}x{grid_h} grid for {w}x{h} image")
    
    # Generate vertices with EXACT UV alignment
    vertices = []
    uvs = []
    
    for j in range(grid_h):
        for i in range(grid_w):
            # UV coordinates (0-1) - EXACT mapping
            u = i / (grid_w - 1)
            v = 1.0 - j / (grid_h - 1)  # Flip V for OpenGL
            
            # Sample depth at EXACT UV position
            depth_x = int(u * (w - 1))
            depth_y = int((1 - v) * (h - 1))
            depth_x = min(depth_x, w - 1)
            depth_y = min(depth_y, h - 1)
            d = depth[depth_y, depth_x]
            
            # World position - flat plane with depth displacement
            # Scale to reasonable size (~10cm for food item)
            scale = 0.1
            x = (u - 0.5) * aspect * scale
            z = (v - 0.5) * scale
            y = d  # Depth is already scaled by process_depth_with_mask
            
            vertices.append([x, y, z])
            uvs.append([u, v])
    
    vertices = np.array(vertices, dtype=np.float32)
    uvs = np.array(uvs, dtype=np.float32)
    
    # Generate faces (triangles)
    faces = []
    for j in range(grid_h - 1):
        for i in range(grid_w - 1):
            v0 = j * grid_w + i
            v1 = v0 + 1
            v2 = v0 + grid_w
            v3 = v2 + 1
            
            # Two triangles per quad
            faces.append([v0, v2, v1])
            faces.append([v1, v2, v3])
    
    faces = np.array(faces, dtype=np.uint32)
    
    # Ensure image is RGBA for transparency
    if img.mode != 'RGBA':
        img = img.convert('RGBA')
    
    # Save texture as PNG
    texture_buffer = io.BytesIO()
    img.save(texture_buffer, format='PNG')
    texture_data = texture_buffer.getvalue()
    
    return vertices, faces, uvs, texture_data


def create_glb(
    vertices: np.ndarray,
    faces: np.ndarray,
    uvs: np.ndarray,
    texture_data: bytes,
    output_path: str,
) -> int:
    """
    Create GLB file with proper material settings.
    """
    print(f"[INFO] Creating GLB: {len(vertices)} vertices, {len(faces)} triangles")
    
    # Binary data
    vertices_bytes = vertices.astype(np.float32).tobytes()
    uvs_bytes = uvs.astype(np.float32).tobytes()
    indices_bytes = faces.astype(np.uint32).tobytes()
    
    # Offsets
    vertex_offset = 0
    vertex_length = len(vertices_bytes)
    
    uv_offset = vertex_length
    uv_length = len(uvs_bytes)
    
    index_offset = uv_offset + uv_length
    index_length = len(indices_bytes)
    
    texture_offset = index_offset + index_length
    texture_length = len(texture_data)
    
    # Alignment
    total_bin_length = texture_offset + texture_length
    padding = (4 - (total_bin_length % 4)) % 4
    total_bin_length += padding
    
    # Bounding box
    min_pos = vertices.min(axis=0).tolist()
    max_pos = vertices.max(axis=0).tolist()
    
    # glTF JSON
    gltf = {
        "asset": {"version": "2.0", "generator": "FakeAR Generator v2"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0, "name": "FakeAR_Mesh"}],
        "meshes": [{
            "primitives": [{
                "attributes": {"POSITION": 0, "TEXCOORD_0": 1},
                "indices": 2,
                "material": 0
            }]
        }],
        "materials": [{
            "pbrMetallicRoughness": {
                "baseColorTexture": {"index": 0},
                "metallicFactor": 0.0,
                "roughnessFactor": 0.7
            },
            "alphaMode": "BLEND",  # Enable transparency
            "doubleSided": True,
            "name": "FakeAR_Material"
        }],
        "textures": [{"sampler": 0, "source": 0}],
        "images": [{"bufferView": 3, "mimeType": "image/png"}],
        "samplers": [{
            "magFilter": 9729,
            "minFilter": 9987,
            "wrapS": 33071,
            "wrapT": 33071
        }],
        "accessors": [
            {
                "bufferView": 0,
                "componentType": 5126,
                "count": len(vertices),
                "type": "VEC3",
                "min": min_pos,
                "max": max_pos
            },
            {
                "bufferView": 1,
                "componentType": 5126,
                "count": len(uvs),
                "type": "VEC2"
            },
            {
                "bufferView": 2,
                "componentType": 5125,
                "count": len(faces) * 3,
                "type": "SCALAR"
            }
        ],
        "bufferViews": [
            {"buffer": 0, "byteOffset": vertex_offset, "byteLength": vertex_length, "target": 34962},
            {"buffer": 0, "byteOffset": uv_offset, "byteLength": uv_length, "target": 34962},
            {"buffer": 0, "byteOffset": index_offset, "byteLength": index_length, "target": 34963},
            {"buffer": 0, "byteOffset": texture_offset, "byteLength": texture_length}
        ],
        "buffers": [{"byteLength": total_bin_length}]
    }
    
    # Encode JSON
    json_str = json.dumps(gltf, separators=(',', ':'))
    json_bytes = json_str.encode('utf-8')
    json_padding = (4 - (len(json_bytes) % 4)) % 4
    json_bytes += b' ' * json_padding
    
    # Binary chunk
    bin_data = vertices_bytes + uvs_bytes + indices_bytes + texture_data + b'\x00' * padding
    
    # GLB
    total_length = 12 + 8 + len(json_bytes) + 8 + len(bin_data)
    header = struct.pack('<III', 0x46546C67, 2, total_length)
    json_chunk_header = struct.pack('<II', len(json_bytes), 0x4E4F534A)
    bin_chunk_header = struct.pack('<II', len(bin_data), 0x004E4942)
    
    with open(output_path, 'wb') as f:
        f.write(header)
        f.write(json_chunk_header)
        f.write(json_bytes)
        f.write(bin_chunk_header)
        f.write(bin_data)
    
    print(f"[INFO] GLB saved: {output_path} ({total_length} bytes)")
    return total_length


def generate_fake_ar_glb(
    input_path: str,
    output_path: str,
    target_size: int = 512,
    depth_strength: float = 0.015,
    mesh_resolution: int = 100,
    border_margin: float = 0.03,
) -> dict:
    """
    Generate Fake AR GLB from image with all fixes applied.
    """
    print(f"\n{'='*60}")
    print("FAKE AR GLB GENERATOR v2")
    print(f"{'='*60}")
    print(f"Input:  {input_path}")
    print(f"Output: {output_path}")
    print(f"Depth strength: {depth_strength}")
    print(f"Border margin: {border_margin}")
    print(f"{'='*60}\n")
    
    # Create output directory
    output_dir = os.path.dirname(output_path)
    if output_dir:
        os.makedirs(output_dir, exist_ok=True)
    
    # Load image
    print("[INFO] Loading image...")
    img = Image.open(input_path)
    original_size = img.size
    print(f"[INFO] Original size: {original_size}")
    
    # Convert to RGB for processing
    if img.mode != 'RGB':
        img_rgb = img.convert('RGB')
    else:
        img_rgb = img
    
    # Resize if needed (but maintain aspect ratio)
    w, h = img_rgb.size
    if max(w, h) > target_size:
        if w > h:
            new_w = target_size
            new_h = int(h * target_size / w)
        else:
            new_h = target_size
            new_w = int(w * target_size / h)
        img_rgb = img_rgb.resize((new_w, new_h), Image.LANCZOS)
    
    processed_size = img_rgb.size
    print(f"[INFO] Processed size: {processed_size}")
    
    # Step 1: Remove background
    print("\n[STEP 1] Background removal...")
    rgba_cutout, mask = remove_background(img_rgb)
    
    # Save cutout and mask
    base_name = output_path.replace('.glb', '')
    cutout_path = f"{base_name}_cutout.png"
    mask_path = f"{base_name}_mask.png"
    
    rgba_cutout.save(cutout_path)
    mask.save(mask_path)
    print(f"[INFO] Cutout saved: {cutout_path}")
    print(f"[INFO] Mask saved: {mask_path}")
    
    # Step 2: Estimate depth
    print("\n[STEP 2] Depth estimation...")
    if HAS_TORCH:
        depth_raw = estimate_depth_midas(img_rgb)
    else:
        depth_raw = estimate_depth_fallback(img_rgb)
    
    print(f"[INFO] Raw depth shape: {depth_raw.shape}")
    
    # Save raw depth
    depth_raw_path = f"{base_name}_depth_raw.png"
    depth_raw_vis = Image.fromarray((depth_raw * 255).astype(np.uint8))
    depth_raw_vis.save(depth_raw_path)
    print(f"[INFO] Raw depth saved: {depth_raw_path}")
    
    # Step 3: Process depth with mask
    print("\n[STEP 3] Processing depth with mask...")
    mask_np = np.array(mask, dtype=np.float32)
    if mask_np.max() > 1:
        mask_np = mask_np / 255.0
    
    depth_processed = process_depth_with_mask(
        depth_raw,
        mask_np,
        depth_strength=depth_strength,
        border_margin=border_margin,
    )
    
    # Save processed depth
    depth_path = f"{base_name}_depth.png"
    # Scale for visualization
    depth_vis = (depth_processed - depth_processed.min()) / (depth_processed.max() - depth_processed.min() + 1e-6)
    depth_vis = Image.fromarray((depth_vis * 255).astype(np.uint8))
    depth_vis.save(depth_path)
    print(f"[INFO] Processed depth saved: {depth_path}")
    
    # Step 4: Create mesh
    print("\n[STEP 4] Creating mesh...")
    vertices, faces, uvs, texture_data = create_mesh_from_depth(
        depth_processed,
        rgba_cutout,  # Use RGBA cutout for transparency
        mesh_resolution,
    )
    
    # Step 5: Export GLB
    print("\n[STEP 5] Exporting GLB...")
    glb_size = create_glb(vertices, faces, uvs, texture_data, output_path)
    
    print(f"\n{'='*60}")
    print("GENERATION COMPLETE")
    print(f"{'='*60}")
    print(f"Output: {output_path}")
    print(f"Size: {glb_size / 1024:.1f} KB")
    print(f"Vertices: {len(vertices)}")
    print(f"Triangles: {len(faces)}")
    print(f"{'='*60}\n")
    
    return {
        "input": input_path,
        "output": output_path,
        "original_size": original_size,
        "processed_size": processed_size,
        "glb_size_bytes": glb_size,
        "vertex_count": len(vertices),
        "triangle_count": len(faces),
        "cutout_path": cutout_path,
        "mask_path": mask_path,
        "depth_path": depth_path,
        "depth_raw_path": depth_raw_path,
    }


def main():
    parser = argparse.ArgumentParser(description="Generate Fake AR GLB from image (v2)")
    parser.add_argument("--input", "-i", required=True, help="Input image path")
    parser.add_argument("--output", "-o", required=True, help="Output GLB path")
    parser.add_argument("--size", "-s", type=int, default=512, help="Target size (default: 512)")
    parser.add_argument("--depth", "-d", type=float, default=0.015, help="Depth strength (default: 0.015)")
    parser.add_argument("--resolution", "-r", type=int, default=100, help="Mesh resolution (default: 100)")
    parser.add_argument("--border", "-b", type=float, default=0.03, help="Border margin (default: 0.03)")
    
    args = parser.parse_args()
    
    if not os.path.exists(args.input):
        print(f"[ERROR] Input file not found: {args.input}")
        sys.exit(1)
    
    result = generate_fake_ar_glb(
        input_path=args.input,
        output_path=args.output,
        target_size=args.size,
        depth_strength=args.depth,
        mesh_resolution=args.resolution,
        border_margin=args.border,
    )
    
    print("Result:", json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
