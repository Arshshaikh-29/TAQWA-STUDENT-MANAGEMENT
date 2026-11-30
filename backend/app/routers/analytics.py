from collections import defaultdict
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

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
from app.models.academics import (
    Examination,
    ExaminationSubject,
    Homework,
    HomeworkSubmission,
    Mark,
    TeacherLeave,
    Timetable,
)
from app.models.attendance import Attendance, TeacherAttendance
from app.models.auth import User
from app.models.engagement import AdmissionEnquiry, Notification, ParentMeeting
from app.models.finance import Expense, FeeStructure, Payment
from app.models.institute import SchoolClass, Subject
from app.models.people import Student, Teacher
from app.services.rca_service import analyze_student_rca

router = APIRouter(prefix="/analytics", tags=["Analytics & Dashboards"])


@router.get("/admin/dashboard")
def admin_dashboard(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
):
    total_students = db.execute(select(func.count(Student.id)).where(Student.is_active.is_(True))).scalar_one()
    total_teachers = db.execute(select(func.count(Teacher.id)).where(Teacher.is_active.is_(True))).scalar_one()
    total_classes = db.execute(select(func.count(SchoolClass.id)).where(SchoolClass.is_active.is_(True))).scalar_one()
    pending_leaves = db.execute(
        select(func.count(TeacherLeave.id)).where(TeacherLeave.status == "Pending")
    ).scalar_one()
    open_enquiries = db.execute(
        select(func.count(AdmissionEnquiry.id)).where(
            AdmissionEnquiry.status.in_(["New", "Contacted", "Interested", "Follow-up"])
        )
    ).scalar_one()

    # Fee totals
    fees = db.execute(select(FeeStructure)).scalars().all()
    payments = db.execute(select(Payment).where(Payment.status == "Completed")).scalars().all()
    expenses = db.execute(select(Expense)).scalars().all()
    total_expected = round(sum(f.net_payable for f in fees), 2)
    total_collected = round(sum(p.amount for p in payments), 2)
    total_pending_fees = round(max(0.0, total_expected - total_collected), 2)
    total_expenses = round(sum(e.amount for e in expenses), 2)

    # Attendance trend (last 14 dates recorded)
    att_rows = db.execute(select(Attendance)).scalars().all()
    att_by_date = defaultdict(lambda: {"present": 0, "absent": 0, "total": 0})
    for a in att_rows:
        key = str(a.attendance_date)
        att_by_date[key]["total"] += 1
        if a.status in ("Present", "Late"):
            att_by_date[key]["present"] += 1
        elif a.status == "Absent":
            att_by_date[key]["absent"] += 1

    attendance_trend = [
        {
            "date": d,
            "present": v["present"],
            "absent": v["absent"],
            "percentage": round((v["present"] / v["total"]) * 100.0, 1) if v["total"] else 0.0,
        }
        for d, v in sorted(att_by_date.items())[-14:]
    ]

    overall_att_pct = (
        round(
            (sum(1 for a in att_rows if a.status in ("Present", "Late")) / len(att_rows)) * 100.0,
            1,
        )
        if att_rows
        else 100.0
    )

    # Class-wise student distribution & average exam score
    classes = db.execute(select(SchoolClass).where(SchoolClass.is_active.is_(True))).scalars().all()
    class_perf = []
    for c in classes:
        st_ids = list(db.execute(select(Student.id).where(Student.class_id == c.id, Student.is_active.is_(True))).scalars().all())
        avg_pct = 0.0
        if st_ids:
            m_rows = db.execute(
                select(Mark, ExaminationSubject)
                .join(ExaminationSubject, Mark.examination_subject_id == ExaminationSubject.id)
                .where(Mark.student_id.in_(st_ids), Mark.is_absent.is_(False))
            ).all()
            if m_rows:
                pcts = [(m.marks_obtained / es.max_marks) * 100.0 for m, es in m_rows if m.marks_obtained is not None and es.max_marks > 0]
                avg_pct = round(sum(pcts) / len(pcts), 1) if pcts else 0.0
        class_perf.append(
            {
                "class_id": c.id,
                "class_name": c.name,
                "board": c.board,
                "students": len(st_ids),
                "average_score": avg_pct,
            }
        )

    # Monthly fee collection chart
    monthly_fin = defaultdict(lambda: {"collected": 0.0, "expenses": 0.0})
    for p in payments:
        monthly_fin[p.payment_date.strftime("%Y-%m")]["collected"] += p.amount
    for e in expenses:
        monthly_fin[e.expense_date.strftime("%Y-%m")]["expenses"] += e.amount
    finance_trend = [
        {"month": m, "collected": round(v["collected"], 2), "expenses": round(v["expenses"], 2)}
        for m, v in sorted(monthly_fin.items())
    ]

    # Top performers & students needing support
    students = db.execute(select(Student).where(Student.is_active.is_(True))).scalars().all()
    support_list = []
    performers = []
    for st in students[:60]:
        rca = analyze_student_rca(db, st)
        md = rca["measured_data"]
        if rca["support_priority"] != "On Track":
            support_list.append(
                {
                    "student_id": st.id,
                    "student_code": st.student_code,
                    "student_name": st.full_name,
                    "support_priority": rca["support_priority"],
                    "attendance_percent": md["attendance_percent"],
                    "overall_exam_percent": md["overall_exam_percent"],
                }
            )
        if md["overall_exam_percent"] is not None:
            performers.append(
                {
                    "student_id": st.id,
                    "student_code": st.student_code,
                    "student_name": st.full_name,
                    "overall_exam_percent": md["overall_exam_percent"],
                    "attendance_percent": md["attendance_percent"],
                }
            )

    performers.sort(key=lambda x: x["overall_exam_percent"], reverse=True)

    # Syllabus completion
    subjects = db.execute(select(Subject).where(Subject.is_active.is_(True))).scalars().all()
    avg_chapter_completion = (
        round(
            sum(min(100.0, (s.completed_chapters / s.total_chapters) * 100.0) for s in subjects if s.total_chapters > 0)
            / len([s for s in subjects if s.total_chapters > 0]),
            1,
        )
        if subjects
        else 0.0
    )

    return {
        "kpis": {
            "total_students": total_students,
            "total_teachers": total_teachers,
            "total_classes": total_classes,
            "overall_attendance_percent": overall_att_pct,
            "total_fees_collected": total_collected,
            "total_fees_pending": total_pending_fees,
            "total_expenses": total_expenses,
            "open_enquiries": open_enquiries,
            "pending_leaves": pending_leaves,
            "avg_chapter_completion_percent": avg_chapter_completion,
        },
        "attendance_trend": attendance_trend,
        "finance_trend": finance_trend,
        "class_performance": class_perf,
        "top_performers": performers[:5],
        "students_needing_support": support_list[:8],
    }


@router.get("/teacher/dashboard")
def teacher_dashboard(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_TEACHER)),
):
    teacher = get_teacher_for_user(db, current_user)
    asgns = get_teacher_assignments(db, teacher.id)
    class_ids = list({a.class_id for a in asgns})
    subject_ids = list({a.subject_id for a in asgns})

    student_count = (
        db.execute(
            select(func.count(Student.id)).where(Student.class_id.in_(class_ids), Student.is_active.is_(True))
        ).scalar_one()
        if class_ids
        else 0
    )
    today_dow = date.today().weekday()
    today_lectures = db.execute(
        select(Timetable)
        .where(
            (Timetable.teacher_id == teacher.id) | (Timetable.substitute_teacher_id == teacher.id),
            Timetable.day_of_week == today_dow,
            Timetable.is_cancelled.is_(False),
        )
        .order_by(Timetable.start_time)
    ).scalars().all()

    today_checkin = db.execute(
        select(TeacherAttendance).where(
            TeacherAttendance.teacher_id == teacher.id,
            TeacherAttendance.attendance_date == date.today(),
        )
    ).scalar_one_or_none()

    hw_count = db.execute(select(func.count(Homework.id)).where(Homework.teacher_id == teacher.id)).scalar_one()
    subjects = db.execute(select(Subject).where(Subject.id.in_(subject_ids))).scalars().all() if subject_ids else []
    classes = {c.id: c.name for c in db.execute(select(SchoolClass)).scalars().all()}
    subj_map = {s.id: s.name for s in subjects}

    return {
        "teacher": {
            "id": teacher.id,
            "full_name": teacher.full_name,
            "employee_code": teacher.employee_code,
            "specialization": teacher.specialization,
        },
        "kpis": {
            "assigned_classes": len(class_ids),
            "assigned_subjects": len(subject_ids),
            "total_students": student_count,
            "today_lectures": len(today_lectures),
            "homework_posted": hw_count,
            "checked_in_today": bool(today_checkin),
            "geofence_verified_today": bool(today_checkin and today_checkin.geofence_verified),
        },
        "today_schedule": [
            {
                "id": l.id,
                "class_name": classes.get(l.class_id, ""),
                "subject_name": subj_map.get(l.subject_id, ""),
                "start_time": l.start_time.strftime("%H:%M"),
                "end_time": l.end_time.strftime("%H:%M"),
                "room": l.room,
            }
            for l in today_lectures
        ],
        "syllabus_progress": [
            {
                "subject_id": s.id,
                "subject_name": s.name,
                "class_name": classes.get(s.class_id, ""),
                "completed_chapters": s.completed_chapters,
                "total_chapters": s.total_chapters,
                "percent": round((s.completed_chapters / s.total_chapters) * 100.0, 1) if s.total_chapters else 0.0,
            }
            for s in subjects
        ],
    }


@router.get("/student/{student_id}/overview")
def student_analytics_overview(
    student_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    student = assert_student_access(db, current_user, student_id)
    rca = analyze_student_rca(db, student)
    sc = db.get(SchoolClass, student.class_id)

    fees = db.execute(select(FeeStructure).where(FeeStructure.student_id == student.id)).scalars().all()
    payments = db.execute(
        select(Payment).where(Payment.student_id == student.id, Payment.status == "Completed")
    ).scalars().all()
    net_fee = round(sum(f.net_payable for f in fees), 2)
    paid_fee = round(sum(p.amount for p in payments), 2)

    upcoming_exams = db.execute(
        select(Examination)
        .where(Examination.class_id == student.class_id, Examination.start_date >= date.today())
        .order_by(Examination.start_date.asc())
        .limit(5)
    ).scalars().all()

    upcoming_meetings = db.execute(
        select(ParentMeeting)
        .where(ParentMeeting.student_id == student.id, ParentMeeting.meeting_date >= date.today())
        .order_by(ParentMeeting.meeting_date.asc())
        .limit(5)
    ).scalars().all()

    return {
        "student": {
            "id": student.id,
            "student_code": student.student_code,
            "full_name": student.full_name,
            "class_name": sc.name if sc else "",
            "board": student.board,
            "guardian_name": student.guardian_name,
        },
        "measured_metrics": rca["measured_data"],
        "support_priority": rca["support_priority"],
        "fee_summary": {
            "net_payable": net_fee,
            "total_paid": paid_fee,
            "balance_due": round(max(0.0, net_fee - paid_fee), 2),
        },
        "upcoming_exams": [
            {"id": e.id, "name": e.name, "category": e.category, "start_date": str(e.start_date)}
            for e in upcoming_exams
        ],
        "upcoming_meetings": [
            {"id": m.id, "title": m.title, "meeting_date": str(m.meeting_date), "time_slot": m.time_slot, "status": m.status}
            for m in upcoming_meetings
        ],
    }
