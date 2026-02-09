"""QR Instance Service for per-placement QR tracking."""
import hmac
import hashlib
import base64
import json
import logging
from typing import Optional
from uuid import UUID
from datetime import datetime

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.qr_instance import QRInstance
from app.models.menu import Menu
from app.models.owner import Owner
from app.core.config import settings
from app.services.qr import QRService

logger = logging.getLogger(__name__)

# Secret key for signing QR tokens (use JWT_SECRET_KEY or dedicated one)
QR_TOKEN_SECRET = getattr(settings, 'JWT_SECRET_KEY', 'qr-token-secret-change-me')


class QRInstanceService:
    """Service for managing QR instances with signed tokens."""
    
    def __init__(self, session: AsyncSession):
        self.session = session
        self.qr_service = QRService()
    
    def _sign_token(self, payload: dict) -> str:
        """Create HMAC-SHA256 signed token.
        
        Token format: base64(payload).base64(signature)
        """
        payload_json = json.dumps(payload, separators=(',', ':'), sort_keys=True)
        payload_b64 = base64.urlsafe_b64encode(payload_json.encode()).decode().rstrip('=')
        
        signature = hmac.new(
            QR_TOKEN_SECRET.encode(),
            payload_b64.encode(),
            hashlib.sha256
        ).digest()
        signature_b64 = base64.urlsafe_b64encode(signature).decode().rstrip('=')
        
        return f"{payload_b64}.{signature_b64}"
    
    def verify_token(self, token: str) -> Optional[dict]:
        """Verify and decode a signed token.
        
        Returns payload dict if valid, None if invalid.
        """
        try:
            parts = token.split('.')
            if len(parts) != 2:
                return None
            
            payload_b64, signature_b64 = parts
            
            # Verify signature
            expected_sig = hmac.new(
                QR_TOKEN_SECRET.encode(),
                payload_b64.encode(),
                hashlib.sha256
            ).digest()
            expected_sig_b64 = base64.urlsafe_b64encode(expected_sig).decode().rstrip('=')
            
            if not hmac.compare_digest(signature_b64, expected_sig_b64):
                logger.warning(f"QR token signature mismatch")
                return None
            
            # Decode payload
            padding = 4 - len(payload_b64) % 4
            if padding != 4:
                payload_b64 += '=' * padding
            
            payload_json = base64.urlsafe_b64decode(payload_b64).decode()
            payload = json.loads(payload_json)
            
            # Check expiry if present
            if 'exp' in payload and payload['exp'] < datetime.utcnow().timestamp():
                logger.warning(f"QR token expired")
                return None
            
            return payload
            
        except Exception as e:
            logger.error(f"QR token verification failed: {e}")
            return None
    
    async def create_instance(
        self,
        menu_id: UUID,
        label: str,
        placement: str = "table_tent",
        qr_style: dict = None,
    ) -> QRInstance:
        """Create a new QR instance with signed token and generated QR codes."""
        
        # Get menu and owner info for QR generation
        result = await self.session.execute(
            select(Menu, Owner)
            .join(Owner, Menu.owner_id == Owner.id)
            .where(Menu.id == menu_id)
        )
        row = result.first()
        if not row:
            raise ValueError(f"Menu {menu_id} not found")
        
        menu, owner = row
        
        # Create signed token
        payload = {
            "qi": str(menu_id),  # Using menu_id for now, will be updated to qr_instance_id
            "mi": str(menu_id),
            "iat": int(datetime.utcnow().timestamp()),
        }
        
        # Create instance first to get ID
        instance = QRInstance(
            menu_id=menu_id,
            label=label,
            placement=placement,
            qr_style=qr_style or {},
            signed_token="placeholder",  # Will update after we have ID
        )
        self.session.add(instance)
        await self.session.flush()  # Get ID
        
        # Now create proper signed token with qr_instance_id
        payload["qi"] = str(instance.id)
        signed_token = self._sign_token(payload)
        instance.signed_token = signed_token
        
        # Generate QR codes
        # URL format: /m/{slug}?q={token}
        self.qr_service.set_base_url(getattr(settings, 'PUBLIC_URL', 'http://localhost:3000'))
        
        qr_result = await self.qr_service.generate_instance_qr(
            qr_instance_id=str(instance.id),
            owner_id=str(owner.id),
            menu_slug=menu.slug,
            signed_token=signed_token,
            business_name=owner.business_name,
            label=label,
        )
        
        instance.qr_image_url = qr_result.get("qr_code_url")
        instance.qr_pdf_url = qr_result.get("qr_code_pdf_url")
        
        await self.session.commit()
        await self.session.refresh(instance)
        
        return instance
    
    async def get_instance(self, instance_id: UUID) -> Optional[QRInstance]:
        """Get a QR instance by ID."""
        result = await self.session.execute(
            select(QRInstance).where(QRInstance.id == instance_id)
        )
        return result.scalar_one_or_none()
    
    async def get_instance_by_token(self, token: str) -> Optional[QRInstance]:
        """Get a QR instance by signed token."""
        result = await self.session.execute(
            select(QRInstance).where(QRInstance.signed_token == token)
        )
        return result.scalar_one_or_none()
    
    async def get_instances_for_menu(self, menu_id: UUID) -> list[QRInstance]:
        """Get all QR instances for a menu."""
        result = await self.session.execute(
            select(QRInstance)
            .where(QRInstance.menu_id == menu_id)
            .order_by(QRInstance.created_at.desc())
        )
        return list(result.scalars().all())
    
    async def update_instance(
        self,
        instance_id: UUID,
        label: str = None,
        placement: str = None,
        is_active: bool = None,
    ) -> Optional[QRInstance]:
        """Update a QR instance."""
        instance = await self.get_instance(instance_id)
        if not instance:
            return None
        
        if label is not None:
            instance.label = label
        if placement is not None:
            instance.placement = placement
        if is_active is not None:
            instance.is_active = is_active
        
        instance.updated_at = datetime.utcnow()
        await self.session.commit()
        await self.session.refresh(instance)
        
        return instance
    
    async def delete_instance(self, instance_id: UUID) -> bool:
        """Delete a QR instance."""
        instance = await self.get_instance(instance_id)
        if not instance:
            return False
        
        await self.session.delete(instance)
        await self.session.commit()
        return True
    
    async def record_scan(self, instance_id: UUID) -> None:
        """Record a QR scan (increment counter, update timestamp)."""
        await self.session.execute(
            update(QRInstance)
            .where(QRInstance.id == instance_id)
            .values(
                scan_count=QRInstance.scan_count + 1,
                last_scan_at=datetime.utcnow(),
            )
        )
        await self.session.commit()
    
    async def resolve_token(self, token: str) -> Optional[dict]:
        """Resolve a QR token to menu and instance info.
        
        Returns dict with menu_id, qr_instance_id if valid.
        Also records the scan if valid.
        """
        # First verify signature
        payload = self.verify_token(token)
        if not payload:
            return None
        
        qr_instance_id = payload.get("qi")
        menu_id = payload.get("mi")
        
        if not qr_instance_id or not menu_id:
            return None
        
        # Verify instance exists and is active
        instance = await self.get_instance(UUID(qr_instance_id))
        if not instance or not instance.is_active:
            # Still allow access via menu_id, but no instance tracking
            return {
                "menu_id": UUID(menu_id),
                "qr_instance_id": None,
                "valid": True,
            }
        
        # Record the scan
        await self.record_scan(instance.id)
        
        return {
            "menu_id": instance.menu_id,
            "qr_instance_id": instance.id,
            "label": instance.label,
            "placement": instance.placement,
            "valid": True,
        }
