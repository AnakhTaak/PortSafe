from datetime import datetime
from typing import Any
from uuid import UUID

from geoalchemy2 import Geometry
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Uuid,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class PortRecord(Base):
    __tablename__ = "ports"
    __table_args__ = (
        CheckConstraint(
            "map_zoom >= 0 AND map_zoom <= 24",
            name="ck_ports_map_zoom",
        ),
        CheckConstraint(
            "ST_X(location) >= -180 AND ST_X(location) <= 180 "
            "AND ST_Y(location) >= -90 AND ST_Y(location) <= 90",
            name="ck_ports_location_bounds",
        ),
        Index("ix_ports_location_gist", "location", postgresql_using="gist"),
    )

    port_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    region: Mapped[str] = mapped_column(String(120), nullable=False)
    country: Mapped[str] = mapped_column(String(120), nullable=False)
    timezone: Mapped[str] = mapped_column(String(64), nullable=False)
    location: Mapped[Any] = mapped_column(
        Geometry(geometry_type="POINT", srid=4326, spatial_index=False),
        nullable=False,
    )
    map_zoom: Mapped[float] = mapped_column(Float, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )


class VesselRecord(Base):
    __tablename__ = "vessels"
    __table_args__ = (
        CheckConstraint(
            "vessel_type IN ('Container', 'Cargo', 'Tanker', 'Passenger', 'Other')",
            name="ck_vessels_vessel_type",
        ),
        CheckConstraint(
            "navigation_status IN ('Under way', 'At anchor', 'Moored')",
            name="ck_vessels_navigation_status",
        ),
        Index("ix_vessels_vessel_type", "vessel_type"),
        Index("ix_vessels_navigation_status", "navigation_status"),
    )

    vessel_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    vessel_type: Mapped[str] = mapped_column(String(32), nullable=False)
    navigation_status: Mapped[str] = mapped_column(String(32), nullable=False)
    destination: Mapped[str] = mapped_column(String(120), nullable=False)
    estimated_arrival: Mapped[str] = mapped_column(String(40), nullable=False)
    data_source: Mapped[str] = mapped_column(String(64), nullable=False)
    is_simulated: Mapped[bool] = mapped_column(Boolean, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )


class VesselPositionRecord(Base):
    __tablename__ = "vessel_positions"
    __table_args__ = (
        CheckConstraint(
            "speed_knots >= 0 AND speed_knots <= 100",
            name="ck_vessel_positions_speed",
        ),
        CheckConstraint(
            "heading_degrees >= 0 AND heading_degrees < 360",
            name="ck_vessel_positions_heading",
        ),
        CheckConstraint(
            "ST_SRID(location) = 4326",
            name="ck_vessel_positions_location_srid",
        ),
        CheckConstraint(
            "ST_X(location) >= -180 AND ST_X(location) <= 180 "
            "AND ST_Y(location) >= -90 AND ST_Y(location) <= 90",
            name="ck_vessel_positions_location_bounds",
        ),
        Index(
            "ix_vessel_positions_vessel_recorded_at",
            "vessel_id",
            "recorded_at",
        ),
        Index(
            "ix_vessel_positions_port_recorded_at",
            "port_id",
            "recorded_at",
        ),
        Index(
            "ix_vessel_positions_location_gist",
            "location",
            postgresql_using="gist",
        ),
    )

    position_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    vessel_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("vessels.vessel_id", ondelete="RESTRICT"),
        nullable=False,
    )
    port_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("ports.port_id", ondelete="RESTRICT"),
        nullable=False,
    )
    location: Mapped[Any] = mapped_column(
        Geometry(geometry_type="POINT", srid=4326, spatial_index=False),
        nullable=False,
    )
    speed_knots: Mapped[float] = mapped_column(Float, nullable=False)
    heading_degrees: Mapped[float] = mapped_column(Float, nullable=False)
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    data_source: Mapped[str] = mapped_column(String(64), nullable=False)
    is_simulated: Mapped[bool] = mapped_column(Boolean, nullable=False)


class PortStatisticRecord(Base):
    __tablename__ = "port_statistics"
    __table_args__ = (
        CheckConstraint(
            "active_vessels >= 0",
            name="ck_port_statistics_active_vessels",
        ),
        CheckConstraint("arrivals >= 0", name="ck_port_statistics_arrivals"),
        CheckConstraint("departures >= 0", name="ck_port_statistics_departures"),
        CheckConstraint(
            "average_turnaround_hours >= 0",
            name="ck_port_statistics_turnaround",
        ),
        Index(
            "ix_port_statistics_port_recorded_at",
            "port_id",
            "recorded_at",
        ),
    )

    statistic_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    port_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("ports.port_id", ondelete="RESTRICT"),
        nullable=False,
    )
    active_vessels: Mapped[int] = mapped_column(Integer, nullable=False)
    arrivals: Mapped[int] = mapped_column(Integer, nullable=False)
    departures: Mapped[int] = mapped_column(Integer, nullable=False)
    average_turnaround_hours: Mapped[float] = mapped_column(
        Numeric(8, 2),
        nullable=False,
    )
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    data_source: Mapped[str] = mapped_column(String(64), nullable=False)
    is_simulated: Mapped[bool] = mapped_column(Boolean, nullable=False)
