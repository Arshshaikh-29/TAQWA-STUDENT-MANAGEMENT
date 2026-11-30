from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import Response
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.audit import record_audit_log
from app.core.config import get_settings
from app.core.database import get_db
from app.core.dependencies import (
    ADMIN_ROLES,
    ROLE_PARENT,
    ROLE_STUDENT,
    ROLE_TEACHER,
    assert_student_access,
    assert_teacher_scope,
    get_current_user,
    get_parent_linked_student_ids,
    get_student_for_user,
    get_teacher_assignments,
    get_teacher_for_user,
    require_roles,
)
from app.models.academics import Examination, ExaminationSubject, Mark
from app.models.attendance import Attendance
from app.models.auth import User
from app.models.engagement import StudentRemark, UploadedFile
from app.models.institute import AcademicYear, Batch, InstituteSettings, SchoolClass, Subject
from app.models.people import Student
from app.schemas.academics import (
    ExaminationCreate,
    MarkCorrectionRequest,
    MarksBulkEntryRequest,
)
from app.services.pdf_service import compute_grade, generate_report_card_pdf

router = APIRouter(prefix="/examinations", tags=["Examinations & Report Cards"])
settings = get_settings()


def _serialize_exam(db: Session, exam: Examination):
    sc = db.get(SchoolClass, exam.class_id)
    yr = db.get(AcademicYear, exam.academic_year_id)
    exam_subs = db.execute(
        select(ExaminationSubject).where(ExaminationSubject.examination_id == exam.id)
    ).scalars().all()
    subj_map = {s.id: s for s in db.execute(select(Subject)).scalars().all()}
    return {
        "id": exam.id,
        "name": exam.name,
        "category": exam.category,
        "class_id": exam.class_id,
        "class_name": sc.name if sc else "",
        "batch_id": exam.batch_id,
        "academic_year_id": exam.academic_year_id,
        "academic_year_name": yr.name if yr else "",
        "board_template": exam.board_template,
        "start_date": str(exam.start_date),
        "end_date": str(exam.end_date),
        "is_published": exam.is_published,
        "description": exam.description,
        "subjects": [
            {
                "examination_subject_id": es.id,
                "subject_id": es.subject_id,
                "subject_name": subj_map[es.subject_id].name if es.subject_id in subj_map else "",
                "max_marks": es.max_marks,
                "passing_marks": es.passing_marks,
                "exam_date": str(es.exam_date) if es.exam_date else None,
            }
            for es in exam_subs
        ],
    }


@router.get("")
def list_examinations(
    class_id: Optional[int] = None,
    category: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    stmt = select(Examination).order_by(desc(Examination.start_date))
    role = current_user.role.name

    if role == ROLE_TEACHER:
        t = get_teacher_for_user(db, current_user)
        cids = {a.class_id for a in get_teacher_assignments(db, t.id)}
        stmt = stmt.where(Examination.class_id.in_(cids)) if cids else stmt.where(Examination.id == -1)
    elif role == ROLE_STUDENT:
        st = get_student_for_user(db, current_user)
        stmt = stmt.where(Examination.class_id == st.class_id, Examination.is_published.is_(True))
    elif role == ROLE_PARENT:
        linked = get_parent_linked_student_ids(db, current_user)
        if not linked:
            return []
        sts = db.execute(select(Student).where(Student.id.in_(linked))).scalars().all()
        cids = {s.class_id for s in sts}
        stmt = stmt.where(Examination.class_id.in_(cids), Examination.is_published.is_(True))

    if class_id:
        stmt = stmt.where(Examination.class_id == class_id)
    if category:
        stmt = stmt.where(Examination.category == category)

    exams = db.execute(stmt).scalars().all()
    return [_serialize_exam(db, e) for e in exams]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_examination(
    payload: ExaminationCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ADMIN_ROLES, ROLE_TEACHER)),
):
    assert_teacher_scope(db, current_user, class_id=payload.class_id, batch_id=payload.batch_id)
    if payload.end_date < payload.start_date:
        raise HTTPException(status_code=400, detail="End date cannot precede start date.")

    exam = Examination(
        name=payload.name.strip(),
        category=payload.category,
        class_id=payload.class_id,
        batch_id=payload.batch_id,
        academic_year_id=payload.academic_year_id,
        board_template=payload.board_template,
        start_date=payload.start_date,
        end_date=payload.end_date,
        is_published=payload.is_published,
        description=payload.description,
    )
    db.add(exam)
    db.flush()

    for sub in payload.subjects:
        if sub.passing_marks > sub.max_marks:
            raise HTTPException(status_code=400, detail="Passing marks cannot exceed maximum marks.")
        assert_teacher_scope(db, current_user, class_id=payload.class_id, subject_id=sub.subject_id)
        db.add(
            ExaminationSubject(
                examination_id=exam.id,
                subject_id=sub.subject_id,
                max_marks=sub.max_marks,
                passing_marks=sub.passing_marks,
                exam_date=sub.exam_date,
            )
        )

    record_audit_log(
        db,
        action="exam.created",
        entity_type="examination",
        entity_id=str(exam.id),
        actor_user_id=current_user.id,
        actor_role=current_user.role.name,
        details={"name": exam.name, "category": exam.category, "class_id": exam.class_id},
        request=request,
    )
    db.commit()
    return _serialize_exam(db, exam)


@router.post("/marks")
def enter_marks_bulk(
    payload: MarksBulkEntryRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ADMIN_ROLES, ROLE_TEACHER)),
):
    exam_sub = db.get(ExaminationSubject, payload.examination_subject_id)
    if not exam_sub:
        raise HTTPException(status_code=404, detail="Examination subject not found.")
    exam = db.get(Examination, exam_sub.examination_id)
    if not exam:
        raise HTTPException(status_code=404, detail="Examination not found.")

    # Strict teacher scope: teacher can ONLY enter marks for assigned class & subject!
    assert_teacher_scope(
        db,
        current_user,
        class_id=exam.class_id,
        batch_id=exam.batch_id,
        subject_id=exam_sub.subject_id,
    )

    saved = 0
    for item in payload.entries:
        st = db.get(Student, item.student_id)
        if not st or st.class_id != exam.class_id:
            raise HTTPException(
                status_code=400,
                detail=f"Student {item.student_id} does not belong to exam class.",
            )
        if not item.is_absent:
            if item.marks_obtained is None:
                raise HTTPException(status_code=400, detail=f"Marks required for student {st.full_name}.")
            if item.marks_obtained > exam_sub.max_marks:
                raise HTTPException(
                    status_code=400,
                    detail=f"Marks ({item.marks_obtained}) exceed max marks ({exam_sub.max_marks}) for {st.full_name}.",
                )

        existing = db.execute(
            select(Mark).where(
                Mark.examination_subject_id == exam_sub.id,
                Mark.student_id == st.id,
            )
        ).scalar_one_or_none()
        if existing:
            existing.marks_obtained = None if item.is_absent else item.marks_obtained
            existing.is_absent = item.is_absent
            existing.remarks = item.remarks
            existing.entered_by_user_id = current_user.id
        else:
            db.add(
                Mark(
                    examination_id=exam.id,
                    examination_subject_id=exam_sub.id,
                    student_id=st.id,
                    marks_obtained=None if item.is_absent else item.marks_obtained,
                    is_absent=item.is_absent,
                    remarks=item.remarks,
                    entered_by_user_id=current_user.id,
                )
            )
        saved += 1

    record_audit_log(
        db,
        action="marks.entered",
        entity_type="examination_subject",
        entity_id=str(exam_sub.id),
        actor_user_id=current_user.id,
        actor_role=current_user.role.name,
        details={"examination_id": exam.id, "subject_id": exam_sub.subject_id, "count": saved},
        request=request,
    )
    db.commit()
    return {"message": f"Marks recorded for {saved} student(s).", "count": saved}


@router.patch("/marks/{mark_id}/correct")
def correct_mark(
    mark_id: int,
    payload: MarkCorrectionRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ADMIN_ROLES, ROLE_TEACHER)),
):
    mark = db.get(Mark, mark_id)
    if not mark:
        raise HTTPException(status_code=404, detail="Mark record not found.")
    exam_sub = db.get(ExaminationSubject, mark.examination_subject_id)
    exam = db.get(Examination, mark.examination_id)
    assert_teacher_scope(db, current_user, class_id=exam.class_id, subject_id=exam_sub.subject_id)

    if not payload.is_absent and payload.marks_obtained is not None and payload.marks_obtained > exam_sub.max_marks:
        raise HTTPException(status_code=400, detail="Marks exceed subject maximum.")

    old_val = mark.marks_obtained
    mark.marks_obtained = None if payload.is_absent else payload.marks_obtained
    mark.is_absent = payload.is_absent
    mark.remarks = payload.remarks
    mark.corrected_by_user_id = current_user.id
    mark.correction_reason = payload.correction_reason

    record_audit_log(
        db,
        action="marks.corrected",
        entity_type="mark",
        entity_id=str(mark.id),
        actor_user_id=current_user.id,
        actor_role=current_user.role.name,
        details={
            "student_id": mark.student_id,
            "old_marks": old_val,
            "new_marks": mark.marks_obtained,
            "reason": payload.correction_reason,
        },
        request=request,
    )
    db.commit()
    return {"message": "Marks corrected and audited.", "id": mark.id, "marks_obtained": mark.marks_obtained}


def _compute_exam_rankings(db: Session, exam: Examination):
    exam_subs = db.execute(
        select(ExaminationSubject).where(ExaminationSubject.examination_id == exam.id)
    ).scalars().all()
    subj_map = {s.id: s for s in db.execute(select(Subject)).scalars().all()}
    students_stmt = select(Student).where(Student.class_id == exam.class_id, Student.is_active.is_(True))
    if exam.batch_id:
        students_stmt = students_stmt.where(Student.batch_id == exam.batch_id)
    students = db.execute(students_stmt).scalars().all()

    marks = db.execute(select(Mark).where(Mark.examination_id == exam.id)).scalars().all()
    marks_lookup: Dict[tuple[int, int], Mark] = {
        (m.student_id, m.examination_subject_id): m for m in marks
    }

    subject_scores: Dict[int, List[tuple[Student, float]]] = defaultdict(list)
    leaderboard = []

    for st in students:
        total_obt = 0.0
        total_max = 0.0
        has_any_mark = False
        passed_all = True
        per_subject = []
        for es in exam_subs:
            m = marks_lookup.get((st.id, es.id))
            if m:
                has_any_mark = True
            obt = 0.0 if (not m or m.is_absent or m.marks_obtained is None) else m.marks_obtained
            pct = round((obt / es.max_marks) * 100.0, 2) if es.max_marks else 0.0
            passed = (not m.is_absent and obt >= es.passing_marks) if m else False
            if not passed:
                passed_all = False
            if m and not m.is_absent and m.marks_obtained is not None:
                subject_scores[es.subject_id].append((st, m.marks_obtained))
            total_obt += obt
            total_max += es.max_marks
            per_subject.append(
                {
                    "mark_id": m.id if m else None,
                    "examination_subject_id": es.id,
                    "subject_id": es.subject_id,
                    "subject_name": subj_map[es.subject_id].name if es.subject_id in subj_map else "",
                    "max_marks": es.max_marks,
                    "passing_marks": es.passing_marks,
                    "marks_obtained": obt if (m and not m.is_absent) else 0.0,
                    "is_absent": m.is_absent if m else True,
                    "percentage": pct,
                    "grade": compute_grade(pct, exam.board_template),
                    "status": "PASS" if passed else "FAIL",
                    "correction_reason": m.correction_reason if m else None,
                }
            )
        if not has_any_mark:
            continue
        overall_pct = round((total_obt / total_max) * 100.0, 2) if total_max else 0.0
        leaderboard.append(
            {
                "student_id": st.id,
                "student_code": st.student_code,
                "student_name": st.full_name,
                "total_obtained": round(total_obt, 2),
                "total_max": round(total_max, 2),
                "percentage": overall_pct,
                "grade": compute_grade(overall_pct, exam.board_template),
                "result_status": "PASS" if passed_all else "NEEDS IMPROVEMENT",
                "subjects": per_subject,
            }
        )

    leaderboard.sort(key=lambda x: x["percentage"], reverse=True)
    for idx, row in enumerate(leaderboard, start=1):
        row["rank"] = idx

    subject_analytics = []
    for es in exam_subs:
        scores = subject_scores.get(es.subject_id, [])
        avg = round(sum(v for _, v in scores) / len(scores), 2) if scores else 0.0
        avg_pct = round((avg / es.max_marks) * 100.0, 2) if es.max_marks else 0.0
        topper = max(scores, key=lambda x: x[1]) if scores else None
        subject_analytics.append(
            {
                "subject_id": es.subject_id,
                "subject_name": subj_map[es.subject_id].name if es.subject_id in subj_map else "",
                "max_marks": es.max_marks,
                "average_marks": avg,
                "average_percentage": avg_pct,
                "topper_name": topper[0].full_name if topper else None,
                "topper_marks": topper[1] if topper else None,
                "is_weak_subject": avg_pct < 60.0 and len(scores) > 0,
            }
        )

    return leaderboard, subject_analytics


@router.get("/{exam_id}/performance")
def get_exam_performance(
    exam_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ADMIN_ROLES, ROLE_TEACHER)),
):
    exam = db.get(Examination, exam_id)
    if not exam:
        raise HTTPException(status_code=404, detail="Examination not found.")
    assert_teacher_scope(db, current_user, class_id=exam.class_id, batch_id=exam.batch_id)

    leaderboard, subject_analytics = _compute_exam_rankings(db, exam)
    class_avg = (
        round(sum(r["percentage"] for r in leaderboard) / len(leaderboard), 2)
        if leaderboard
        else 0.0
    )
    return {
        "exam": _serialize_exam(db, exam),
        "class_average_percentage": class_avg,
        "students_evaluated": len(leaderboard),
        "subject_analytics": subject_analytics,
        "weak_subjects": [s["subject_name"] for s in subject_analytics if s["is_weak_subject"]],
        "rankings": leaderboard,
    }


@router.get("/student/{student_id}/results")
def get_student_exam_results(
    student_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    student = assert_student_access(db, current_user, student_id)
    exams = db.execute(
        select(Examination)
        .where(Examination.class_id == student.class_id, Examination.is_published.is_(True))
        .order_by(Examination.start_date.asc())
    ).scalars().all()

    results = []
    for exam in exams:
        leaderboard, _ = _compute_exam_rankings(db, exam)
        entry = next((r for r in leaderboard if r["student_id"] == student.id), None)
        if entry:
            results.append(
                {
                    "exam_id": exam.id,
                    "exam_name": exam.name,
                    "category": exam.category,
                    "board_template": exam.board_template,
                    "start_date": str(exam.start_date),
                    "rank": entry["rank"],
                    "class_strength": len(leaderboard),
                    "total_obtained": entry["total_obtained"],
                    "total_max": entry["total_max"],
                    "percentage": entry["percentage"],
                    "grade": entry["grade"],
                    "result_status": entry["result_status"],
                    "subjects": entry["subjects"],
                }
            )
    return {"student_id": student.id, "student_name": student.full_name, "results": results}


@router.get("/{exam_id}/report-card/{student_id}/pdf")
def download_report_card_pdf(
    exam_id: int,
    student_id: int,
    board_template: Optional[str] = None,
    principal_remarks: Optional[str] = None,
    request: Request = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    student = assert_student_access(db, current_user, student_id)
    exam = db.get(Examination, exam_id)
    if not exam or exam.class_id != student.class_id:
        raise HTTPException(status_code=404, detail="Examination not found for student.")

    leaderboard, _ = _compute_exam_rankings(db, exam)
    entry = next((r for r in leaderboard if r["student_id"] == student.id), None)
    if not entry:
        raise HTTPException(status_code=404, detail="No marks entered yet for this student in this exam.")

    inst = db.execute(select(InstituteSettings).limit(1)).scalar_one_or_none()
    inst_dict = {
        "institute_name": inst.institute_name if inst else "Taqwa Education Hub",
        "address": inst.address if inst else "Dost Apartment, Room 202, Tanwar Nagar, Near NCP Office, Mumbra, Maharashtra, India",
        "contact_phone": inst.contact_phone if inst else "9004698510",
        "principal_name": inst.principal_name if inst else "Principal, Taqwa Education Hub",
        "report_card_templates": inst.report_card_templates if inst else {},
    }

    att_rows = db.execute(select(Attendance).where(Attendance.student_id == student.id)).scalars().all()
    att_pct = (
        round((sum(1 for a in att_rows if a.status in ("Present", "Late")) / len(att_rows)) * 100.0, 1)
        if att_rows
        else 100.0
    )

    latest_remark = db.execute(
        select(StudentRemark)
        .where(StudentRemark.student_id == student.id)
        .order_by(desc(StudentRemark.created_at))
        .limit(1)
    ).scalar_one_or_none()

    sc = db.get(SchoolClass, student.class_id)
    bt = db.get(Batch, student.batch_id) if student.batch_id else None
    yr = db.get(AcademicYear, exam.academic_year_id)

    tpl = (board_template or exam.board_template or "SSC").upper()
    tpl_cfg = (inst_dict["report_card_templates"] or {}).get(tpl, {})
    show_rank = tpl_cfg.get("show_rank", True)

    photo_path: Optional[Path] = None
    if student.photo_file_id:
        uf = db.execute(
            select(UploadedFile).where(UploadedFile.file_uuid == student.photo_file_id)
        ).scalar_one_or_none()
        if uf:
            cand = (settings.upload_path / uf.stored_path).resolve()
            if cand.exists() and settings.upload_path in cand.parents:
                photo_path = cand

    pdf_bytes = generate_report_card_pdf(
        institute=inst_dict,
        student={
            "full_name": student.full_name,
            "student_code": student.student_code,
            "class_name": sc.name if sc else "",
            "batch_name": bt.name if bt else "",
            "board": student.board,
            "guardian_name": student.guardian_name,
        },
        exam={
            "name": exam.name,
            "category": exam.category,
            "board_template": tpl,
            "academic_year": yr.name if yr else "",
        },
        subject_rows=entry["subjects"],
        summary={
            "total_obtained": entry["total_obtained"],
            "total_max": entry["total_max"],
            "percentage": entry["percentage"],
            "grade": compute_grade(entry["percentage"], tpl),
            "result_status": entry["result_status"],
            "rank": entry["rank"],
            "class_strength": len(leaderboard),
            "show_rank": show_rank,
        },
        attendance_percent=att_pct,
        teacher_remarks=latest_remark.remark if latest_remark else "Good academic effort and steady progress.",
        principal_remarks=principal_remarks or "Keep maintaining consistent focus and practice.",
        student_photo_path=photo_path,
    )

    record_audit_log(
        db,
        action="report_card.downloaded",
        entity_type="student",
        entity_id=str(student.id),
        actor_user_id=current_user.id,
        actor_role=current_user.role.name,
        details={"exam_id": exam.id, "template": tpl},
        request=request,
    )
    db.commit()

    filename = f"ReportCard_{student.student_code}_{tpl}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
