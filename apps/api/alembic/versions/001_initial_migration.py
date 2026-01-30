"""Initial migration

Revision ID: 001
Revises: 
Create Date: 2024-01-01 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = '001'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Create enum type for owner status
    owner_status_enum = postgresql.ENUM('pending', 'approved', 'rejected', 'suspended', name='ownerstatus', create_type=False)
    owner_status_enum.create(op.get_bind(), checkfirst=True)
    
    # Users table (Super Admins)
    op.create_table(
        'users',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('email', sa.String(255), unique=True, nullable=False),
        sa.Column('password_hash', sa.String(255), nullable=False),
        sa.Column('full_name', sa.String(255), nullable=True),
        sa.Column('is_active', sa.Boolean(), default=True),
        sa.Column('is_super_admin', sa.Boolean(), default=True),
        sa.Column('created_at', sa.DateTime(), default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(), default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index('ix_users_email', 'users', ['email'])

    # Plans table
    op.create_table(
        'plans',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('name', sa.String(100), unique=True, nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('max_menus', sa.Integer(), nullable=False, default=2),
        sa.Column('max_items_total', sa.Integer(), nullable=False, default=20),
        sa.Column('max_storage_mb', sa.Integer(), nullable=False, default=500),
        sa.Column('max_model_size_mb', sa.Integer(), nullable=False, default=10),
        sa.Column('analytics_retention_days', sa.Integer(), nullable=False, default=30),
        sa.Column('model_quality_tier', sa.String(50), nullable=False, default='standard'),
        sa.Column('price_pkr', sa.Integer(), nullable=True, default=0),
        sa.Column('is_active', sa.Boolean(), default=True),
        sa.Column('is_default', sa.Boolean(), default=False),
        sa.Column('sort_order', sa.Integer(), default=0),
        sa.Column('created_at', sa.DateTime(), default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(), default=sa.func.now(), onupdate=sa.func.now()),
    )

    # Owners table
    op.create_table(
        'owners',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('email', sa.String(255), unique=True, nullable=False),
        sa.Column('password_hash', sa.String(255), nullable=False),
        sa.Column('business_name', sa.String(255), nullable=False),
        sa.Column('category', sa.String(100), nullable=True),
        sa.Column('phone', sa.String(50), nullable=False),
        sa.Column('whatsapp', sa.String(50), nullable=True),
        sa.Column('address', sa.Text(), nullable=True),
        sa.Column('payment_account', sa.String(100), nullable=True),
        sa.Column('logo_url', sa.String(500), nullable=True),
        sa.Column('plan_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('plans.id'), nullable=True),
        sa.Column('current_menus', sa.Integer(), default=0),
        sa.Column('current_items', sa.Integer(), default=0),
        sa.Column('current_storage_mb', sa.Integer(), default=0),
        sa.Column('status', sa.String(20), nullable=False, default='pending'),
        sa.Column('rejection_reason', sa.Text(), nullable=True),
        sa.Column('approved_at', sa.DateTime(), nullable=True),
        sa.Column('approved_by', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id'), nullable=True),
        sa.Column('created_at', sa.DateTime(), default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(), default=sa.func.now(), onupdate=sa.func.now()),
        sa.Column('last_login_at', sa.DateTime(), nullable=True),
    )
    op.create_index('ix_owners_email', 'owners', ['email'])
    op.create_index('ix_owners_status', 'owners', ['status'])

    # Menus table
    op.create_table(
        'menus',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('owner_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('owners.id'), nullable=False),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('slug', sa.String(100), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('qr_code_url', sa.String(500), nullable=True),
        sa.Column('qr_code_pdf_url', sa.String(500), nullable=True),
        sa.Column('is_active', sa.Boolean(), default=True),
        sa.Column('created_at', sa.DateTime(), default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(), default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index('ix_menus_owner_id', 'menus', ['owner_id'])
    op.create_index('ix_menus_slug', 'menus', ['slug'])
    op.create_unique_constraint('uq_menu_owner_slug', 'menus', ['owner_id', 'slug'])

    # Items table
    op.create_table(
        'items',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('menu_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('menus.id'), nullable=False),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('price_pkr', sa.Numeric(10, 2), nullable=False),
        sa.Column('tags', postgresql.JSONB(), default=[]),
        sa.Column('specs', postgresql.JSONB(), default={}),
        sa.Column('poster_url', sa.String(500), nullable=False),
        sa.Column('poster_s3_key', sa.String(500), nullable=True),
        sa.Column('model_url', sa.String(500), nullable=True),  # Auto-generated from image
        sa.Column('model_s3_key', sa.String(500), nullable=True),
        sa.Column('model_url_lod_med', sa.String(500), nullable=True),
        sa.Column('model_url_lod_low', sa.String(500), nullable=True),
        sa.Column('model_size_bytes', sa.Integer(), default=0),
        sa.Column('model_processing_status', sa.String(50), default='pending'),
        # 3D Generation tracking
        sa.Column('model_generation_task_id', sa.String(100), nullable=True),
        sa.Column('model_generation_provider', sa.String(50), nullable=True),
        sa.Column('model_generation_progress', sa.Integer(), default=0),
        sa.Column('model_generation_error', sa.Text(), nullable=True),
        sa.Column('sort_order', sa.Integer(), default=0),
        sa.Column('is_active', sa.Boolean(), default=True),
        sa.Column('is_featured', sa.Boolean(), default=False),
        sa.Column('created_at', sa.DateTime(), default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(), default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index('ix_items_menu_id', 'items', ['menu_id'])

    # Assets table
    op.create_table(
        'assets',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('item_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('items.id'), nullable=True),
        sa.Column('owner_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('owners.id'), nullable=True),
        sa.Column('menu_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('menus.id'), nullable=True),
        sa.Column('asset_type', sa.String(50), nullable=False),
        sa.Column('filename', sa.String(255), nullable=False),
        sa.Column('s3_key', sa.String(500), nullable=False, unique=True),
        sa.Column('url', sa.String(500), nullable=False),
        sa.Column('size_bytes', sa.Integer(), default=0),
        sa.Column('mime_type', sa.String(100), nullable=True),
        sa.Column('status', sa.String(50), default='uploaded'),
        sa.Column('created_at', sa.DateTime(), default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(), default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index('ix_assets_item_id', 'assets', ['item_id'])
    op.create_index('ix_assets_owner_id', 'assets', ['owner_id'])

    # Analytics Events table
    op.create_table(
        'analytics_events',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('owner_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('owners.id'), nullable=False),
        sa.Column('menu_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('menus.id'), nullable=True),
        sa.Column('item_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('items.id'), nullable=True),
        sa.Column('event_type', sa.String(50), nullable=False),
        sa.Column('session_id', sa.String(64), nullable=True),
        sa.Column('visitor_id_hash', sa.String(64), nullable=True),
        sa.Column('ip_hash', sa.String(64), nullable=True),
        sa.Column('geo', postgresql.JSONB(), default={}),
        sa.Column('device', postgresql.JSONB(), default={}),
        sa.Column('event_metadata', postgresql.JSONB(), default={}),
        sa.Column('is_bot', sa.String(10), default='no'),
        sa.Column('precise_location', postgresql.JSONB(), nullable=True),
        sa.Column('location_consent', sa.String(10), default='no'),
        sa.Column('created_at', sa.DateTime(), default=sa.func.now()),
    )
    op.create_index('ix_analytics_owner_id', 'analytics_events', ['owner_id'])
    op.create_index('ix_analytics_menu_id', 'analytics_events', ['menu_id'])
    op.create_index('ix_analytics_item_id', 'analytics_events', ['item_id'])
    op.create_index('ix_analytics_event_type', 'analytics_events', ['event_type'])
    op.create_index('ix_analytics_created_at', 'analytics_events', ['created_at'])
    op.create_index('ix_analytics_session_id', 'analytics_events', ['session_id'])
    op.create_index('ix_analytics_visitor_id_hash', 'analytics_events', ['visitor_id_hash'])
    op.create_index('ix_analytics_menu_ts', 'analytics_events', ['menu_id', 'created_at'])
    op.create_index('ix_analytics_item_ts', 'analytics_events', ['item_id', 'created_at'])
    op.create_index('ix_analytics_owner_type_ts', 'analytics_events', ['owner_id', 'event_type', 'created_at'])

    # System Settings table
    op.create_table(
        'system_settings',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('key', sa.String(100), unique=True, nullable=False),
        sa.Column('value', sa.Text(), nullable=True),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('category', sa.String(50), default='general'),
        sa.Column('is_public', sa.Boolean(), default=False),
        sa.Column('created_at', sa.DateTime(), default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(), default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index('ix_system_settings_key', 'system_settings', ['key'])

    # Owner Settings table
    op.create_table(
        'owner_settings',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('owner_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('key', sa.String(100), nullable=False),
        sa.Column('value', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(), default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(), default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index('ix_owner_settings_owner_id', 'owner_settings', ['owner_id'])
    op.create_index('ix_owner_settings_key', 'owner_settings', ['key'])


def downgrade() -> None:
    op.drop_table('owner_settings')
    op.drop_table('system_settings')
    op.drop_table('analytics_events')
    op.drop_table('assets')
    op.drop_table('items')
    op.drop_table('menus')
    op.drop_table('owners')
    op.drop_table('plans')
    op.drop_table('users')
    
    # Drop enum type
    owner_status_enum = postgresql.ENUM('pending', 'approved', 'rejected', 'suspended', name='ownerstatus', create_type=False)
    owner_status_enum.drop(op.get_bind(), checkfirst=True)
