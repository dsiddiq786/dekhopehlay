import io
import qrcode
from qrcode.image.styledpil import StyledPilImage
from qrcode.image.styles.moduledrawers import RoundedModuleDrawer
from qrcode.image.styles.colormasks import RadialGradiantColorMask
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor
from PIL import Image

from app.core.s3 import s3_client
from app.core.config import settings


class QRService:
    """Service for generating QR codes."""
    
    def __init__(self, base_url: str = None):
        self.base_url = base_url or "http://localhost:3000"
    
    def set_base_url(self, base_url: str):
        """Set the base URL for QR codes."""
        self.base_url = base_url
    
    def _get_menu_url(self, slug: str, token: str = None) -> str:
        """Get the public URL for a menu, optionally with QR token."""
        base = f"{self.base_url}/m/{slug}"
        if token:
            return f"{base}?q={token}"
        return base
    
    async def generate_menu_qr(
        self,
        menu_id: str,
        owner_id: str,
        slug: str,
        business_name: str
    ) -> dict:
        """Generate QR code PNG and PDF for a menu."""
        menu_url = self._get_menu_url(slug)
        
        # Generate QR code image
        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_H,
            box_size=10,
            border=4,
        )
        qr.add_data(menu_url)
        qr.make(fit=True)
        
        # Create styled QR image with teal gradient
        img = qr.make_image(
            image_factory=StyledPilImage,
            module_drawer=RoundedModuleDrawer(),
            color_mask=RadialGradiantColorMask(
                center_color=(20, 184, 166),  # Teal
                edge_color=(16, 185, 129),    # Emerald
            )
        )
        
        # Convert to RGB if needed
        if img.mode != 'RGB':
            img = img.convert('RGB')
        
        # Save PNG to buffer
        png_buffer = io.BytesIO()
        img.save(png_buffer, format='PNG', quality=95)
        png_buffer.seek(0)
        
        # Upload PNG to S3
        png_key = s3_client.generate_key(owner_id, "qr", ".png")
        await s3_client.upload_file(
            key=png_key,
            data=png_buffer.getvalue(),
            content_type="image/png"
        )
        png_url = s3_client.get_public_url(png_key)
        
        # Generate PDF
        pdf_buffer = self._generate_qr_pdf(img, business_name, menu_url)
        
        # Upload PDF to S3
        pdf_key = s3_client.generate_key(owner_id, "qr", ".pdf")
        await s3_client.upload_file(
            key=pdf_key,
            data=pdf_buffer.getvalue(),
            content_type="application/pdf"
        )
        pdf_url = s3_client.get_public_url(pdf_key)
        
        return {
            "qr_code_url": png_url,
            "qr_code_pdf_url": pdf_url,
        }
    
    async def generate_instance_qr(
        self,
        qr_instance_id: str,
        owner_id: str,
        menu_slug: str,
        signed_token: str,
        business_name: str,
        label: str = "Default",
    ) -> dict:
        """Generate QR code PNG and PDF for a QR instance with signed token."""
        # URL includes the signed token for tracking
        menu_url = self._get_menu_url(menu_slug, signed_token)
        
        # Generate QR code image
        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_H,
            box_size=10,
            border=4,
        )
        qr.add_data(menu_url)
        qr.make(fit=True)
        
        # Create styled QR image with teal gradient
        img = qr.make_image(
            image_factory=StyledPilImage,
            module_drawer=RoundedModuleDrawer(),
            color_mask=RadialGradiantColorMask(
                center_color=(20, 184, 166),  # Teal
                edge_color=(16, 185, 129),    # Emerald
            )
        )
        
        # Convert to RGB if needed
        if img.mode != 'RGB':
            img = img.convert('RGB')
        
        # Save PNG to buffer
        png_buffer = io.BytesIO()
        img.save(png_buffer, format='PNG', quality=95)
        png_buffer.seek(0)
        
        # Upload PNG to S3 with instance-specific key
        png_key = s3_client.generate_key(owner_id, f"qr_instance/{qr_instance_id}", ".png")
        await s3_client.upload_file(
            key=png_key,
            data=png_buffer.getvalue(),
            content_type="image/png"
        )
        png_url = s3_client.get_public_url(png_key)
        
        # Generate PDF with label
        pdf_buffer = self._generate_instance_pdf(img, business_name, label, menu_url)
        
        # Upload PDF to S3
        pdf_key = s3_client.generate_key(owner_id, f"qr_instance/{qr_instance_id}", ".pdf")
        await s3_client.upload_file(
            key=pdf_key,
            data=pdf_buffer.getvalue(),
            content_type="application/pdf"
        )
        pdf_url = s3_client.get_public_url(pdf_key)
        
        return {
            "qr_code_url": png_url,
            "qr_code_pdf_url": pdf_url,
        }
    
    def _generate_instance_pdf(
        self,
        qr_image: Image.Image,
        business_name: str,
        label: str,
        menu_url: str
    ) -> io.BytesIO:
        """Generate a printable A4 PDF with QR code and placement label."""
        buffer = io.BytesIO()
        
        # Create PDF
        c = canvas.Canvas(buffer, pagesize=A4)
        width, height = A4
        
        # Colors
        teal = HexColor("#14B8A6")
        dark_teal = HexColor("#0D9488")
        
        # Draw header
        c.setFillColor(teal)
        c.rect(0, height - 80*mm, width, 80*mm, fill=True)
        
        # Business name
        c.setFillColor(HexColor("#FFFFFF"))
        c.setFont("Helvetica-Bold", 28)
        c.drawCentredString(width/2, height - 30*mm, business_name)
        
        # Label (e.g., "Table 5")
        c.setFont("Helvetica-Bold", 20)
        c.drawCentredString(width/2, height - 50*mm, label)
        
        # Tagline
        c.setFont("Helvetica", 14)
        c.drawCentredString(width/2, height - 65*mm, "Scan to view our AR Menu")
        
        # Draw QR code
        qr_size = 100*mm
        qr_x = (width - qr_size) / 2
        qr_y = height - 80*mm - qr_size - 25*mm
        
        # Save QR image temporarily
        temp_buffer = io.BytesIO()
        qr_image.save(temp_buffer, format='PNG')
        temp_buffer.seek(0)
        
        # Draw QR code image
        from reportlab.lib.utils import ImageReader
        qr_reader = ImageReader(temp_buffer)
        c.drawImage(qr_reader, qr_x, qr_y, width=qr_size, height=qr_size)
        
        # Instructions
        c.setFillColor(HexColor("#374151"))
        c.setFont("Helvetica", 14)
        instruction_y = qr_y - 20*mm
        c.drawCentredString(width/2, instruction_y, "1. Open your camera app")
        c.drawCentredString(width/2, instruction_y - 8*mm, "2. Point at the QR code")
        c.drawCentredString(width/2, instruction_y - 16*mm, "3. Tap the link to view menu in AR")
        
        # AR Menu QR branding
        c.setFillColor(HexColor("#9CA3AF"))
        c.setFont("Helvetica", 8)
        c.drawCentredString(width/2, 15*mm, "Powered by AR Menu QR")
        
        c.save()
        buffer.seek(0)
        return buffer
    
    def _generate_qr_pdf(
        self,
        qr_image: Image.Image,
        business_name: str,
        menu_url: str
    ) -> io.BytesIO:
        """Generate a printable A4 PDF with QR code."""
        buffer = io.BytesIO()
        
        # Create PDF
        c = canvas.Canvas(buffer, pagesize=A4)
        width, height = A4
        
        # Colors
        teal = HexColor("#14B8A6")
        dark_teal = HexColor("#0D9488")
        
        # Draw header
        c.setFillColor(teal)
        c.rect(0, height - 80*mm, width, 80*mm, fill=True)
        
        # Business name
        c.setFillColor(HexColor("#FFFFFF"))
        c.setFont("Helvetica-Bold", 28)
        c.drawCentredString(width/2, height - 35*mm, business_name)
        
        # Tagline
        c.setFont("Helvetica", 16)
        c.drawCentredString(width/2, height - 50*mm, "Scan to view our AR Menu")
        
        # Draw QR code
        qr_size = 100*mm
        qr_x = (width - qr_size) / 2
        qr_y = height - 80*mm - qr_size - 30*mm
        
        # Save QR image temporarily
        temp_buffer = io.BytesIO()
        qr_image.save(temp_buffer, format='PNG')
        temp_buffer.seek(0)
        
        # Draw QR code image
        from reportlab.lib.utils import ImageReader
        qr_reader = ImageReader(temp_buffer)
        c.drawImage(qr_reader, qr_x, qr_y, width=qr_size, height=qr_size)
        
        # Instructions
        c.setFillColor(HexColor("#374151"))
        c.setFont("Helvetica", 14)
        instruction_y = qr_y - 20*mm
        c.drawCentredString(width/2, instruction_y, "1. Open your camera app")
        c.drawCentredString(width/2, instruction_y - 8*mm, "2. Point at the QR code")
        c.drawCentredString(width/2, instruction_y - 16*mm, "3. Tap the link to view menu in AR")
        
        # Footer with URL
        c.setFillColor(dark_teal)
        c.setFont("Helvetica", 10)
        c.drawCentredString(width/2, 25*mm, menu_url)
        
        # AR Menu QR branding
        c.setFillColor(HexColor("#9CA3AF"))
        c.setFont("Helvetica", 8)
        c.drawCentredString(width/2, 15*mm, "Powered by AR Menu QR")
        
        c.save()
        buffer.seek(0)
        return buffer
