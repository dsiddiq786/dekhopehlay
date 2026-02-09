"""MVP Schema Update - Organizations, QR Instances, Model Assets

Revision ID: 002
Revises: 001
Create Date: 2026-01-29

Adds:
- organizations table (future multi-branch support, MVP: 1 owner = 1 org)
- domains table (taxonomy: Food, Fashion, Retail)
- business_types table (per-domain types)
- qr_instances table (track individual QR placements)
- photo_sets table (single/multi photo input)
- model_assets table (bbox, scale, camera metadata)
- items.category field
- analytics_events.qr_instance_id field
- org_id foreign keys

Backward Compatible:
- Existing owners get auto-created organizations
- Existing menus get default QR instance
- Existing items.model_* data migrated to model_assets
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
from sqlalchemy import text
import uuid

# revision identifiers, used by Alembic.
revision: str = '002'
down_revision: Union[str, None] = '001'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    conn = op.get_bind()
    
    # ========================================
    # 1. Create domains table (taxonomy)
    # ========================================
    op.create_table(
        'domains',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, default=uuid.uuid4),
        sa.Column('name', sa.String(100), unique=True, nullable=False),
        sa.Column('icon', sa.String(50), nullable=True),
        sa.Column('sort_order', sa.Integer(), default=0),
        sa.Column('is_active', sa.Boolean(), default=True),
        sa.Column('created_at', sa.DateTime(), server_default=sa.func.now()),
    )
    
    # ========================================
    # 2. Create business_types table
    # ========================================
    op.create_table(
        'business_types',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, default=uuid.uuid4),
        sa.Column('domain_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('domains.id'), nullable=False),
        sa.Column('name', sa.String(100), nullable=False),
        sa.Column('sort_order', sa.Integer(), default=0),
        sa.Column('is_active', sa.Boolean(), default=True),
        sa.Column('created_at', sa.DateTime(), server_default=sa.func.now()),
    )
    op.create_index('ix_business_types_domain_id', 'business_types', ['domain_id'])
    
    # ========================================
    # 3. Create organizations table
    # ========================================
    op.create_table(
        'organizations',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, default=uuid.uuid4),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('domain_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('domains.id'), nullable=True),
        sa.Column('business_type_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('business_types.id'), nullable=True),
        sa.Column('logo_url', sa.String(500), nullable=True),
        sa.Column('settings', postgresql.JSONB(), server_default='{}'),
        sa.Column('created_at', sa.DateTime(), server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(), server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    
    # ========================================
    # 4. Add org_id to owners table
    # ========================================
    op.add_column('owners', sa.Column('org_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('organizations.id'), nullable=True))
    op.add_column('owners', sa.Column('role', sa.String(20), server_default='owner'))  # owner, staff (future)
    op.create_index('ix_owners_org_id', 'owners', ['org_id'])
    
    # ========================================
    # 5. Add org_id to menus table
    # ========================================
    op.add_column('menus', sa.Column('org_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('organizations.id'), nullable=True))
    op.create_index('ix_menus_org_id', 'menus', ['org_id'])
    
    # ========================================
    # 6. Create qr_instances table
    # ========================================
    op.create_table(
        'qr_instances',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, default=uuid.uuid4),
        sa.Column('menu_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('menus.id', ondelete='CASCADE'), nullable=False),
        sa.Column('label', sa.String(100), nullable=False),  # "Table 5", "Counter", etc.
        sa.Column('placement', sa.String(50), nullable=False, server_default='table_tent'),  # table_tent, wall_poster, sticker, packaging
        sa.Column('qr_style', postgresql.JSONB(), server_default='{}'),  # template_id, brand_color, logo_url
        sa.Column('signed_token', sa.String(500), nullable=False, unique=True),  # Signed JWT/HMAC token
        sa.Column('qr_image_url', sa.String(500), nullable=True),
        sa.Column('qr_pdf_url', sa.String(500), nullable=True),
        sa.Column('scan_count', sa.Integer(), server_default='0'),
        sa.Column('last_scan_at', sa.DateTime(), nullable=True),
        sa.Column('is_active', sa.Boolean(), server_default='true'),
        sa.Column('created_at', sa.DateTime(), server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(), server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index('ix_qr_instances_menu_id', 'qr_instances', ['menu_id'])
    op.create_index('ix_qr_instances_token', 'qr_instances', ['signed_token'])
    
    # ========================================
    # 7. Add category to items table
    # ========================================
    op.add_column('items', sa.Column('category', sa.String(100), nullable=True))  # Appetizers, Mains, etc.
    op.create_index('ix_items_category', 'items', ['category'])
    
    # ========================================
    # 8. Create photo_sets table
    # ========================================
    op.create_table(
        'photo_sets',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, default=uuid.uuid4),
        sa.Column('item_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('items.id', ondelete='CASCADE'), nullable=False),
        sa.Column('mode', sa.String(20), nullable=False, server_default='quick'),  # quick (1 photo) | hq (multiple)
        sa.Column('photos', postgresql.JSONB(), server_default='[]'),  # [{url, s3_key, angle_label, order}]
        sa.Column('primary_photo_index', sa.Integer(), server_default='0'),
        sa.Column('preprocessing_status', sa.String(20), server_default='pending'),  # pending|processing|completed|skipped
        sa.Column('enhanced_photos', postgresql.JSONB(), server_default='[]'),  # [{url, s3_key, enhancements}]
        sa.Column('created_at', sa.DateTime(), server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(), server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index('ix_photo_sets_item_id', 'photo_sets', ['item_id'])
    
    # ========================================
    # 9. Create model_assets table
    # ========================================
    op.create_table(
        'model_assets',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, default=uuid.uuid4),
        sa.Column('item_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('items.id', ondelete='CASCADE'), nullable=False),
        
        # Source tracking
        sa.Column('source', sa.String(20), nullable=False, server_default='generated'),  # generated | uploaded
        sa.Column('provider', sa.String(20), nullable=True),  # tripo | meshy | manual
        sa.Column('task_id', sa.String(100), nullable=True),
        
        # Status
        sa.Column('status', sa.String(20), server_default='pending'),  # pending|processing|completed|failed
        sa.Column('progress', sa.Integer(), server_default='0'),
        sa.Column('error_message', sa.Text(), nullable=True),
        
        # Quality
        sa.Column('quality_score', sa.Integer(), nullable=True),  # 0-100
        sa.Column('quality_flags', postgresql.JSONB(), server_default='[]'),  # [missing_textures, etc.]
        
        # Storage
        sa.Column('s3_key', sa.String(500), nullable=True),
        sa.Column('url', sa.String(500), nullable=True),
        sa.Column('size_bytes', sa.Integer(), server_default='0'),
        sa.Column('poly_count', sa.Integer(), nullable=True),
        sa.Column('has_pbr_textures', sa.Boolean(), server_default='false'),
        
        # Normalization metadata (CRITICAL for AR)
        sa.Column('bbox_width', sa.Float(), nullable=True),  # meters
        sa.Column('bbox_height', sa.Float(), nullable=True),
        sa.Column('bbox_depth', sa.Float(), nullable=True),
        sa.Column('scale_factor', sa.Float(), server_default='1.0'),
        sa.Column('pivot_offset', postgresql.JSONB(), server_default='{"x":0,"y":0,"z":0}'),
        
        # Viewer framing hints (CRITICAL for AR)
        sa.Column('camera_orbit', sa.String(100), server_default='0deg 75deg 105%'),
        sa.Column('camera_target', sa.String(100), server_default='auto auto auto'),
        sa.Column('min_camera_orbit', sa.String(100), nullable=True),
        sa.Column('max_camera_orbit', sa.String(100), nullable=True),
        sa.Column('field_of_view', sa.String(20), server_default='30deg'),
        sa.Column('ar_scale', sa.String(20), server_default='fixed'),  # fixed | auto
        sa.Column('ar_placement', sa.String(20), server_default='floor'),  # floor | wall
        
        sa.Column('created_at', sa.DateTime(), server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(), server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index('ix_model_assets_item_id', 'model_assets', ['item_id'])
    op.create_index('ix_model_assets_status', 'model_assets', ['status'])
    
    # ========================================
    # 10. Add qr_instance_id to analytics_events
    # ========================================
    op.add_column('analytics_events', 
        sa.Column('qr_instance_id', postgresql.UUID(as_uuid=True), 
                  sa.ForeignKey('qr_instances.id', ondelete='SET NULL'), nullable=True))
    op.create_index('ix_analytics_qr_instance_id', 'analytics_events', ['qr_instance_id'])
    
    # ========================================
    # 11. Add org_id to analytics_events
    # ========================================
    op.add_column('analytics_events', 
        sa.Column('org_id', postgresql.UUID(as_uuid=True), 
                  sa.ForeignKey('organizations.id', ondelete='CASCADE'), nullable=True))
    op.create_index('ix_analytics_org_id', 'analytics_events', ['org_id'])
    
    # ========================================
    # 12. Seed initial domains and business types
    # ========================================
    food_domain_id = str(uuid.uuid4())
    fashion_domain_id = str(uuid.uuid4())
    retail_domain_id = str(uuid.uuid4())
    
    conn.execute(text(f"""
        INSERT INTO domains (id, name, icon, sort_order, is_active) VALUES 
        ('{food_domain_id}', 'Food & Beverage', 'utensils', 1, true),
        ('{fashion_domain_id}', 'Fashion & Apparel', 'shirt', 2, true),
        ('{retail_domain_id}', 'Retail & Products', 'shopping-bag', 3, true)
    """))
    
    conn.execute(text(f"""
        INSERT INTO business_types (id, domain_id, name, sort_order, is_active) VALUES 
        ('{uuid.uuid4()}', '{food_domain_id}', 'Restaurant', 1, true),
        ('{uuid.uuid4()}', '{food_domain_id}', 'Cafe', 2, true),
        ('{uuid.uuid4()}', '{food_domain_id}', 'Fast Food', 3, true),
        ('{uuid.uuid4()}', '{food_domain_id}', 'Hotel Dining', 4, true),
        ('{uuid.uuid4()}', '{food_domain_id}', 'Cloud Kitchen', 5, true),
        ('{uuid.uuid4()}', '{food_domain_id}', 'Bakery', 6, true),
        ('{uuid.uuid4()}', '{fashion_domain_id}', 'Clothing Store', 1, true),
        ('{uuid.uuid4()}', '{fashion_domain_id}', 'Boutique', 2, true),
        ('{uuid.uuid4()}', '{fashion_domain_id}', 'Shoe Store', 3, true),
        ('{uuid.uuid4()}', '{retail_domain_id}', 'Electronics', 1, true),
        ('{uuid.uuid4()}', '{retail_domain_id}', 'Furniture', 2, true),
        ('{uuid.uuid4()}', '{retail_domain_id}', 'Jewelry', 3, true)
    """))
    
    # ========================================
    # 13. Migrate existing data
    # ========================================
    
    # 13a. Create organizations for existing owners
    conn.execute(text(f"""
        INSERT INTO organizations (id, name, logo_url, settings, created_at)
        SELECT gen_random_uuid(), business_name, logo_url, '{{}}'::jsonb, created_at
        FROM owners
        WHERE org_id IS NULL
    """))
    
    # 13b. Link owners to their organizations
    conn.execute(text("""
        UPDATE owners o
        SET org_id = org.id
        FROM organizations org
        WHERE org.name = o.business_name AND o.org_id IS NULL
    """))
    
    # 13c. Link menus to organizations via their owner
    conn.execute(text("""
        UPDATE menus m
        SET org_id = o.org_id
        FROM owners o
        WHERE m.owner_id = o.id AND m.org_id IS NULL
    """))
    
    # 13d. Create default QR instances for existing menus (using menu's existing QR)
    # Use md5 hash of menu id + timestamp as signed_token placeholder
    conn.execute(text("""
        INSERT INTO qr_instances (id, menu_id, label, placement, signed_token, qr_image_url, qr_pdf_url, created_at)
        SELECT 
            gen_random_uuid(), 
            id, 
            'Default', 
            'table_tent',
            md5(id::text || extract(epoch from created_at)::text || random()::text),
            qr_code_url,
            qr_code_pdf_url,
            created_at
        FROM menus
        WHERE qr_code_url IS NOT NULL
    """))
    
    # 13e. Migrate items.model_* to model_assets
    conn.execute(text("""
        INSERT INTO model_assets (
            id, item_id, source, provider, task_id, status, progress, error_message,
            s3_key, url, size_bytes, created_at
        )
        SELECT 
            gen_random_uuid(),
            id,
            'generated',
            model_generation_provider,
            model_generation_task_id,
            model_processing_status,
            model_generation_progress,
            model_generation_error,
            model_s3_key,
            model_url,
            model_size_bytes,
            created_at
        FROM items
        WHERE model_url IS NOT NULL
    """))
    
    # 13f. Create photo_sets for existing items (single photo = quick mode)
    conn.execute(text("""
        INSERT INTO photo_sets (id, item_id, mode, photos, preprocessing_status, created_at)
        SELECT 
            gen_random_uuid(),
            id,
            'quick',
            jsonb_build_array(jsonb_build_object('url', poster_url, 's3_key', poster_s3_key, 'order', 0)),
            'skipped',
            created_at
        FROM items
        WHERE poster_url IS NOT NULL
    """))


def downgrade() -> None:
    # Remove new columns from analytics_events
    op.drop_index('ix_analytics_org_id', 'analytics_events')
    op.drop_column('analytics_events', 'org_id')
    op.drop_index('ix_analytics_qr_instance_id', 'analytics_events')
    op.drop_column('analytics_events', 'qr_instance_id')
    
    # Drop model_assets table
    op.drop_index('ix_model_assets_status', 'model_assets')
    op.drop_index('ix_model_assets_item_id', 'model_assets')
    op.drop_table('model_assets')
    
    # Drop photo_sets table
    op.drop_index('ix_photo_sets_item_id', 'photo_sets')
    op.drop_table('photo_sets')
    
    # Remove category from items
    op.drop_index('ix_items_category', 'items')
    op.drop_column('items', 'category')
    
    # Drop qr_instances table
    op.drop_index('ix_qr_instances_token', 'qr_instances')
    op.drop_index('ix_qr_instances_menu_id', 'qr_instances')
    op.drop_table('qr_instances')
    
    # Remove org_id from menus
    op.drop_index('ix_menus_org_id', 'menus')
    op.drop_column('menus', 'org_id')
    
    # Remove org_id and role from owners
    op.drop_index('ix_owners_org_id', 'owners')
    op.drop_column('owners', 'role')
    op.drop_column('owners', 'org_id')
    
    # Drop organizations table
    op.drop_table('organizations')
    
    # Drop business_types table
    op.drop_index('ix_business_types_domain_id', 'business_types')
    op.drop_table('business_types')
    
    # Drop domains table
    op.drop_table('domains')
