#!/usr/bin/env python3
"""
Fake AR Level 1: Pixel-Perfect Billboard

Creates a simple textured quad GLB from RGBA cutout.
NO depth, NO displacement, NO lighting - just the image on a plane.

Usage:
    python generate_billboard.py --input cutout.png --output billboard.glb
"""

import argparse
import sys
import os
import numpy as np
from PIL import Image
import io
import struct
import json


def create_billboard_glb(
    input_path: str,
    output_path: str,
    target_height: float = 0.12,  # 12cm default for food
) -> dict:
    """
    Create a pixel-perfect billboard GLB.
    
    Args:
        input_path: RGBA cutout image
        output_path: Output GLB path
        target_height: Real-world height in meters
    """
    print(f"\n{'='*60}")
    print("FAKE AR LEVEL 1: PIXEL-PERFECT BILLBOARD")
    print(f"{'='*60}")
    print(f"Input:  {input_path}")
    print(f"Output: {output_path}")
    print(f"Target height: {target_height}m")
    print(f"{'='*60}\n")
    
    # Create output directory
    output_dir = os.path.dirname(output_path)
    if output_dir:
        os.makedirs(output_dir, exist_ok=True)
    
    # Load image
    print("[INFO] Loading image...")
    img = Image.open(input_path)
    
    # Ensure RGBA
    if img.mode != 'RGBA':
        print(f"[INFO] Converting {img.mode} to RGBA")
        img = img.convert('RGBA')
    
    img_w, img_h = img.size
    aspect = img_w / img_h
    print(f"[INFO] Image: {img_w}x{img_h}, aspect: {aspect:.3f}")
    
    # Calculate real-world dimensions
    height = target_height
    width = height * aspect
    print(f"[INFO] Real size: {width*100:.1f}cm x {height*100:.1f}cm")
    
    # Create quad vertices
    # Pivot at BOTTOM CENTER (y=0 at bottom, object stands on table)
    half_w = width / 2
    
    # 4 vertices: bottom-left, bottom-right, top-left, top-right
    # Plane in XY plane, facing +Z (normal toward camera)
    # Pivot at bottom-center (y=0 is ground)
    vertices = np.array([
        [-half_w, 0.0, 0.0],      # 0: bottom-left
        [ half_w, 0.0, 0.0],      # 1: bottom-right
        [-half_w, height, 0.0],   # 2: top-left
        [ half_w, height, 0.0],   # 3: top-right
    ], dtype=np.float32)
    
    # UV coordinates - glTF UV origin is TOP-LEFT (V=0 at top, V=1 at bottom)
    # So we need to flip V: image top -> V=0, image bottom -> V=1
    uvs = np.array([
        [0.0, 1.0],  # 0: bottom-left vertex -> bottom-left of image (u=0, v=1)
        [1.0, 1.0],  # 1: bottom-right vertex -> bottom-right of image (u=1, v=1)
        [0.0, 0.0],  # 2: top-left vertex -> top-left of image (u=0, v=0)
        [1.0, 0.0],  # 3: top-right vertex -> top-right of image (u=1, v=0)
    ], dtype=np.float32)
    
    # Normals (all pointing +Z, toward camera)
    normals = np.array([
        [0.0, 0.0, 1.0],
        [0.0, 0.0, 1.0],
        [0.0, 0.0, 1.0],
        [0.0, 0.0, 1.0],
    ], dtype=np.float32)
    
    # Two triangles forming the quad
    # Counter-clockwise winding for front face
    indices = np.array([
        0, 1, 2,  # bottom-left, bottom-right, top-left
        2, 1, 3,  # top-left, bottom-right, top-right
    ], dtype=np.uint16)
    
    print(f"[INFO] Quad: 4 vertices, 2 triangles")
    
    # Encode texture as PNG
    print("[INFO] Encoding texture...")
    texture_buffer = io.BytesIO()
    img.save(texture_buffer, format='PNG', optimize=True)
    texture_data = texture_buffer.getvalue()
    print(f"[INFO] Texture: {len(texture_data) / 1024:.1f} KB")
    
    # Build binary buffer
    vertices_bytes = vertices.tobytes()
    normals_bytes = normals.tobytes()
    uvs_bytes = uvs.tobytes()
    indices_bytes = indices.tobytes()
    
    # Calculate offsets (4-byte aligned)
    def align4(n):
        return (n + 3) & ~3
    
    vertex_offset = 0
    vertex_length = len(vertices_bytes)
    
    normal_offset = align4(vertex_offset + vertex_length)
    normal_padding = normal_offset - (vertex_offset + vertex_length)
    normal_length = len(normals_bytes)
    
    uv_offset = align4(normal_offset + normal_length)
    uv_padding = uv_offset - (normal_offset + normal_length)
    uv_length = len(uvs_bytes)
    
    index_offset = align4(uv_offset + uv_length)
    index_padding = index_offset - (uv_offset + uv_length)
    index_length = len(indices_bytes)
    
    texture_offset = align4(index_offset + index_length)
    texture_padding = texture_offset - (index_offset + index_length)
    texture_length = len(texture_data)
    
    total_bin_length = texture_offset + texture_length
    final_padding = (4 - (total_bin_length % 4)) % 4
    total_bin_length += final_padding
    
    # Bounding box
    min_pos = vertices.min(axis=0).tolist()
    max_pos = vertices.max(axis=0).tolist()
    
    # glTF JSON with KHR_materials_unlit
    gltf = {
        "asset": {
            "version": "2.0",
            "generator": "FakeAR Billboard Generator"
        },
        "extensionsUsed": ["KHR_materials_unlit"],
        "scene": 0,
        "scenes": [{"nodes": [0], "name": "Scene"}],
        "nodes": [{
            "mesh": 0,
            "name": "Billboard"
        }],
        "meshes": [{
            "primitives": [{
                "attributes": {
                    "POSITION": 0,
                    "NORMAL": 1,
                    "TEXCOORD_0": 2
                },
                "indices": 3,
                "material": 0,
                "mode": 4  # TRIANGLES
            }],
            "name": "BillboardMesh"
        }],
        "materials": [{
            "name": "BillboardMaterial",
            "pbrMetallicRoughness": {
                "baseColorTexture": {"index": 0},
                "metallicFactor": 0.0,
                "roughnessFactor": 1.0
            },
            "alphaMode": "BLEND",
            "doubleSided": True,
            "extensions": {
                "KHR_materials_unlit": {}
            }
        }],
        "textures": [{
            "sampler": 0,
            "source": 0
        }],
        "images": [{
            "bufferView": 4,
            "mimeType": "image/png",
            "name": "texture"
        }],
        "samplers": [{
            "magFilter": 9729,  # LINEAR
            "minFilter": 9987,  # LINEAR_MIPMAP_LINEAR
            "wrapS": 33071,     # CLAMP_TO_EDGE
            "wrapT": 33071      # CLAMP_TO_EDGE
        }],
        "accessors": [
            {
                "bufferView": 0,
                "componentType": 5126,  # FLOAT
                "count": 4,
                "type": "VEC3",
                "min": min_pos,
                "max": max_pos
            },
            {
                "bufferView": 1,
                "componentType": 5126,
                "count": 4,
                "type": "VEC3"
            },
            {
                "bufferView": 2,
                "componentType": 5126,
                "count": 4,
                "type": "VEC2"
            },
            {
                "bufferView": 3,
                "componentType": 5123,  # UNSIGNED_SHORT
                "count": 6,
                "type": "SCALAR"
            }
        ],
        "bufferViews": [
            {
                "buffer": 0,
                "byteOffset": vertex_offset,
                "byteLength": vertex_length,
                "target": 34962  # ARRAY_BUFFER
            },
            {
                "buffer": 0,
                "byteOffset": normal_offset,
                "byteLength": normal_length,
                "target": 34962
            },
            {
                "buffer": 0,
                "byteOffset": uv_offset,
                "byteLength": uv_length,
                "target": 34962
            },
            {
                "buffer": 0,
                "byteOffset": index_offset,
                "byteLength": index_length,
                "target": 34963  # ELEMENT_ARRAY_BUFFER
            },
            {
                "buffer": 0,
                "byteOffset": texture_offset,
                "byteLength": texture_length
            }
        ],
        "buffers": [{
            "byteLength": total_bin_length
        }]
    }
    
    # Encode JSON
    json_str = json.dumps(gltf, separators=(',', ':'))
    json_bytes = json_str.encode('utf-8')
    json_padding = (4 - (len(json_bytes) % 4)) % 4
    json_bytes += b' ' * json_padding
    
    # Build binary chunk
    bin_data = (
        vertices_bytes + b'\x00' * normal_padding +
        normals_bytes + b'\x00' * uv_padding +
        uvs_bytes + b'\x00' * index_padding +
        indices_bytes + b'\x00' * texture_padding +
        texture_data + b'\x00' * final_padding
    )
    
    # GLB header
    total_length = 12 + 8 + len(json_bytes) + 8 + len(bin_data)
    
    print(f"[INFO] Writing GLB...")
    
    with open(output_path, 'wb') as f:
        # Header: magic, version, length
        f.write(struct.pack('<III', 0x46546C67, 2, total_length))
        # JSON chunk
        f.write(struct.pack('<II', len(json_bytes), 0x4E4F534A))
        f.write(json_bytes)
        # Binary chunk
        f.write(struct.pack('<II', len(bin_data), 0x004E4942))
        f.write(bin_data)
    
    print(f"\n{'='*60}")
    print("BILLBOARD COMPLETE")
    print(f"{'='*60}")
    print(f"Output: {output_path}")
    print(f"Size: {total_length / 1024:.1f} KB")
    print(f"Material: KHR_materials_unlit (no lighting)")
    print(f"Alpha: BLEND")
    print(f"Double-sided: Yes")
    print(f"{'='*60}\n")
    
    return {
        "input": input_path,
        "output": output_path,
        "image_size": [img_w, img_h],
        "real_size_cm": [width * 100, height * 100],
        "glb_size_bytes": total_length,
        "vertices": 4,
        "triangles": 2,
        "unlit": True,
    }


def main():
    parser = argparse.ArgumentParser(description="Generate pixel-perfect billboard GLB")
    parser.add_argument("--input", "-i", required=True, help="Input RGBA cutout image")
    parser.add_argument("--output", "-o", required=True, help="Output GLB path")
    parser.add_argument("--height", type=float, default=0.12, 
                        help="Target height in meters (default: 0.12)")
    
    args = parser.parse_args()
    
    if not os.path.exists(args.input):
        print(f"[ERROR] Input file not found: {args.input}")
        sys.exit(1)
    
    result = create_billboard_glb(
        input_path=args.input,
        output_path=args.output,
        target_height=args.height,
    )
    
    print("Result:", json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
