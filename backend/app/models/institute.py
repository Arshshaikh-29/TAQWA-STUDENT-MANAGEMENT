from datetime import date
from typing import Any, Dict, List, Optional

from sqlalchemy import (
    Boolean,
    Date,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin


class InstituteSettings(TimestampMixin, Base):
    __tablename__ = "institute_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    institute_name: Mapped[str] = mapped_column(
        String(180), default="Taqwa Education Hub", nullable=False
    )
    tagline: Mapped[str] = mapped_column(
        String(255),
        default="Study Centre | Counseling Services | Education Hub",
        nullable=False,
    )
    address: Mapped[str] = mapped_column(
        Text,
        default="Dost Apartment, Room 202, Tanwar Nagar, Near NCP Office, Mumbra, Maharashtra, India",
        nullable=False,
    )
    contact_phone: Mapped[str] = mapped_column(String(30), default="9004698510", nullable=False)
    contact_email: Mapped[Optional[str]] = mapped_column(String(180))
    principal_name: Mapped[str] = mapped_column(String(140), default="Principal, Taqwa Education Hub")
    # Default coordinates: Tanwar Nagar, Mumbra, Thane, Maharashtra
    geofence_latitude: Mapped[float] = mapped_column(Float, default=19.1765, nullable=False)
    geofence_longitude: Mapped[float] = mapped_column(Float, default=73.0258, nullable=False)
    geofence_radius_meters: Mapped[int] = mapped_column(Integer, default=200, nullable=False)
    low_attendance_threshold: Mapped[float] = mapped_column(Float, default=75.0, nullable=False)
    supported_boards: Mapped[List[str]] = mapped_column(
        JSON, default=lambda: ["Maharashtra State Board", "CBSE", "ICSE"], nullable=False
    )
    report_card_templates: Mapped[Dict[str, Any]] = mapped_column(
        JSON,
        default=lambda: {
            "SSC": {"title": "SSC Academic Progress Report", "show_rank": True, "passing_percent": 35},
            "HSC": {"title": "HSC Senior Secondary Progress Report", "show_rank": True, "passing_percent": 35},
            "CBSE": {"title": "CBSE Comprehensive Progress Report", "show_rank": False, "passing_percent": 33},
            "ICSE": {"title": "ICSE Scholastic Performance Report", "show_rank": True, "passing_percent": 35},
        },
        nullable=False,
    )
    whatsapp_integration_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class AcademicYear(TimestampMixin, Base):
    __tablename__ = "academic_years"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)  # e.g., 2026-2027
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    is_current: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)


class SchoolClass(TimestampMixin, Base):
    __tablename__ = "classes"
    __table_args__ = (
        UniqueConstraint("standard", "board", "division", name="uq_class_std_board_div"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(80), nullable=False)  # e.g., Std 10 - SSC - A
    standard: Mapped[int] = mapped_column(Integer, nullable=False, index=True)  # 5 to 12
    board: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    division: Mapped[str] = mapped_column(String(20), default="A", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    batches: Mapped[List["Batch"]] = relationship("Batch", back_populates="school_class")
    subjects: Mapped[List["Subject"]] = relationship("Subject", back_populates="school_class")


class Batch(TimestampMixin, Base):
    __tablename__ = "batches"
    __table_args__ = (
        UniqueConstraint("class_id", "name", name="uq_batch_class_name"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    class_id: Mapped[int] = mapped_column(
        ForeignKey("classes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(80), nullable=False)  # Morning Batch, Evening Batch
    timing: Mapped[str] = mapped_column(String(80), nullable=False)  # e.g., 07:30 AM - 09:30 AM
    room: Mapped[Optional[str]] = mapped_column(String(50))
    capacity: Mapped[int] = mapped_column(Integer, default=40, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    school_class: Mapped["SchoolClass"] = relationship("SchoolClass", back_populates="batches")


class Subject(TimestampMixin, Base):
    __tablename__ = "subjects"
    __table_args__ = (
        UniqueConstraint("class_id", "name", name="uq_subject_class_name"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    class_id: Mapped[int] = mapped_column(
        ForeignKey("classes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    code: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    max_marks: Mapped[float] = mapped_column(Float, default=100.0, nullable=False)
    total_chapters: Mapped[int] = mapped_column(Integer, default=12, nullable=False)
    completed_chapters: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    school_class: Mapped["SchoolClass"] = relationship("SchoolClass", back_populates="subjects")
