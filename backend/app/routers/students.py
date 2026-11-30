import csv
import io
from datetime import date, datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile, status
from fastapi.responses import StreamingResponse
from openpyxl import Workbook
from sqlalchemy import asc, desc, func, or_, select
from sqlalchemy.orm import Session

from app.core.audit import record_audit_log
from app.core.database import get_db
from app.core.dependencies import (
    ADMIN_ROLES,
    ROLE_PARENT,
    ROLE_STUDENT,
    ROLE_TEACHER,
    assert_student_access,
    get_current_user,
    get_parent_linked_student_ids,
    get_student_for_user,
    get_teacher_assignments,
    get_teacher_for_user,
    require_roles,
)
from app.core.security import hash_password, validate_password_strength
from app.models.auth import Role, User
from app.models.institute import AcademicYear, Batch, SchoolClass
from app.models.people import Enrollment, Student
from app.schemas.people import (
    StudentCreate,
    StudentPromoteRequest,
    StudentResponse,
    StudentUpdate,
)

router = APIRouter(prefix="/students", tags=["Students"])


def generate_student_code(db: Session, year: int) -> str:
    prefix = f"TEH-{year}-"
    count = db.execute(
        select(func.count(Student.id)).where(Student.student_code.like(f"{prefix}%"))
    ).scalar_one()
    seq = count + 1
    while True:
        candidate = f"{prefix}{seq:04d}"
        exists = db.execute(
            select(Student.id).where(Student.student_code == candidate)
        ).scalar_one_or_none()
        if not exists:
            return candidate
        seq += 1


def _serialize_student(db: Session, s: Student) -> StudentResponse:
    sc = db.get(SchoolClass, s.class_id)
    bt = db.get(Batch, s.batch_id) if s.batch_id else None
    return StudentResponse(
        id=s.id,
        user_id=s.user_id,
        student_code=s.student_code,
        full_name=s.full_name,
        date_of_birth=s.date_of_birth,
        gender=s.gender,
        class_id=s.class_id,
        class_name=sc.name if sc else None,
        batch_id=s.batch_id,
        batch_name=bt.name if bt else None,
        academic_year_id=s.academic_year_id,
        board=s.board,
        phone=s.phone,
        email=s.email,
        guardian_name=s.guardian_name,
        guardian_phone=s.guardian_phone,
        guardian_relation=s.guardian_relation,
        address=s.address,
        admission_date=s.admission_date,
        previous_school=s.previous_school,
        previous_percentage=s.previous_percentage,
        previous_academic_records=s.previous_academic_records,
        photo_file_id=s.photo_file_id,
        document_file_ids=s.document_file_ids or [],
        is_active=s.is_active,
    )


@router.get("")
def list_students(
    search: Optional[str] = None,
    class_id: Optional[int] = None,
    batch_id: Optional[int] = None,
    board: Optional[str] = None,
    is_active: Optional[bool] = None,
    sort_by: str = Query(default="created_at", pattern="^(full_name|student_code|admission_date|created_at)$"),
    sort_dir: str = Query(default="desc", pattern="^(asc|desc)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    stmt = select(Student)
    role = current_user.role.name

    # Strict role-scoped visibility
    if role == ROLE_STUDENT:
        me = get_student_for_user(db, current_user)
        stmt = stmt.where(Student.id == me.id)
    elif role == ROLE_PARENT:
        linked = get_parent_linked_student_ids(db, current_user)
        stmt = stmt.where(Student.id.in_(linked)) if linked else stmt.where(Student.id == -1)
    elif role == ROLE_TEACHER:
        teacher = get_teacher_for_user(db, current_user)
        asgns = get_teacher_assignments(db, teacher.id)
        if not asgns:
            return {"items": [], "total": 0, "page": page, "page_size": page_size}
        scope_filters = []
        for a in asgns:
            if a.batch_id is not None:
                scope_filters.append((Student.class_id == a.class_id) & (Student.batch_id == a.batch_id))
            else:
                scope_filters.append(Student.class_id == a.class_id)
        stmt = stmt.where(or_(*scope_filters))

    if class_id is not None:
        stmt = stmt.where(Student.class_id == class_id)
    if batch_id is not None:
        stmt = stmt.where(Student.batch_id == batch_id)
    if board:
        stmt = stmt.where(Student.board == board)
    if is_active is not None:
        stmt = stmt.where(Student.is_active == is_active)
    if search:
        q = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                Student.full_name.ilike(q),
                Student.student_code.ilike(q),
                Student.guardian_name.ilike(q),
                Student.guardian_phone.ilike(q),
            )
        )

    total = db.execute(select(func.count()).select_from(stmt.subquery())).scalar_one()
    sort_col = getattr(Student, sort_by)
    stmt = stmt.order_by(asc(sort_col) if sort_dir == "asc" else desc(sort_col))
    rows = db.execute(stmt.offset((page - 1) * page_size).limit(page_size)).scalars().all()

    return {
        "items": [_serialize_student(db, s) for s in rows],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.post("", response_model=StudentResponse, status_code=status.HTTP_201_CREATED)
def create_student(
    payload: StudentCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
):
    if not db.get(SchoolClass, payload.class_id):
        raise HTTPException(status_code=404, detail="Class not found.")
    if not db.get(AcademicYear, payload.academic_year_id):
        raise HTTPException(status_code=404, detail="Academic year not found.")

    # Duplicate student prevention
    dup = db.execute(
        select(Student).where(
            func.lower(Student.full_name) == payload.full_name.strip().lower(),
            Student.date_of_birth == payload.date_of_birth,
            Student.guardian_phone == payload.guardian_phone.strip(),
        )
    ).scalar_one_or_none()
    if dup:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Duplicate registration blocked: Student already exists with ID {dup.student_code}.",
        )

    user_id = None
    if payload.create_portal_account:
        if not payload.email or not payload.portal_password:
            raise HTTPException(
                status_code=400,
                detail="Email and portal_password are required to create a student portal account.",
            )
        try:
            validate_password_strength(payload.portal_password)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        email_clean = payload.email.strip().lower()
        if db.execute(select(User).where(User.email == email_clean)).scalar_one_or_none():
            raise HTTPException(status_code=400, detail="Email is already registered to another user.")
        student_role = db.execute(select(Role).where(Role.name == ROLE_STUDENT)).scalar_one()
        u = User(
            email=email_clean,
            full_name=payload.full_name.strip(),
            phone=payload.phone or payload.guardian_phone,
            role_id=student_role.id,
            password_hash=hash_password(payload.portal_password),
            is_active=True,
        )
        db.add(u)
        db.flush()
        user_id = u.id

    code = generate_student_code(db, payload.admission_date.year)
    student = Student(
        user_id=user_id,
        student_code=code,
        full_name=payload.full_name.strip(),
        date_of_birth=payload.date_of_birth,
        gender=payload.gender,
        class_id=payload.class_id,
        batch_id=payload.batch_id,
        academic_year_id=payload.academic_year_id,
        board=payload.board,
        phone=payload.phone,
        email=payload.email.strip().lower() if payload.email else None,
        guardian_name=payload.guardian_name.strip(),
        guardian_phone=payload.guardian_phone.strip(),
        guardian_relation=payload.guardian_relation,
        address=payload.address.strip(),
        admission_date=payload.admission_date,
        previous_school=payload.previous_school,
        previous_percentage=payload.previous_percentage,
        previous_academic_records=payload.previous_academic_records,
        is_active=True,
    )
    db.add(student)
    db.flush()

    db.add(
        Enrollment(
            student_id=student.id,
            academic_year_id=student.academic_year_id,
            class_id=student.class_id,
            batch_id=student.batch_id,
            status="Active",
        )
    )
    record_audit_log(
        db,
        action="student.created",
        entity_type="student",
        entity_id=str(student.id),
        actor_user_id=current_user.id,
        actor_role=current_user.role.name,
        details={"student_code": student.student_code, "full_name": student.full_name},
        request=request,
    )
    db.commit()
    db.refresh(student)
    return _serialize_student(db, student)


@router.get("/export")
def export_students(
    format: str = Query(default="csv", pattern="^(csv|xlsx)$"),
    class_id: Optional[int] = None,
    request: Request = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
):
    stmt = select(Student).order_by(Student.student_code)
    if class_id:
        stmt = stmt.where(Student.class_id == class_id)
    students = db.execute(stmt).scalars().all()
    classes_map = {c.id: c.name for c in db.execute(select(SchoolClass)).scalars().all()}
    batches_map = {b.id: b.name for b in db.execute(select(Batch)).scalars().all()}

    headers = [
        "Student ID", "Full Name", "DOB", "Gender", "Class", "Batch", "Board",
        "Guardian Name", "Guardian Phone", "Student Phone", "Email", "Address", "Admission Date", "Status",
    ]

    record_audit_log(
        db,
        action="student.exported",
        entity_type="student",
        actor_user_id=current_user.id,
        actor_role=current_user.role.name,
        details={"format": format, "count": len(students)},
        request=request,
    )
    db.commit()

    if format == "xlsx":
        wb = Workbook()
        ws = wb.active
        ws.title = "Students"
        ws.append(headers)
        for s in students:
            ws.append([
                s.student_code, s.full_name, str(s.date_of_birth), s.gender,
                classes_map.get(s.class_id, ""), batches_map.get(s.batch_id, "") if s.batch_id else "",
                s.board, s.guardian_name, s.guardian_phone, s.phone or "", s.email or "",
                s.address, str(s.admission_date), "Active" if s.is_active else "Inactive",
            ])
        out = io.BytesIO()
        wb.save(out)
        out.seek(0)
        return StreamingResponse(
            out,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": "attachment; filename=taqwa_students.xlsx"},
        )

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(headers)
    for s in students:
        writer.writerow([
            s.student_code, s.full_name, str(s.date_of_birth), s.gender,
            classes_map.get(s.class_id, ""), batches_map.get(s.batch_id, "") if s.batch_id else "",
            s.board, s.guardian_name, s.guardian_phone, s.phone or "", s.email or "",
            s.address, str(s.admission_date), "Active" if s.is_active else "Inactive",
        ])
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=taqwa_students.csv"},
    )


@router.post("/import-csv")
async def import_students_csv(
    class_id: int,
    academic_year_id: int,
    batch_id: Optional[int] = None,
    file: UploadFile = File(...),
    request: Request = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
):
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only .csv files are supported for bulk import.")
    raw = await file.read(5 * 1024 * 1024)
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise HTTPException(status_code=400, detail="CSV file must be UTF-8 encoded.")

    reader = csv.DictReader(io.StringIO(text))
    created = 0
    skipped = []
    sc = db.get(SchoolClass, class_id)
    if not sc:
        raise HTTPException(status_code=404, detail="Target class not found.")

    for idx, row in enumerate(reader, start=2):
        full_name = (row.get("full_name") or "").strip()
        guardian_name = (row.get("guardian_name") or "").strip()
        guardian_phone = (row.get("guardian_phone") or "").strip()
        dob_str = (row.get("date_of_birth") or "").strip()
        if not (full_name and guardian_name and guardian_phone and dob_str):
            skipped.append({"row": idx, "reason": "Missing required fields"})
            continue
        try:
            dob = date.fromisoformat(dob_str)
            adm_date = date.fromisoformat((row.get("admission_date") or str(date.today())).strip())
        except ValueError:
            skipped.append({"row": idx, "reason": "Invalid ISO date (expected YYYY-MM-DD)"})
            continue

        dup = db.execute(
            select(Student).where(
                func.lower(Student.full_name) == full_name.lower(),
                Student.date_of_birth == dob,
                Student.guardian_phone == guardian_phone,
            )
        ).scalar_one_or_none()
        if dup:
            skipped.append({"row": idx, "reason": f"Duplicate ({dup.student_code})"})
            continue

        code = generate_student_code(db, adm_date.year)
        st = Student(
            student_code=code,
            full_name=full_name,
            date_of_birth=dob,
            gender=(row.get("gender") or "Male").strip(),
            class_id=class_id,
            batch_id=batch_id,
            academic_year_id=academic_year_id,
            board=(row.get("board") or sc.board).strip(),
            phone=(row.get("phone") or "").strip() or None,
            email=(row.get("email") or "").strip().lower() or None,
            guardian_name=guardian_name,
            guardian_phone=guardian_phone,
            guardian_relation=(row.get("guardian_relation") or "Father").strip(),
            address=(row.get("address") or "Mumbra, Maharashtra").strip(),
            admission_date=adm_date,
            previous_school=(row.get("previous_school") or "").strip() or None,
            is_active=True,
        )
        db.add(st)
        db.flush()
        db.add(
            Enrollment(
                student_id=st.id,
                academic_year_id=academic_year_id,
                class_id=class_id,
                batch_id=batch_id,
                status="Active",
            )
        )
        created += 1

    record_audit_log(
        db,
        action="student.bulk_imported",
        entity_type="student",
        actor_user_id=current_user.id,
        actor_role=current_user.role.name,
        details={"created": created, "skipped": len(skipped)},
        request=request,
    )
    db.commit()
    return {"created": created, "skipped": skipped}


@router.post("/promote")
def promote_students(
    payload: StudentPromoteRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
):
    target_class = db.get(SchoolClass, payload.target_class_id)
    target_year = db.get(AcademicYear, payload.target_academic_year_id)
    if not target_class or not target_year:
        raise HTTPException(status_code=404, detail="Target class or academic year not found.")

    promoted_count = 0
    for sid in payload.student_ids:
        st = db.get(Student, sid)
        if not st:
            continue
        prev_class_id = st.class_id
        # Mark prior enrollments completed/promoted
        old_enrolls = db.execute(
            select(Enrollment).where(Enrollment.student_id == st.id, Enrollment.status == "Active")
        ).scalars().all()
        for oe in old_enrolls:
            oe.status = "Promoted"

        st.class_id = payload.target_class_id
        st.batch_id = payload.target_batch_id
        st.academic_year_id = payload.target_academic_year_id
        st.board = target_class.board

        existing_new = db.execute(
            select(Enrollment).where(
                Enrollment.student_id == st.id,
                Enrollment.academic_year_id == payload.target_academic_year_id,
            )
        ).scalar_one_or_none()
        if existing_new:
            existing_new.class_id = payload.target_class_id
            existing_new.batch_id = payload.target_batch_id
            existing_new.status = "Active"
        else:
            db.add(
                Enrollment(
                    student_id=st.id,
                    academic_year_id=payload.target_academic_year_id,
                    class_id=payload.target_class_id,
                    batch_id=payload.target_batch_id,
                    status="Active",
                    promoted_from_class_id=prev_class_id,
                )
            )
        promoted_count += 1

    record_audit_log(
        db,
        action="student.promoted",
        entity_type="student",
        actor_user_id=current_user.id,
        actor_role=current_user.role.name,
        details={
            "count": promoted_count,
            "target_class_id": payload.target_class_id,
            "target_academic_year_id": payload.target_academic_year_id,
        },
        request=request,
    )
    db.commit()
    return {"message": f"Promoted {promoted_count} student(s) successfully.", "promoted_count": promoted_count}


@router.get("/{student_id}", response_model=StudentResponse)
def get_student(
    student_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    student = assert_student_access(db, current_user, student_id)
    return _serialize_student(db, student)


@router.patch("/{student_id}", response_model=StudentResponse)
def update_student(
    student_id: int,
    payload: StudentUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
):
    student = db.get(Student, student_id)
    if not student:
        raise HTTPException(status_code=404, detail="Student not found.")

    updates = payload.model_dump(exclude_unset=True)
    for k, v in updates.items():
        setattr(student, k, v)

    record_audit_log(
        db,
        action="student.updated",
        entity_type="student",
        entity_id=str(student.id),
        actor_user_id=current_user.id,
        actor_role=current_user.role.name,
        details={"updated_fields": list(updates.keys())},
        request=request,
    )
    db.commit()
    db.refresh(student)
    return _serialize_student(db, student)


@router.delete("/{student_id}")
def deactivate_student(
    student_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
):
    student = db.get(Student, student_id)
    if not student:
        raise HTTPException(status_code=404, detail="Student not found.")
    student.is_active = False
    if student.user_id:
        u = db.get(User, student.user_id)
        if u:
            u.is_active = False
    record_audit_log(
        db,
        action="student.deactivated",
        entity_type="student",
        entity_id=str(student.id),
        actor_user_id=current_user.id,
        actor_role=current_user.role.name,
        request=request,
    )
    db.commit()
    return {"message": "Student deactivated."}
