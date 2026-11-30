"""Create initial PostGIS schema.

Revision ID: 20260420_0001
Revises:
Create Date: 2026-04-20
"""

from typing import Sequence

from alembic import op
import geoalchemy2
import sqlalchemy as sa

revision: str = "20260420_0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS postgis")
    op.create_table(
        "ports",
        sa.Column("port_id", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("region", sa.String(length=120), nullable=False),
        sa.Column("country", sa.String(length=120), nullable=False),
        sa.Column("timezone", sa.String(length=64), nullable=False),
        sa.Column(
            "location",
            geoalchemy2.Geometry(
                geometry_type="POINT",
                srid=4326,
                spatial_index=False,
            ),
            nullable=False,
        ),
        sa.Column("map_zoom", sa.Float(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "map_zoom >= 0 AND map_zoom <= 24",
            name="ck_ports_map_zoom",
        ),
        sa.CheckConstraint(
            "ST_X(location) >= -180 AND ST_X(location) <= 180 "
            "AND ST_Y(location) >= -90 AND ST_Y(location) <= 90",
            name="ck_ports_location_bounds",
        ),
        sa.PrimaryKeyConstraint("port_id"),
    )
    op.create_index(
        "ix_ports_location_gist",
        "ports",
        ["location"],
        postgresql_using="gist",
    )

    op.create_table(
        "vessels",
        sa.Column("vessel_id", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("vessel_type", sa.String(length=32), nullable=False),
        sa.Column("navigation_status", sa.String(length=32), nullable=False),
        sa.Column("destination", sa.String(length=120), nullable=False),
        sa.Column("estimated_arrival", sa.String(length=40), nullable=False),
        sa.Column("data_source", sa.String(length=64), nullable=False),
        sa.Column("is_simulated", sa.Boolean(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "vessel_type IN ('Container', 'Cargo', 'Tanker', 'Passenger', 'Other')",
            name="ck_vessels_vessel_type",
        ),
        sa.CheckConstraint(
            "navigation_status IN ('Under way', 'At anchor', 'Moored')",
            name="ck_vessels_navigation_status",
        ),
        sa.PrimaryKeyConstraint("vessel_id"),
    )
    op.create_index("ix_vessels_vessel_type", "vessels", ["vessel_type"])
    op.create_index(
        "ix_vessels_navigation_status",
        "vessels",
        ["navigation_status"],
    )

    op.create_table(
        "vessel_positions",
        sa.Column("position_id", sa.Uuid(), nullable=False),
        sa.Column("vessel_id", sa.String(length=64), nullable=False),
        sa.Column("port_id", sa.String(length=64), nullable=False),
        sa.Column(
            "location",
            geoalchemy2.Geometry(
                geometry_type="POINT",
                srid=4326,
                spatial_index=False,
            ),
            nullable=False,
        ),
        sa.Column("speed_knots", sa.Float(), nullable=False),
        sa.Column("heading_degrees", sa.Float(), nullable=False),
        sa.Column(
            "recorded_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("data_source", sa.String(length=64), nullable=False),
        sa.Column("is_simulated", sa.Boolean(), nullable=False),
        sa.CheckConstraint(
            "speed_knots >= 0 AND speed_knots <= 100",
            name="ck_vessel_positions_speed",
        ),
        sa.CheckConstraint(
            "heading_degrees >= 0 AND heading_degrees < 360",
            name="ck_vessel_positions_heading",
        ),
        sa.CheckConstraint(
            "ST_SRID(location) = 4326",
            name="ck_vessel_positions_location_srid",
        ),
        sa.CheckConstraint(
            "ST_X(location) >= -180 AND ST_X(location) <= 180 "
            "AND ST_Y(location) >= -90 AND ST_Y(location) <= 90",
            name="ck_vessel_positions_location_bounds",
        ),
        sa.ForeignKeyConstraint(
            ["port_id"],
            ["ports.port_id"],
            name="fk_vessel_positions_port_id_ports",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["vessel_id"],
            ["vessels.vessel_id"],
            name="fk_vessel_positions_vessel_id_vessels",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("position_id"),
    )
    op.create_index(
        "ix_vessel_positions_vessel_recorded_at",
        "vessel_positions",
        ["vessel_id", "recorded_at"],
    )
    op.create_index(
        "ix_vessel_positions_port_recorded_at",
        "vessel_positions",
        ["port_id", "recorded_at"],
    )
    op.create_index(
        "ix_vessel_positions_location_gist",
        "vessel_positions",
        ["location"],
        postgresql_using="gist",
    )

    op.create_table(
        "port_statistics",
        sa.Column("statistic_id", sa.Uuid(), nullable=False),
        sa.Column("port_id", sa.String(length=64), nullable=False),
        sa.Column("active_vessels", sa.Integer(), nullable=False),
        sa.Column("arrivals", sa.Integer(), nullable=False),
        sa.Column("departures", sa.Integer(), nullable=False),
        sa.Column(
            "average_turnaround_hours",
            sa.Numeric(precision=8, scale=2),
            nullable=False,
        ),
        sa.Column(
            "recorded_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("data_source", sa.String(length=64), nullable=False),
        sa.Column("is_simulated", sa.Boolean(), nullable=False),
        sa.CheckConstraint(
            "active_vessels >= 0",
            name="ck_port_statistics_active_vessels",
        ),
        sa.CheckConstraint(
            "arrivals >= 0",
            name="ck_port_statistics_arrivals",
        ),
        sa.CheckConstraint(
            "departures >= 0",
            name="ck_port_statistics_departures",
        ),
        sa.CheckConstraint(
            "average_turnaround_hours >= 0",
            name="ck_port_statistics_turnaround",
        ),
        sa.ForeignKeyConstraint(
            ["port_id"],
            ["ports.port_id"],
            name="fk_port_statistics_port_id_ports",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("statistic_id"),
    )
    op.create_index(
        "ix_port_statistics_port_recorded_at",
        "port_statistics",
        ["port_id", "recorded_at"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_port_statistics_port_recorded_at",
        table_name="port_statistics",
    )
    op.drop_table("port_statistics")
    op.drop_index(
        "ix_vessel_positions_location_gist",
        table_name="vessel_positions",
    )
    op.drop_index(
        "ix_vessel_positions_port_recorded_at",
        table_name="vessel_positions",
    )
    op.drop_index(
        "ix_vessel_positions_vessel_recorded_at",
        table_name="vessel_positions",
    )
    op.drop_table("vessel_positions")
    op.drop_index("ix_vessels_navigation_status", table_name="vessels")
    op.drop_index("ix_vessels_vessel_type", table_name="vessels")
    op.drop_table("vessels")
    op.drop_index("ix_ports_location_gist", table_name="ports")
    op.drop_table("ports")
