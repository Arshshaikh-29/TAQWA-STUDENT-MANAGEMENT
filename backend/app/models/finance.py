from datetime import date, datetime
from typing import Any, Dict, List, Optional

from sqlalchemy import (
    Date,
    DateTime,
    Float,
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
from app.models.base import TimestampMixin, utcnow


class FeeStructure(TimestampMixin, Base):
    __tablename__ = "fee_structures"
    __table_args__ = (
        UniqueConstraint("student_id", "academic_year_id", name="uq_fee_student_year"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    academic_year_id: Mapped[int] = mapped_column(
        ForeignKey("academic_years.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    billing_plan: Mapped[str] = mapped_column(
        String(30), default="Monthly", nullable=False
    )  # Monthly, Installment, Annual
    tuition_fee: Mapped[float] = mapped_column(Float, nullable=False)
    discount_amount: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    scholarship_amount: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    concession_amount: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    concession_reason: Mapped[Optional[str]] = mapped_column(String(255))
    net_payable: Mapped[float] = mapped_column(Float, nullable=False)
    due_day_of_month: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    installment_schedule: Mapped[List[Dict[str, Any]]] = mapped_column(
        JSON, default=list, nullable=False
    )  # [{"label": "Q1", "due_date": "2026-07-10", "amount": 6000}]
    next_due_date: Mapped[Optional[date]] = mapped_column(Date)

    student: Mapped["Student"] = relationship("Student")
    payments: Mapped[List["Payment"]] = relationship("Payment", back_populates="fee_structure")


class Payment(TimestampMixin, Base):
    __tablename__ = "payments"
    __table_args__ = (
        Index("ix_payments_student_date", "student_id", "payment_date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    fee_structure_id: Mapped[int] = mapped_column(
        ForeignKey("fee_structures.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    amount: Mapped[float] = mapped_column(Float, nullable=False)
    payment_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    payment_mode: Mapped[str] = mapped_column(
        String(30), nullable=False
    )  # Cash, UPI, Bank Transfer, Cheque, Razorpay
    status: Mapped[str] = mapped_column(
        String(30), default="Completed", nullable=False
    )  # Completed, Pending, Failed, Refunded
    reference_number: Mapped[Optional[str]] = mapped_column(String(120))
    idempotency_key: Mapped[Optional[str]] = mapped_column(String(120), unique=True, index=True)
    razorpay_order_id: Mapped[Optional[str]] = mapped_column(String(120), index=True)
    razorpay_payment_id: Mapped[Optional[str]] = mapped_column(String(120), unique=True)
    remarks: Mapped[Optional[str]] = mapped_column(String(255))
    recorded_by_user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )

    fee_structure: Mapped["FeeStructure"] = relationship("FeeStructure", back_populates="payments")
    receipt: Mapped[Optional["Receipt"]] = relationship(
        "Receipt", back_populates="payment", uselist=False
    )


class Receipt(TimestampMixin, Base):
    __tablename__ = "receipts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    receipt_number: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    payment_id: Mapped[int] = mapped_column(
        ForeignKey("payments.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    issued_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    amount: Mapped[float] = mapped_column(Float, nullable=False)
    issued_by_user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )

    payment: Mapped["Payment"] = relationship("Payment", back_populates="receipt")


class Expense(TimestampMixin, Base):
    __tablename__ = "expenses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    category: Mapped[str] = mapped_column(
        String(60), nullable=False, index=True
    )  # Rent, Electricity, Faculty Salary, Printing, Stationery, Maintenance, Marketing, Other
    amount: Mapped[float] = mapped_column(Float, nullable=False)
    expense_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    payment_mode: Mapped[str] = mapped_column(String(30), default="Bank Transfer", nullable=False)
    vendor_name: Mapped[Optional[str]] = mapped_column(String(140))
    reference_number: Mapped[Optional[str]] = mapped_column(String(100))
    notes: Mapped[Optional[str]] = mapped_column(Text)
    recorded_by_user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
