"""Add product care and IoT tables

Revision ID: f5c8f50d2b4d
Revises: e27b6a737958
Create Date: 2025-11-19 14:10:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'f5c8f50d2b4d'
down_revision: Union[str, None] = 'e27b6a737958'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema with lifecycle, invoice, and IoT tables."""
    op.create_table(
        'product_lifecycles',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('product_id', sa.Integer(), nullable=False),
        sa.Column('purchase_date', sa.DateTime(), nullable=True),
        sa.Column('warranty_expires_at', sa.DateTime(), nullable=True),
        sa.Column('return_window_end', sa.DateTime(), nullable=True),
        sa.Column('replacement_contact', sa.String(length=255), nullable=True),
        sa.Column('reminders_enabled', sa.Boolean(), nullable=False, server_default=sa.text('1')),
        sa.Column('last_notified_at', sa.DateTime(), nullable=True),
        sa.Column('next_notification_at', sa.DateTime(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['product_id'], ['products.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_product_lifecycles_id'), 'product_lifecycles', ['id'], unique=False)

    op.create_table(
        'product_invoices',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('product_id', sa.Integer(), nullable=False),
        sa.Column('invoice_number', sa.String(length=100), nullable=True),
        sa.Column('invoice_url', sa.String(length=512), nullable=True),
        sa.Column('invoice_total', sa.Float(), nullable=True),
        sa.Column('invoice_date', sa.DateTime(), nullable=True),
        sa.Column('source', sa.String(length=50), nullable=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['product_id'], ['products.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_product_invoices_id'), 'product_invoices', ['id'], unique=False)

    op.create_table(
        'iot_devices',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(length=100), nullable=False),
        sa.Column('device_type', sa.String(length=50), nullable=False),
        sa.Column('location', sa.String(length=100), nullable=True),
        sa.Column('status', sa.String(length=30), nullable=True),
        sa.Column('last_reading_value', sa.Float(), nullable=True),
        sa.Column('last_reading_unit', sa.String(length=16), nullable=True),
        sa.Column('last_reported_at', sa.DateTime(), nullable=True),
        sa.Column('threshold_min', sa.Float(), nullable=True),
        sa.Column('threshold_max', sa.Float(), nullable=True),
        sa.Column('user_id', sa.Integer(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_iot_devices_id'), 'iot_devices', ['id'], unique=False)

    op.create_table(
        'iot_alerts',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('device_id', sa.Integer(), nullable=False),
        sa.Column('title', sa.String(length=255), nullable=False),
        sa.Column('message', sa.Text(), nullable=False),
        sa.Column('severity', sa.String(length=20), nullable=True),
        sa.Column('status', sa.String(length=20), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.Column('acknowledged_at', sa.DateTime(), nullable=True),
        sa.Column('resolved_at', sa.DateTime(), nullable=True),
        sa.Column('pushes_sent', sa.Integer(), nullable=True, server_default=sa.text('0')),
        sa.ForeignKeyConstraint(['device_id'], ['iot_devices.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_iot_alerts_id'), 'iot_alerts', ['id'], unique=False)


def downgrade() -> None:
    """Rollback schema changes."""
    op.drop_index(op.f('ix_iot_alerts_id'), table_name='iot_alerts')
    op.drop_table('iot_alerts')
    op.drop_index(op.f('ix_iot_devices_id'), table_name='iot_devices')
    op.drop_table('iot_devices')
    op.drop_index(op.f('ix_product_invoices_id'), table_name='product_invoices')
    op.drop_table('product_invoices')
    op.drop_index(op.f('ix_product_lifecycles_id'), table_name='product_lifecycles')
    op.drop_table('product_lifecycles')
