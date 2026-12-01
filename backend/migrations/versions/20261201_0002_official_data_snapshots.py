"""Persist official weather and water-level snapshots.

Revision ID: 20261201_0002
Revises: 20260420_0001
Create Date: 2026-12-01
"""

from typing import Sequence

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "20261201_0002"
down_revision: str | None = "20260420_0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "external_data_snapshots",
        sa.Column("snapshot_id", sa.Uuid(), nullable=False),
        sa.Column("port_id", sa.String(length=64), nullable=False),
        sa.Column("provider_id", sa.String(length=32), nullable=False),
        sa.Column("dataset_code", sa.String(length=64), nullable=False),
        sa.Column("retrieved_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("payload", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "is_simulated",
            sa.Boolean(),
            server_default=sa.false(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "is_simulated = false",
            name="ck_external_snapshot_is_official",
        ),
        sa.ForeignKeyConstraint(
            ["port_id"],
            ["ports.port_id"],
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("snapshot_id"),
        sa.UniqueConstraint(
            "port_id",
            "provider_id",
            "dataset_code",
            name="uq_external_snapshot_port_provider_dataset",
        ),
    )
    op.create_index(
        "ix_external_snapshot_port_retrieved",
        "external_data_snapshots",
        ["port_id", "retrieved_at"],
    )
    op.create_table(
        "external_provider_status",
        sa.Column("provider_id", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("last_checked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_success_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("data_updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("message", sa.Text(), nullable=True),
        sa.Column("attribution", sa.String(length=240), nullable=False),
        sa.Column("source_url", sa.String(length=300), nullable=False),
        sa.Column(
            "is_simulated",
            sa.Boolean(),
            server_default=sa.false(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "status IN ('not_checked', 'available', 'partial', 'stale', 'unavailable')",
            name="ck_external_provider_status_value",
        ),
        sa.CheckConstraint(
            "is_simulated = false",
            name="ck_external_provider_status_is_official",
        ),
        sa.PrimaryKeyConstraint("provider_id"),
    )


def downgrade() -> None:
    op.drop_table("external_provider_status")
    op.drop_index(
        "ix_external_snapshot_port_retrieved",
        table_name="external_data_snapshots",
    )
    op.drop_table("external_data_snapshots")
