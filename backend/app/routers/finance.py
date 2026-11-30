import json
from collections import defaultdict
from datetime import date, datetime, timezone
from typing import Dict, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from fastapi.responses import Response
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.core.audit import record_audit_log
from app.core.database import get_db
from app.core.dependencies import (
    ADMIN_ROLES,
    ROLE_PARENT,
    ROLE_STUDENT,
    assert_student_access,
    get_current_user,
    get_parent_linked_student_ids,
    get_student_for_user,
    require_permission,
    require_roles,
)
from app.models.auth import User
from app.models.finance import Expense, FeeStructure, Payment, Receipt
from app.models.institute import InstituteSettings, SchoolClass
from app.models.people import Student
from app.schemas.finance import (
    ExpenseCreate,
    FeeStructureCreate,
    FeeStructureUpdate,
    PaymentRecordCreate,
    RazorpayOrderCreateRequest,
    RazorpayVerifyRequest,
)
from app.services.pdf_service import generate_fee_receipt_pdf
from app.services.razorpay_service import (
    create_razorpay_order,
    is_razorpay_configured,
    verify_razorpay_payment_signature,
    verify_razorpay_webhook_signature,
)

router = APIRouter(prefix="/finance", tags=["Fees & Financial Management"])


def _next_receipt_number(db: Session, year: int) -> str:
    prefix = f"TEH-RCP-{year}-"
    cnt = db.execute(select(func.count(Receipt.id)).where(Receipt.receipt_number.like(f"{prefix}%"))).scalar_one() + 1
    while True:
        candidate = f"{prefix}{cnt:05d}"
        if not db.execute(select(Receipt.id).where(Receipt.receipt_number == candidate)).scalar_one_or_none():
            return candidate
        cnt += 1


def _serialize_fee(db: Session, fs: FeeStructure):
    st = db.get(Student, fs.student_id)
    sc = db.get(SchoolClass, st.class_id) if st else None
    payments = db.execute(
        select(Payment)
        .where(Payment.fee_structure_id == fs.id, Payment.status == "Completed")
        .order_by(desc(Payment.payment_date))
    ).scalars().all()
    total_paid = round(sum(p.amount for p in payments), 2)
    balance_due = round(max(0.0, fs.net_payable - total_paid), 2)
    today = date.today()
    if balance_due <= 0:
        fee_status = "Paid"
    elif fs.next_due_date and fs.next_due_date < today:
        fee_status = "Overdue"
    elif total_paid > 0:
        fee_status = "Partial"
    else:
        fee_status = "Pending"

    receipts = db.execute(select(Receipt).where(Receipt.student_id == fs.student_id)).scalars().all()
    receipt_by_payment = {r.payment_id: r for r in receipts}

    return {
        "id": fs.id,
        "student_id": fs.student_id,
        "student_code": st.student_code if st else "",
        "student_name": st.full_name if st else "",
        "class_name": sc.name if sc else "",
        "academic_year_id": fs.academic_year_id,
        "billing_plan": fs.billing_plan,
        "tuition_fee": fs.tuition_fee,
        "discount_amount": fs.discount_amount,
        "scholarship_amount": fs.scholarship_amount,
        "concession_amount": fs.concession_amount,
        "concession_reason": fs.concession_reason,
        "net_payable": fs.net_payable,
        "total_paid": total_paid,
        "balance_due": balance_due,
        "status": fee_status,
        "due_day_of_month": fs.due_day_of_month,
        "next_due_date": str(fs.next_due_date) if fs.next_due_date else None,
        "installment_schedule": fs.installment_schedule or [],
        "payments": [
            {
                "id": p.id,
                "amount": p.amount,
                "payment_date": str(p.payment_date),
                "payment_mode": p.payment_mode,
                "status": p.status,
                "reference_number": p.reference_number,
                "remarks": p.remarks,
                "receipt_id": receipt_by_payment[p.id].id if p.id in receipt_by_payment else None,
                "receipt_number": receipt_by_payment[p.id].receipt_number if p.id in receipt_by_payment else None,
            }
            for p in payments
        ],
    }


@router.get("/fees")
def list_fee_structures(
    student_id: Optional[int] = None,
    status_filter: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    role = current_user.role.name
    # Teachers are strictly prohibited from financial administration
    if role == "teacher":
        raise HTTPException(status_code=403, detail="Teachers are not authorized to access financial records.")

    stmt = select(FeeStructure).order_by(desc(FeeStructure.created_at))
    if role == ROLE_STUDENT:
        st = get_student_for_user(db, current_user)
        stmt = stmt.where(FeeStructure.student_id == st.id)
    elif role == ROLE_PARENT:
        linked = get_parent_linked_student_ids(db, current_user)
        if student_id and student_id not in linked:
            raise HTTPException(status_code=403, detail="Student not linked to your account.")
        stmt = stmt.where(FeeStructure.student_id.in_(linked)) if linked else stmt.where(FeeStructure.id == -1)
    else:
        if student_id:
            stmt = stmt.where(FeeStructure.student_id == student_id)

    if student_id and role == ROLE_PARENT:
        stmt = stmt.where(FeeStructure.student_id == student_id)

    rows = [_serialize_fee(db, fs) for fs in db.execute(stmt).scalars().all()]
    if status_filter:
        rows = [r for r in rows if r["status"].lower() == status_filter.lower()]
    return rows


@router.post("/fees", status_code=status.HTTP_201_CREATED)
def create_fee_structure(
    payload: FeeStructureCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("finance.manage")),
):
    if not db.get(Student, payload.student_id):
        raise HTTPException(status_code=404, detail="Student not found.")

    dup = db.execute(
        select(FeeStructure).where(
            FeeStructure.student_id == payload.student_id,
            FeeStructure.academic_year_id == payload.academic_year_id,
        )
    ).scalar_one_or_none()
    if dup:
        raise HTTPException(status_code=400, detail="Fee structure already exists for this student and academic year.")

    total_relief = payload.discount_amount + payload.scholarship_amount + payload.concession_amount
    if total_relief > payload.tuition_fee:
        raise HTTPException(status_code=400, detail="Total discounts/concessions cannot exceed tuition fee.")

    net_payable = round(payload.tuition_fee - total_relief, 2)
    fs = FeeStructure(
        student_id=payload.student_id,
        academic_year_id=payload.academic_year_id,
        billing_plan=payload.billing_plan,
        tuition_fee=payload.tuition_fee,
        discount_amount=payload.discount_amount,
        scholarship_amount=payload.scholarship_amount,
        concession_amount=payload.concession_amount,
        concession_reason=payload.concession_reason,
        net_payable=net_payable,
        due_day_of_month=payload.due_day_of_month,
        installment_schedule=payload.installment_schedule,
        next_due_date=payload.next_due_date,
    )
    db.add(fs)
    db.flush()
    record_audit_log(
        db,
        action="finance.fee_structure_created",
        entity_type="fee_structure",
        entity_id=str(fs.id),
        actor_user_id=current_user.id,
        actor_role=current_user.role.name,
        details={"student_id": fs.student_id, "net_payable": net_payable},
        request=request,
    )
    db.commit()
    return _serialize_fee(db, fs)


@router.patch("/fees/{fee_id}")
def update_fee_structure(
    fee_id: int,
    payload: FeeStructureUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("finance.manage")),
):
    fs = db.get(FeeStructure, fee_id)
    if not fs:
        raise HTTPException(status_code=404, detail="Fee structure not found.")

    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(fs, k, v)
    relief = fs.discount_amount + fs.scholarship_amount + fs.concession_amount
    if relief > fs.tuition_fee:
        raise HTTPException(status_code=400, detail="Concessions exceed tuition fee.")
    fs.net_payable = round(fs.tuition_fee - relief, 2)

    record_audit_log(
        db,
        action="finance.fee_structure_updated",
        entity_type="fee_structure",
        entity_id=str(fs.id),
        actor_user_id=current_user.id,
        actor_role=current_user.role.name,
        details={"net_payable": fs.net_payable},
        request=request,
    )
    db.commit()
    return _serialize_fee(db, fs)


def _create_payment_and_receipt(
    db: Session,
    *,
    fs: FeeStructure,
    amount: float,
    payment_date: date,
    payment_mode: str,
    reference_number: Optional[str],
    idempotency_key: Optional[str],
    razorpay_order_id: Optional[str] = None,
    razorpay_payment_id: Optional[str] = None,
    remarks: Optional[str] = None,
    actor_user_id: Optional[int] = None,
) -> tuple[Payment, Receipt, bool]:
    # Idempotency guard
    if idempotency_key:
        existing = db.execute(
            select(Payment).where(Payment.idempotency_key == idempotency_key)
        ).scalar_one_or_none()
        if existing:
            rcp = db.execute(select(Receipt).where(Receipt.payment_id == existing.id)).scalar_one()
            return existing, rcp, True
    if razorpay_payment_id:
        existing = db.execute(
            select(Payment).where(Payment.razorpay_payment_id == razorpay_payment_id)
        ).scalar_one_or_none()
        if existing:
            rcp = db.execute(select(Receipt).where(Receipt.payment_id == existing.id)).scalar_one()
            return existing, rcp, True

    payment = Payment(
        fee_structure_id=fs.id,
        student_id=fs.student_id,
        amount=round(amount, 2),
        payment_date=payment_date,
        payment_mode=payment_mode,
        status="Completed",
        reference_number=reference_number,
        idempotency_key=idempotency_key,
        razorpay_order_id=razorpay_order_id,
        razorpay_payment_id=razorpay_payment_id,
        remarks=remarks,
        recorded_by_user_id=actor_user_id,
    )
    db.add(payment)
    db.flush()

    receipt = Receipt(
        receipt_number=_next_receipt_number(db, payment_date.year),
        payment_id=payment.id,
        student_id=fs.student_id,
        issued_at=datetime.now(timezone.utc),
        amount=payment.amount,
        issued_by_user_id=actor_user_id,
    )
    db.add(receipt)
    db.flush()
    return payment, receipt, False


@router.post("/payments", status_code=status.HTTP_201_CREATED)
def record_payment(
    payload: PaymentRecordCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("finance.manage")),
):
    fs = db.get(FeeStructure, payload.fee_structure_id)
    if not fs:
        raise HTTPException(status_code=404, detail="Fee structure not found.")

    payment, receipt, deduplicated = _create_payment_and_receipt(
        db,
        fs=fs,
        amount=payload.amount,
        payment_date=payload.payment_date,
        payment_mode=payload.payment_mode,
        reference_number=payload.reference_number,
        idempotency_key=payload.idempotency_key,
        remarks=payload.remarks,
        actor_user_id=current_user.id,
    )
    if not deduplicated:
        record_audit_log(
            db,
            action="finance.payment_recorded",
            entity_type="payment",
            entity_id=str(payment.id),
            actor_user_id=current_user.id,
            actor_role=current_user.role.name,
            details={
                "student_id": fs.student_id,
                "amount": payment.amount,
                "mode": payment.payment_mode,
                "receipt_number": receipt.receipt_number,
            },
            request=request,
        )
    db.commit()
    return {
        "payment_id": payment.id,
        "receipt_id": receipt.id,
        "receipt_number": receipt.receipt_number,
        "amount": payment.amount,
        "idempotent_replay": deduplicated,
    }


@router.post("/razorpay/order")
async def create_online_order(
    payload: RazorpayOrderCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    fs = db.get(FeeStructure, payload.fee_structure_id)
    if not fs:
        raise HTTPException(status_code=404, detail="Fee structure not found.")
    if current_user.role.name == "teacher":
        raise HTTPException(status_code=403, detail="Unauthorized.")
    assert_student_access(db, current_user, fs.student_id)
    return await create_razorpay_order(payload.amount, f"TEH-FEE-{fs.id}-{int(datetime.now().timestamp())}")


@router.post("/razorpay/verify")
def verify_online_payment(
    payload: RazorpayVerifyRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    fs = db.get(FeeStructure, payload.fee_structure_id)
    if not fs:
        raise HTTPException(status_code=404, detail="Fee structure not found.")
    assert_student_access(db, current_user, fs.student_id)

    # NEVER trust frontend success messages without cryptographic HMAC verification!
    if not verify_razorpay_payment_signature(
        payload.razorpay_order_id, payload.razorpay_payment_id, payload.razorpay_signature
    ):
        record_audit_log(
            db,
            action="finance.razorpay_signature_failed",
            entity_type="fee_structure",
            entity_id=str(fs.id),
            actor_user_id=current_user.id,
            actor_role=current_user.role.name,
            status="failure",
            details={"order_id": payload.razorpay_order_id},
            request=request,
        )
        db.commit()
        raise HTTPException(status_code=400, detail="Payment signature verification failed.")

    payment, receipt, deduplicated = _create_payment_and_receipt(
        db,
        fs=fs,
        amount=payload.amount,
        payment_date=date.today(),
        payment_mode="Razorpay",
        reference_number=payload.razorpay_payment_id,
        idempotency_key=f"rzp_{payload.razorpay_payment_id}",
        razorpay_order_id=payload.razorpay_order_id,
        razorpay_payment_id=payload.razorpay_payment_id,
        remarks="Verified online Razorpay fee payment",
        actor_user_id=current_user.id,
    )
    db.commit()
    return {
        "verified": True,
        "payment_id": payment.id,
        "receipt_id": receipt.id,
        "receipt_number": receipt.receipt_number,
        "idempotent_replay": deduplicated,
    }


@router.post("/razorpay/webhook")
async def razorpay_webhook(
    request: Request,
    x_razorpay_signature: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
):
    raw_body = await request.body()
    if not verify_razorpay_webhook_signature(raw_body, x_razorpay_signature or ""):
        raise HTTPException(status_code=400, detail="Invalid Razorpay webhook signature.")
    event = json.loads(raw_body.decode("utf-8"))
    if event.get("event") == "payment.captured":
        entity = event.get("payload", {}).get("payment", {}).get("entity", {})
        rzp_pid = entity.get("id")
        rzp_oid = entity.get("order_id")
        notes = entity.get("notes") or {}
        fs_id = notes.get("fee_structure_id")
        if rzp_pid and fs_id:
            fs = db.get(FeeStructure, int(fs_id))
            if fs:
                _create_payment_and_receipt(
                    db,
                    fs=fs,
                    amount=float(entity.get("amount", 0)) / 100.0,
                    payment_date=date.today(),
                    payment_mode="Razorpay",
                    reference_number=rzp_pid,
                    idempotency_key=f"rzp_{rzp_pid}",
                    razorpay_order_id=rzp_oid,
                    razorpay_payment_id=rzp_pid,
                    remarks="Webhook captured Razorpay payment",
                )
                db.commit()
    return {"status": "ok"}


@router.get("/receipts/{receipt_id}/pdf")
def download_receipt_pdf(
    receipt_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role.name == "teacher":
        raise HTTPException(status_code=403, detail="Teachers cannot access fee receipts.")
    receipt = db.get(Receipt, receipt_id)
    if not receipt:
        raise HTTPException(status_code=404, detail="Receipt not found.")
    student = assert_student_access(db, current_user, receipt.student_id)
    payment = db.get(Payment, receipt.payment_id)
    fs = db.get(FeeStructure, payment.fee_structure_id)
    fee_data = _serialize_fee(db, fs)
    inst = db.execute(select(InstituteSettings).limit(1)).scalar_one_or_none()
    sc = db.get(SchoolClass, student.class_id)

    pdf_bytes = generate_fee_receipt_pdf(
        institute={
            "institute_name": inst.institute_name if inst else "Taqwa Education Hub",
            "address": inst.address if inst else "Dost Apartment, Room 202, Tanwar Nagar, Near NCP Office, Mumbra, Maharashtra, India",
            "contact_phone": inst.contact_phone if inst else "9004698510",
        },
        receipt={"receipt_number": receipt.receipt_number},
        student={
            "full_name": student.full_name,
            "student_code": student.student_code,
            "class_name": sc.name if sc else "",
            "guardian_name": student.guardian_name,
        },
        payment={
            "amount": payment.amount,
            "payment_date": payment.payment_date,
            "payment_mode": payment.payment_mode,
            "reference_number": payment.reference_number,
        },
        fee_summary=fee_data,
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{receipt.receipt_number}.pdf"'},
    )


@router.get("/expenses")
def list_expenses(
    category: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("finance.view")),
):
    stmt = select(Expense).order_by(desc(Expense.expense_date))
    if category:
        stmt = stmt.where(Expense.category == category)
    rows = db.execute(stmt).scalars().all()
    return [
        {
            "id": e.id,
            "title": e.title,
            "category": e.category,
            "amount": e.amount,
            "expense_date": str(e.expense_date),
            "payment_mode": e.payment_mode,
            "vendor_name": e.vendor_name,
            "reference_number": e.reference_number,
            "notes": e.notes,
        }
        for e in rows
    ]


@router.post("/expenses", status_code=status.HTTP_201_CREATED)
def create_expense(
    payload: ExpenseCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("finance.manage")),
):
    exp = Expense(
        **payload.model_dump(),
        recorded_by_user_id=current_user.id,
    )
    db.add(exp)
    db.flush()
    record_audit_log(
        db,
        action="finance.expense_recorded",
        entity_type="expense",
        entity_id=str(exp.id),
        actor_user_id=current_user.id,
        actor_role=current_user.role.name,
        details={"title": exp.title, "category": exp.category, "amount": exp.amount},
        request=request,
    )
    db.commit()
    return {"id": exp.id, "message": "Expense recorded."}


@router.get("/reports/summary")
def get_financial_summary(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("finance.view")),
):
    fees = db.execute(select(FeeStructure)).scalars().all()
    payments = db.execute(select(Payment).where(Payment.status == "Completed")).scalars().all()
    expenses = db.execute(select(Expense)).scalars().all()

    total_expected = round(sum(f.net_payable for f in fees), 2)
    total_collected = round(sum(p.amount for p in payments), 2)
    total_pending = round(max(0.0, total_expected - total_collected), 2)
    total_expenses = round(sum(e.amount for e in expenses), 2)
    net_surplus = round(total_collected - total_expenses, 2)

    today = date.today()
    today_collection = round(sum(p.amount for p in payments if p.payment_date == today), 2)
    month_collection = round(
        sum(p.amount for p in payments if p.payment_date.year == today.year and p.payment_date.month == today.month),
        2,
    )

    monthly_map: Dict[str, Dict[str, float]] = defaultdict(lambda: {"collected": 0.0, "expenses": 0.0})
    for p in payments:
        key = p.payment_date.strftime("%Y-%m")
        monthly_map[key]["collected"] += p.amount
    for e in expenses:
        key = e.expense_date.strftime("%Y-%m")
        monthly_map[key]["expenses"] += e.amount

    monthly_trend = [
        {
            "month": k,
            "collected": round(v["collected"], 2),
            "expenses": round(v["expenses"], 2),
            "net": round(v["collected"] - v["expenses"], 2),
        }
        for k, v in sorted(monthly_map.items())
    ]

    expense_by_category: Dict[str, float] = defaultdict(float)
    for e in expenses:
        expense_by_category[e.category] += e.amount

    return {
        "razorpay_configured": is_razorpay_configured(),
        "total_expected": total_expected,
        "total_collected": total_collected,
        "total_pending": total_pending,
        "total_expenses": total_expenses,
        "net_surplus": net_surplus,
        "today_collection": today_collection,
        "current_month_collection": month_collection,
        "monthly_trend": monthly_trend,
        "expense_breakdown": [
            {"category": k, "amount": round(v, 2)} for k, v in expense_by_category.items()
        ],
    }
