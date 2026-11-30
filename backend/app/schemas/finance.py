from datetime import date
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class FeeStructureCreate(BaseModel):
    student_id: int
    academic_year_id: int
    billing_plan: str = Field(default="Monthly", pattern="^(Monthly|Installment|Annual)$")
    tuition_fee: float = Field(gt=0)
    discount_amount: float = Field(default=0.0, ge=0)
    scholarship_amount: float = Field(default=0.0, ge=0)
    concession_amount: float = Field(default=0.0, ge=0)
    concession_reason: Optional[str] = Field(default=None, max_length=255)
    due_day_of_month: int = Field(default=10, ge=1, le=28)
    installment_schedule: List[Dict[str, Any]] = []
    next_due_date: Optional[date] = None


class FeeStructureUpdate(BaseModel):
    billing_plan: Optional[str] = Field(default=None, pattern="^(Monthly|Installment|Annual)$")
    tuition_fee: Optional[float] = Field(default=None, gt=0)
    discount_amount: Optional[float] = Field(default=None, ge=0)
    scholarship_amount: Optional[float] = Field(default=None, ge=0)
    concession_amount: Optional[float] = Field(default=None, ge=0)
    concession_reason: Optional[str] = Field(default=None, max_length=255)
    due_day_of_month: Optional[int] = Field(default=None, ge=1, le=28)
    installment_schedule: Optional[List[Dict[str, Any]]] = None
    next_due_date: Optional[date] = None


class PaymentRecordCreate(BaseModel):
    fee_structure_id: int
    amount: float = Field(gt=0)
    payment_date: date
    payment_mode: str = Field(pattern="^(Cash|UPI|Bank Transfer|Cheque|Razorpay)$")
    reference_number: Optional[str] = Field(default=None, max_length=120)
    idempotency_key: Optional[str] = Field(default=None, max_length=120)
    remarks: Optional[str] = Field(default=None, max_length=255)


class RazorpayOrderCreateRequest(BaseModel):
    fee_structure_id: int
    amount: float = Field(gt=0)


class RazorpayVerifyRequest(BaseModel):
    fee_structure_id: int
    amount: float = Field(gt=0)
    razorpay_order_id: str
    razorpay_payment_id: str
    razorpay_signature: str


class ExpenseCreate(BaseModel):
    title: str = Field(min_length=2, max_length=160)
    category: str = Field(
        pattern="^(Rent|Electricity|Faculty Salary|Printing|Stationery|Maintenance|Marketing|Other)$"
    )
    amount: float = Field(gt=0)
    expense_date: date
    payment_mode: str = Field(default="Bank Transfer", max_length=30)
    vendor_name: Optional[str] = Field(default=None, max_length=140)
    reference_number: Optional[str] = Field(default=None, max_length=100)
    notes: Optional[str] = None
