"""
SQLAlchemy ORM models for junction traffic data, signals, emergencies, and forecasts.
"""

from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database import Base


class Junction(Base):
    """
    Represents a physical junction with geographic and lane metadata.
    """

    __tablename__ = "junctions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    location_lat: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    location_lng: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    num_lanes: Mapped[int] = mapped_column(Integer, default=4)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    vehicle_counts = relationship("VehicleCount", back_populates="junction")
    signal_cycles = relationship("SignalCycle", back_populates="junction")
    forecast_rows = relationship("ForecastData", back_populates="junction")


class VehicleCount(Base):
    """
    Per-frame or per-tick vehicle counts per lane with type breakdown JSON.
    """

    __tablename__ = "vehicle_counts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    junction_id: Mapped[int] = mapped_column(Integer, ForeignKey("junctions.id"))
    lane: Mapped[str] = mapped_column(String(32), nullable=False)
    count: Mapped[int] = mapped_column(Integer, default=0)
    vehicle_types: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    frame_number: Mapped[int] = mapped_column(Integer, default=0)
    timestamp: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    junction = relationship("Junction", back_populates="vehicle_counts")


class SignalCycle(Base):
    """
    Historical record of signal phase durations and associated demand.
    """

    __tablename__ = "signal_cycles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    junction_id: Mapped[int] = mapped_column(Integer, ForeignKey("junctions.id"))
    phase: Mapped[str] = mapped_column(String(32), nullable=False)
    green_duration: Mapped[float] = mapped_column(Float, default=0.0)
    vehicle_count: Mapped[int] = mapped_column(Integer, default=0)
    timestamp: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    junction = relationship("Junction", back_populates="signal_cycles")


class EmergencyEvent(Base):
    """
    Emergency corridor activations and timing comparison vs fixed-time system.
    """

    __tablename__ = "emergency_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    triggered_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    cleared_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    ambulance_lane: Mapped[str] = mapped_column(String(32), nullable=False)
    junctions_affected: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    response_time_saved: Mapped[float] = mapped_column(Float, default=0.0)
    fixed_system_delay: Mapped[float] = mapped_column(Float, default=0.0)


class ForecastData(Base):
    """
    Stored Prophet outputs for auditing and chart hydration.
    """

    __tablename__ = "forecast_data"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    junction_id: Mapped[int] = mapped_column(Integer, ForeignKey("junctions.id"))
    predicted_count: Mapped[float] = mapped_column(Float, nullable=False)
    predicted_for: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    lower_bound: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    upper_bound: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    junction = relationship("Junction", back_populates="forecast_rows")


class OfficerEvent(Base):
    """
    Periods when a traffic officer manually controls the junction.
    """

    __tablename__ = "officer_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    detected_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    handed_back_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    duration_minutes: Mapped[float] = mapped_column(Float, default=0.0)
    junction_id: Mapped[int] = mapped_column(Integer, ForeignKey("junctions.id"))


class SafetyIncident(Base):
    """
    Safety incidents (near misses, wrong-way alerts, stoppage incidents).
    """

    __tablename__ = "safety_incidents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    incident_type: Mapped[str] = mapped_column(String(64), nullable=False)
    junction_id: Mapped[int] = mapped_column(Integer, ForeignKey("junctions.id"))
    timestamp: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    vehicle_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    pedestrian_count_nearby: Mapped[int] = mapped_column(Integer, default=0)


class Event(Base):
    """
    Scheduled special events expected to produce directional surge traffic.
    """

    __tablename__ = "events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    event_date: Mapped[str] = mapped_column(String(32), nullable=False)
    event_time: Mapped[str] = mapped_column(String(32), nullable=False)
    expected_crowd: Mapped[int] = mapped_column(Integer, default=0)
    direction: Mapped[str] = mapped_column(String(16), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class AuditLog(Base):
    """
    Immutable operational audit events for auth/control/safety actions.
    """

    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    action: Mapped[str] = mapped_column(String(128), nullable=False)
    user: Mapped[str] = mapped_column(String(128), nullable=False)
    details: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
