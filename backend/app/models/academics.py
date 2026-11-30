from datetime import date, datetime, time
from typing import List, Optional

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    Time,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin


class Examination(TimestampMixin, Base):
    __tablename__ = "examinations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    category: Mapped[str] = mapped_column(
        String(50), nullable=False, index=True
    )  # Weekly Test, Chapter Test, Unit Test, Preliminary Examination, Board Preparation, Mock Examination
    class_id: Mapped[int] = mapped_column(
        ForeignKey("classes.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    batch_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("batches.id", ondelete="SET NULL"), index=True
    )
    academic_year_id: Mapped[int] = mapped_column(
        ForeignKey("academic_years.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    board_template: Mapped[str] = mapped_column(String(20), default="SSC", nullable=False)  # SSC, HSC, CBSE, ICSE
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    is_published: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)

    school_class: Mapped["SchoolClass"] = relationship("SchoolClass")
    exam_subjects: Mapped[List["ExaminationSubject"]] = relationship(
        "ExaminationSubject", back_populates="examination", cascade="all, delete-orphan"
    )


class ExaminationSubject(TimestampMixin, Base):
    __tablename__ = "examination_subjects"
    __table_args__ = (
        UniqueConstraint("examination_id", "subject_id", name="uq_exam_subject"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    examination_id: Mapped[int] = mapped_column(
        ForeignKey("examinations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    subject_id: Mapped[int] = mapped_column(
        ForeignKey("subjects.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    max_marks: Mapped[float] = mapped_column(Float, nullable=False)
    passing_marks: Mapped[float] = mapped_column(Float, nullable=False)
    exam_date: Mapped[Optional[date]] = mapped_column(Date)

    examination: Mapped["Examination"] = relationship("Examination", back_populates="exam_subjects")
    subject: Mapped["Subject"] = relationship("Subject")


class Mark(TimestampMixin, Base):
    __tablename__ = "marks"
    __table_args__ = (
        UniqueConstraint("examination_subject_id", "student_id", name="uq_mark_exam_subject_student"),
        Index("ix_marks_student_exam", "student_id", "examination_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    examination_id: Mapped[int] = mapped_column(
        ForeignKey("examinations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    examination_subject_id: Mapped[int] = mapped_column(
        ForeignKey("examination_subjects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    marks_obtained: Mapped[Optional[float]] = mapped_column(Float)
    is_absent: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    remarks: Mapped[Optional[str]] = mapped_column(String(255))
    entered_by_user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    corrected_by_user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    correction_reason: Mapped[Optional[str]] = mapped_column(Text)

    student: Mapped["Student"] = relationship("Student")
    examination_subject: Mapped["ExaminationSubject"] = relationship("ExaminationSubject")


class Homework(TimestampMixin, Base):
    __tablename__ = "homework"
    __table_args__ = (Index("ix_homework_class_due", "class_id", "due_date"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    chapter_name: Mapped[Optional[str]] = mapped_column(String(140))
    class_id: Mapped[int] = mapped_column(
        ForeignKey("classes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    batch_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("batches.id", ondelete="SET NULL"), index=True
    )
    subject_id: Mapped[int] = mapped_column(
        ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    teacher_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("teachers.id", ondelete="SET NULL"), index=True
    )
    due_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    allow_submission: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    attachment_file_id: Mapped[Optional[str]] = mapped_column(String(64))
    is_important_questions: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    submissions: Mapped[List["HomeworkSubmission"]] = relationship(
        "HomeworkSubmission", back_populates="homework", cascade="all, delete-orphan"
    )


class HomeworkSubmission(TimestampMixin, Base):
    __tablename__ = "homework_submissions"
    __table_args__ = (
        UniqueConstraint("homework_id", "student_id", name="uq_hw_submission_student"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    homework_id: Mapped[int] = mapped_column(
        ForeignKey("homework.id", ondelete="CASCADE"), nullable=False, index=True
    )
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(
        String(30), default="Submitted", nullable=False
    )  # Pending, Submitted, Checked, Late, Incomplete
    submission_text: Mapped[Optional[str]] = mapped_column(Text)
    attachment_file_id: Mapped[Optional[str]] = mapped_column(String(64))
    submitted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    teacher_feedback: Mapped[Optional[str]] = mapped_column(Text)

    homework: Mapped["Homework"] = relationship("Homework", back_populates="submissions")
    student: Mapped["Student"] = relationship("Student")


class StudyMaterial(TimestampMixin, Base):
    __tablename__ = "study_materials"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    category: Mapped[str] = mapped_column(
        String(50), nullable=False
    )  # Notes, Question Paper, Important Questions, Formula Sheet, Reference
    chapter_name: Mapped[Optional[str]] = mapped_column(String(140))
    description: Mapped[Optional[str]] = mapped_column(Text)
    class_id: Mapped[int] = mapped_column(
        ForeignKey("classes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    batch_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("batches.id", ondelete="SET NULL"), index=True
    )
    subject_id: Mapped[int] = mapped_column(
        ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    uploaded_by_user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    file_id: Mapped[Optional[str]] = mapped_column(String(64))


class Timetable(TimestampMixin, Base):
    __tablename__ = "timetable"
    __table_args__ = (
        Index("ix_timetable_teacher_day", "teacher_id", "day_of_week"),
        Index("ix_timetable_class_day", "class_id", "day_of_week"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    academic_year_id: Mapped[int] = mapped_column(
        ForeignKey("academic_years.id", ondelete="RESTRICT"), nullable=False, index=True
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
    teacher_id: Mapped[int] = mapped_column(
        ForeignKey("teachers.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    substitute_teacher_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("teachers.id", ondelete="SET NULL")
    )
    day_of_week: Mapped[int] = mapped_column(Integer, nullable=False)  # 0=Mon .. 6=Sun
    start_time: Mapped[time] = mapped_column(Time, nullable=False)
    end_time: Mapped[time] = mapped_column(Time, nullable=False)
    room: Mapped[str] = mapped_column(String(50), default="Room 202", nullable=False)
    is_cancelled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    cancellation_note: Mapped[Optional[str]] = mapped_column(String(255))


class TeacherLeave(TimestampMixin, Base):
    __tablename__ = "teacher_leaves"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    teacher_id: Mapped[int] = mapped_column(
        ForeignKey("teachers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="Pending", nullable=False)  # Pending, Approved, Rejected
    reviewed_by_user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    review_remarks: Mapped[Optional[str]] = mapped_column(String(255))
    substitute_teacher_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("teachers.id", ondelete="SET NULL")
    )
