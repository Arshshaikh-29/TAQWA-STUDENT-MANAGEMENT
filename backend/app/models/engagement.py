from datetime import date, datetime
from typing import Any, Dict, List, Optional

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.base import TimestampMixin, utcnow


class AdmissionEnquiry(TimestampMixin, Base):
    __tablename__ = "admission_enquiries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    student_name: Mapped[str] = mapped_column(String(140), nullable=False, index=True)
    parent_name: Mapped[str] = mapped_column(String(140), nullable=False)
    parent_contact: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    interested_standard: Mapped[int] = mapped_column(Integer, nullable=False)
    board: Mapped[str] = mapped_column(String(60), nullable=False)
    source: Mapped[str] = mapped_column(String(60), default="Walk-in", nullable=False)
    status: Mapped[str] = mapped_column(
        String(30), default="New", nullable=False, index=True
    )  # New, Contacted, Interested, Follow-up, Admitted, Not Interested
    counsellor_user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    follow_up_date: Mapped[Optional[date]] = mapped_column(Date, index=True)
    remarks: Mapped[Optional[str]] = mapped_column(Text)
    converted_student_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("students.id", ondelete="SET NULL")
    )


class ParentMeeting(TimestampMixin, Base):
    __tablename__ = "parent_meetings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    parent_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("parents.id", ondelete="SET NULL"), index=True
    )
    teacher_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("teachers.id", ondelete="SET NULL"), index=True
    )
    meeting_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    time_slot: Mapped[str] = mapped_column(String(50), nullable=False)
    status: Mapped[str] = mapped_column(
        String(30), default="Scheduled", nullable=False
    )  # Scheduled, Completed, Cancelled, Parent Absent
    parent_attended: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    academic_concerns: Mapped[Optional[str]] = mapped_column(Text)
    meeting_remarks: Mapped[Optional[str]] = mapped_column(Text)
    follow_up_actions: Mapped[Optional[str]] = mapped_column(Text)


class Notification(TimestampMixin, Base):
    __tablename__ = "notifications"
    __table_args__ = (
        Index("ix_notifications_user_read", "recipient_user_id", "is_read"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    recipient_user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    target_role: Mapped[Optional[str]] = mapped_column(String(40), index=True)
    target_class_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("classes.id", ondelete="CASCADE"), index=True
    )
    category: Mapped[str] = mapped_column(
        String(40), nullable=False, index=True
    )  # Homework, Attendance, Examinations, Marks, Fees, Timetable, Announcements, Parent Meetings, Notices
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_by_user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )


class StudentRemark(TimestampMixin, Base):
    __tablename__ = "student_remarks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    teacher_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("teachers.id", ondelete="SET NULL"), index=True
    )
    author_user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    category: Mapped[str] = mapped_column(
        String(40), default="Academic", nullable=False
    )  # Academic, Attendance, Homework, Conduct, Appreciation
    remark: Mapped[str] = mapped_column(Text, nullable=False)
    visible_to_parent: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class RCARecord(TimestampMixin, Base):
    __tablename__ = "rca_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    created_by_user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    support_priority: Mapped[str] = mapped_column(
        String(30), default="Moderate", nullable=False
    )  # On Track, Moderate, High Support Needed
    measured_metrics: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    advisory_recommendations: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    weak_topics: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    teacher_observations: Mapped[Optional[str]] = mapped_column(Text)
    remedial_plan: Mapped[Optional[str]] = mapped_column(Text)
    extra_practice_assigned: Mapped[Optional[str]] = mapped_column(Text)
    status: Mapped[str] = mapped_column(
        String(30), default="Open", nullable=False
    )  # Open, In Progress, Improved, Resolved


class AuditLog(Base):
    __tablename__ = "audit_logs"
    __table_args__ = (
        Index("ix_audit_logs_action_created", "action", "created_at"),
        Index("ix_audit_logs_actor_created", "actor_user_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    actor_user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    actor_role: Mapped[Optional[str]] = mapped_column(String(40))
    action: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    entity_type: Mapped[str] = mapped_column(String(60), nullable=False)
    entity_id: Mapped[Optional[str]] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(20), default="success", nullable=False)
    ip_address: Mapped[Optional[str]] = mapped_column(String(64))
    user_agent: Mapped[Optional[str]] = mapped_column(String(255))
    details: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False, index=True
    )


class UploadedFile(TimestampMixin, Base):
    __tablename__ = "uploaded_files"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    file_uuid: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    original_name: Mapped[str] = mapped_column(String(180), nullable=False)
    stored_path: Mapped[str] = mapped_column(String(255), nullable=False)
    content_type: Mapped[str] = mapped_column(String(100), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    scope_type: Mapped[str] = mapped_column(
        String(40), nullable=False, index=True
    )  # student_photo, student_doc, teacher_photo, homework, submission, study_material
    scope_class_id: Mapped[Optional[int]] = mapped_column(Integer, index=True)
    scope_student_id: Mapped[Optional[int]] = mapped_column(Integer, index=True)
    uploaded_by_user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
