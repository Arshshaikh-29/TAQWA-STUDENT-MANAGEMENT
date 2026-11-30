from datetime import date
from typing import Any, Dict, List, Optional

from sqlalchemy import (
    Boolean,
    Date,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin


class Student(TimestampMixin, Base):
    __tablename__ = "students"
    __table_args__ = (
        # Prevent duplicate registration for same name + DOB + phone
        UniqueConstraint("full_name", "date_of_birth", "guardian_phone", name="uq_student_identity"),
        Index("ix_students_class_batch_active", "class_id", "batch_id", "is_active"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), unique=True, index=True
    )
    student_code: Mapped[str] = mapped_column(String(30), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(140), nullable=False, index=True)
    date_of_birth: Mapped[date] = mapped_column(Date, nullable=False)
    gender: Mapped[str] = mapped_column(String(20), nullable=False)
    class_id: Mapped[int] = mapped_column(
        ForeignKey("classes.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    batch_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("batches.id", ondelete="SET NULL"), index=True
    )
    academic_year_id: Mapped[int] = mapped_column(
        ForeignKey("academic_years.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    board: Mapped[str] = mapped_column(String(60), nullable=False)
    phone: Mapped[Optional[str]] = mapped_column(String(20))
    email: Mapped[Optional[str]] = mapped_column(String(180))
    guardian_name: Mapped[str] = mapped_column(String(140), nullable=False)
    guardian_phone: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    guardian_relation: Mapped[str] = mapped_column(String(40), default="Father", nullable=False)
    address: Mapped[str] = mapped_column(Text, nullable=False)
    admission_date: Mapped[date] = mapped_column(Date, nullable=False)
    previous_school: Mapped[Optional[str]] = mapped_column(String(180))
    previous_percentage: Mapped[Optional[str]] = mapped_column(String(30))
    previous_academic_records: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON)
    photo_file_id: Mapped[Optional[str]] = mapped_column(String(64))
    document_file_ids: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)

    user: Mapped[Optional["User"]] = relationship("User")
    school_class: Mapped["SchoolClass"] = relationship("SchoolClass")
    batch: Mapped[Optional["Batch"]] = relationship("Batch")
    academic_year: Mapped["AcademicYear"] = relationship("AcademicYear")
    enrollments: Mapped[List["Enrollment"]] = relationship(
        "Enrollment", back_populates="student", cascade="all, delete-orphan"
    )
    parent_links: Mapped[List["ParentStudentLink"]] = relationship(
        "ParentStudentLink", back_populates="student", cascade="all, delete-orphan"
    )


class Parent(TimestampMixin, Base):
    __tablename__ = "parents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False, index=True
    )
    full_name: Mapped[str] = mapped_column(String(140), nullable=False)
    phone: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    email: Mapped[str] = mapped_column(String(180), nullable=False)
    occupation: Mapped[Optional[str]] = mapped_column(String(120))
    address: Mapped[Optional[str]] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    user: Mapped["User"] = relationship("User")
    student_links: Mapped[List["ParentStudentLink"]] = relationship(
        "ParentStudentLink", back_populates="parent", cascade="all, delete-orphan"
    )


class ParentStudentLink(TimestampMixin, Base):
    __tablename__ = "parent_student_links"
    __table_args__ = (
        UniqueConstraint("parent_id", "student_id", name="uq_parent_student_link"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    parent_id: Mapped[int] = mapped_column(
        ForeignKey("parents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    relationship_type: Mapped[str] = mapped_column(String(40), default="Guardian", nullable=False)
    is_primary: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    parent: Mapped["Parent"] = relationship("Parent", back_populates="student_links")
    student: Mapped["Student"] = relationship("Student", back_populates="parent_links")


class Teacher(TimestampMixin, Base):
    __tablename__ = "teachers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False, index=True
    )
    employee_code: Mapped[str] = mapped_column(String(30), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(140), nullable=False, index=True)
    phone: Mapped[str] = mapped_column(String(20), nullable=False)
    email: Mapped[str] = mapped_column(String(180), nullable=False)
    qualification: Mapped[str] = mapped_column(String(160), nullable=False)
    experience_years: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    specialization: Mapped[str] = mapped_column(String(160), nullable=False)
    joining_date: Mapped[date] = mapped_column(Date, nullable=False)
    employment_status: Mapped[str] = mapped_column(String(30), default="Active", nullable=False)
    photo_file_id: Mapped[Optional[str]] = mapped_column(String(64))
    address: Mapped[Optional[str]] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)

    user: Mapped["User"] = relationship("User")
    assignments: Mapped[List["TeacherAssignment"]] = relationship(
        "TeacherAssignment", back_populates="teacher", cascade="all, delete-orphan"
    )


class Enrollment(TimestampMixin, Base):
    __tablename__ = "enrollments"
    __table_args__ = (
        UniqueConstraint("student_id", "academic_year_id", name="uq_enrollment_student_year"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    academic_year_id: Mapped[int] = mapped_column(
        ForeignKey("academic_years.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    class_id: Mapped[int] = mapped_column(
        ForeignKey("classes.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    batch_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("batches.id", ondelete="SET NULL"), index=True
    )
    status: Mapped[str] = mapped_column(String(30), default="Active", nullable=False)  # Active, Promoted, Completed, Withdrawn
    promoted_from_class_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("classes.id", ondelete="SET NULL")
    )

    student: Mapped["Student"] = relationship("Student", back_populates="enrollments")


class TeacherAssignment(TimestampMixin, Base):
    __tablename__ = "teacher_assignments"
    __table_args__ = (
        UniqueConstraint(
            "teacher_id",
            "class_id",
            "batch_id",
            "subject_id",
            "academic_year_id",
            name="uq_teacher_assignment_scope",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    teacher_id: Mapped[int] = mapped_column(
        ForeignKey("teachers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    class_id: Mapped[int] = mapped_column(
        ForeignKey("classes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    batch_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("batches.id", ondelete="SET NULL"), index=True
    )
    subject_id: Mapped[int] = mapped_column(
        ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    academic_year_id: Mapped[int] = mapped_column(
        ForeignKey("academic_years.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    teacher: Mapped["Teacher"] = relationship("Teacher", back_populates="assignments")
    school_class: Mapped["SchoolClass"] = relationship("SchoolClass")
    batch: Mapped[Optional["Batch"]] = relationship("Batch")
    subject: Mapped["Subject"] = relationship("Subject")
