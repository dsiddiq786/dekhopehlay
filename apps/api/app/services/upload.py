from typing import Optional, Tuple
from uuid import UUID
import os
import struct
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import HTTPException, status

from app.core.s3 import s3_client
from app.core.redis import RedisQueue, get_redis
from app.models.asset import AssetType
from app.repositories.asset import AssetRepository
from app.services.plan_enforcement import PlanEnforcementService
from app.schemas.asset import PresignedUploadRequest, PresignedUploadResponse


# Allowed MIME types
ALLOWED_IMAGE_TYPES = {
    "image/jpeg",
    "image/png",
    "image/webp",
    "image/gif",
}

ALLOWED_MODEL_TYPES = {
    "model/gltf-binary",
    "application/octet-stream",  # Some browsers send this for .glb
}

# File extension mapping
EXTENSION_MAP = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "image/gif": ".gif",
    "model/gltf-binary": ".glb",
    "application/octet-stream": ".glb",
}


class UploadService:
    """Service for handling file uploads."""
    
    def __init__(self, session: AsyncSession):
        self.session = session
        self.asset_repo = AssetRepository(session)
        self.plan_service = PlanEnforcementService(session)
    
    def _validate_content_type(
        self,
        content_type: str,
        asset_type: AssetType
    ) -> str:
        """Validate content type and return file extension."""
        if asset_type in [AssetType.POSTER, AssetType.LOGO]:
            if content_type not in ALLOWED_IMAGE_TYPES:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Invalid image type. Allowed: {', '.join(ALLOWED_IMAGE_TYPES)}"
                )
        elif asset_type in [AssetType.MODEL_HIGH, AssetType.MODEL_MED, AssetType.MODEL_LOW]:
            if content_type not in ALLOWED_MODEL_TYPES:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Invalid model type. Only GLB files are allowed."
                )
        
        return EXTENSION_MAP.get(content_type, "")
    
    def _validate_filename(self, filename: str, asset_type: AssetType) -> None:
        """Validate filename extension."""
        ext = os.path.splitext(filename)[1].lower()
        
        if asset_type in [AssetType.POSTER, AssetType.LOGO]:
            if ext not in [".jpg", ".jpeg", ".png", ".webp", ".gif"]:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Invalid image extension. Allowed: .jpg, .jpeg, .png, .webp, .gif"
                )
        elif asset_type in [AssetType.MODEL_HIGH, AssetType.MODEL_MED, AssetType.MODEL_LOW]:
            if ext != ".glb":
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Invalid model extension. Only .glb files are allowed."
                )
    
    async def request_presigned_upload(
        self,
        owner_id: UUID,
        request: PresignedUploadRequest
    ) -> PresignedUploadResponse:
        """Generate a presigned URL for uploading a file."""
        # Validate content type and get extension
        extension = self._validate_content_type(request.content_type, request.asset_type)
        
        # Validate filename
        self._validate_filename(request.filename, request.asset_type)
        
        # Check plan limits for size
        is_model = request.asset_type in [
            AssetType.MODEL_HIGH, AssetType.MODEL_MED, AssetType.MODEL_LOW
        ]
        await self.plan_service.check_upload_size(
            owner_id,
            request.size_bytes,
            is_model=is_model
        )
        
        # Determine folder based on asset type
        folder_map = {
            AssetType.POSTER: "posters",
            AssetType.LOGO: "logos",
            AssetType.MODEL_HIGH: "models",
            AssetType.MODEL_MED: "models",
            AssetType.MODEL_LOW: "models",
            AssetType.QR_CODE: "qr",
            AssetType.QR_PDF: "qr",
        }
        folder = folder_map.get(request.asset_type, "misc")
        
        # Generate S3 key
        s3_key = s3_client.generate_key(
            owner_id=str(owner_id),
            file_type=folder,
            extension=extension
        )
        
        # Generate presigned URL
        upload_url = await s3_client.generate_presigned_upload_url(
            key=s3_key,
            content_type=request.content_type,
            expires_in=3600
        )
        
        # Generate public URL
        public_url = s3_client.get_public_url(s3_key)
        
        return PresignedUploadResponse(
            upload_url=upload_url,
            s3_key=s3_key,
            public_url=public_url,
            expires_in=3600
        )
    
    async def confirm_upload(
        self,
        owner_id: UUID,
        s3_key: str,
        asset_type: AssetType,
        item_id: Optional[UUID] = None,
        menu_id: Optional[UUID] = None,
        filename: str = ""
    ) -> dict:
        """Confirm an upload and create asset record."""
        # Verify file exists in S3
        if not await s3_client.file_exists(s3_key):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="File not found. Upload may have failed."
            )
        
        # Get file size
        size_bytes = await s3_client.get_file_size(s3_key) or 0
        
        # Validate GLB integrity for models
        if asset_type in [AssetType.MODEL_HIGH]:
            is_valid = await self._validate_glb_integrity(s3_key)
            if not is_valid:
                # Delete invalid file
                await s3_client.delete_file(s3_key)
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Invalid GLB file. Please upload a valid 3D model."
                )
        
        # Get public URL
        public_url = s3_client.get_public_url(s3_key)
        
        # Determine MIME type
        ext = os.path.splitext(s3_key)[1].lower()
        mime_map = {
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
            ".png": "image/png",
            ".webp": "image/webp",
            ".gif": "image/gif",
            ".glb": "model/gltf-binary",
        }
        mime_type = mime_map.get(ext, "application/octet-stream")
        
        # Create asset record
        asset = await self.asset_repo.create({
            "owner_id": owner_id,
            "item_id": item_id,
            "menu_id": menu_id,
            "asset_type": asset_type,
            "filename": filename or os.path.basename(s3_key),
            "s3_key": s3_key,
            "url": public_url,
            "size_bytes": size_bytes,
            "mime_type": mime_type,
            "status": "uploaded",
        })
        
        # Update storage usage
        await self.plan_service.update_storage_usage(owner_id, size_bytes)
        
        # Queue model optimization job if it's a model
        if asset_type == AssetType.MODEL_HIGH and item_id:
            try:
                redis = await get_redis()
                queue = RedisQueue(redis)
                await queue.enqueue("optimize_model", {
                    "asset_id": str(asset.id),
                    "item_id": str(item_id),
                    "owner_id": str(owner_id),
                    "s3_key": s3_key,
                })
            except Exception:
                pass  # Queue job failed, but upload succeeded
        
        return {
            "asset_id": str(asset.id),
            "url": public_url,
            "s3_key": s3_key,
            "size_bytes": size_bytes,
            "status": "uploaded" if asset_type != AssetType.MODEL_HIGH else "processing"
        }
    
    async def _validate_glb_integrity(self, s3_key: str) -> bool:
        """Basic GLB file integrity check."""
        try:
            # Download first 12 bytes (GLB header)
            data = await s3_client.download_file(s3_key)
            if len(data) < 12:
                return False
            
            # GLB magic number: 0x46546C67 ("glTF" in ASCII)
            magic = struct.unpack('<I', data[:4])[0]
            if magic != 0x46546C67:
                return False
            
            # Version should be 2
            version = struct.unpack('<I', data[4:8])[0]
            if version != 2:
                return False
            
            return True
        except Exception:
            return False
    
    async def delete_asset(
        self,
        owner_id: UUID,
        asset_id: UUID
    ) -> bool:
        """Delete an asset."""
        asset = await self.asset_repo.get_by_id(asset_id)
        
        if not asset or asset.owner_id != owner_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Asset not found"
            )
        
        # Delete from S3
        try:
            await s3_client.delete_file(asset.s3_key)
        except Exception:
            pass  # File may already be deleted
        
        # Update storage usage
        await self.plan_service.update_storage_usage(owner_id, -asset.size_bytes)
        
        # Delete record
        await self.asset_repo.delete(asset_id)
        
        return True
