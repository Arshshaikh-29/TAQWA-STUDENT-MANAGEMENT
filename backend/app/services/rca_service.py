from collections import defaultdict
from typing import Any, Dict, List

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.academics import Examination, ExaminationSubject, Homework, HomeworkSubmission, Mark
from app.models.attendance import Attendance
from app.models.engagement import StudentRemark
from app.models.institute import Subject
from app.models.people import Student


def analyze_student_rca(db: Session, student: Student) -> Dict[str, Any]:
    """
    Explainable Root Cause Analysis (RCA) engine.
    Explicitly separates MEASURED DATA from RULE-BASED ADVISORY RECOMMENDATIONS
    and uses non-stigmatizing support indicators.
    """
    # 1. Attendance Metrics
    att_rows = db.execute(
        select(Attendance).where(Attendance.student_id == student.id)
    ).scalars().all()
    total_att = len(att_rows)
    present_att = sum(1 for a in att_rows if a.status in ("Present", "Late"))
    absent_att = sum(1 for a in att_rows if a.status == "Absent")
    attendance_pct = round((present_att / total_att) * 100.0, 2) if total_att else 100.0

    # 2. Homework Completion Metrics
    class_hw = db.execute(
        select(Homework).where(Homework.class_id == student.class_id)
    ).scalars().all()
    hw_ids = [h.id for h in class_hw if h.batch_id is None or h.batch_id == student.batch_id]
    hw_total = len(hw_ids)
    hw_completed = 0
    if hw_ids:
        subs = db.execute(
            select(HomeworkSubmission).where(
                HomeworkSubmission.student_id == student.id,
                HomeworkSubmission.homework_id.in_(hw_ids),
            )
        ).scalars().all()
        hw_completed = sum(1 for s in subs if s.status in ("Submitted", "Checked"))
    hw_pct = round((hw_completed / hw_total) * 100.0, 2) if hw_total else 100.0

    # 3. Marks & Subject-wise Performance + Exam Trend
    marks_rows = db.execute(
        select(Mark, ExaminationSubject, Subject, Examination)
        .join(ExaminationSubject, Mark.examination_subject_id == ExaminationSubject.id)
        .join(Subject, ExaminationSubject.subject_id == Subject.id)
        .join(Examination, Mark.examination_id == Examination.id)
        .where(Mark.student_id == student.id)
        .order_by(Examination.start_date.asc())
    ).all()

    subject_scores: Dict[str, List[float]] = defaultdict(list)
    exam_totals: Dict[int, Dict[str, Any]] = {}
    for mark, exam_sub, subject, exam in marks_rows:
        pct = 0.0 if (mark.is_absent or mark.marks_obtained is None) else (mark.marks_obtained / exam_sub.max_marks) * 100.0
        subject_scores[subject.name].append(pct)
        if exam.id not in exam_totals:
            exam_totals[exam.id] = {
                "exam_name": exam.name,
                "date": str(exam.start_date),
                "obtained": 0.0,
                "max": 0.0,
            }
        exam_totals[exam.id]["obtained"] += 0.0 if (mark.is_absent or mark.marks_obtained is None) else mark.marks_obtained
        exam_totals[exam.id]["max"] += exam_sub.max_marks

    subject_averages = {
        subj: round(sum(vals) / len(vals), 2) for subj, vals in subject_scores.items()
    }
    weak_subjects = [subj for subj, avg in subject_averages.items() if avg < 60.0]

    exam_series = []
    for data in exam_totals.values():
        pct = round((data["obtained"] / data["max"]) * 100.0, 2) if data["max"] > 0 else 0.0
        exam_series.append({"exam_name": data["exam_name"], "date": data["date"], "percentage": pct})

    overall_exam_pct = (
        round(sum(e["percentage"] for e in exam_series) / len(exam_series), 2)
        if exam_series
        else None
    )

    exam_trend = "Insufficient Data"
    if len(exam_series) >= 2:
        delta = exam_series[-1]["percentage"] - exam_series[0]["percentage"]
        if delta >= 5.0:
            exam_trend = "Improving"
        elif delta <= -5.0:
            exam_trend = "Declining"
        else:
            exam_trend = "Stable"

    # 4. Chapter Completion for student's class
    class_subjects = db.execute(
        select(Subject).where(Subject.class_id == student.class_id, Subject.is_active.is_(True))
    ).scalars().all()
    chapter_pcts = [
        min(100.0, (s.completed_chapters / s.total_chapters) * 100.0)
        for s in class_subjects
        if s.total_chapters > 0
    ]
    chapter_completion_pct = round(sum(chapter_pcts) / len(chapter_pcts), 2) if chapter_pcts else 0.0

    # 5. Teacher Remarks count
    remarks_count = len(
        db.execute(select(StudentRemark).where(StudentRemark.student_id == student.id)).scalars().all()
    )

    # Explainable Risk / Support Rules (Non-stigmatizing)
    triggered_factors: List[str] = []
    advisory_recommendations: List[str] = []
    score = 0

    if total_att >= 3 and attendance_pct < 75.0:
        score += 2
        triggered_factors.append(f"Attendance is {attendance_pct}% (below 75% institute guideline)")
        advisory_recommendations.append(
            "Schedule a supportive parent check-in to address recent absences and share missed lecture notes."
        )
    elif total_att >= 3 and attendance_pct < 85.0:
        score += 1
        triggered_factors.append(f"Attendance is {attendance_pct}% (moderate regularity gap)")
        advisory_recommendations.append(
            "Encourage regular attendance and monitor weekly presence with gentle reminders."
        )

    if hw_total >= 1 and hw_pct < 70.0:
        score += 2
        triggered_factors.append(f"Homework completion is {hw_pct}% ({hw_completed}/{hw_total} submitted)")
        advisory_recommendations.append(
            "Break upcoming homework into guided milestone practice sets and review submission blockers."
        )

    if overall_exam_pct is not None and overall_exam_pct < 50.0:
        score += 2
        triggered_factors.append(f"Average exam score is {overall_exam_pct}%")
        advisory_recommendations.append(
            "Arrange targeted remedial sessions focusing on foundational concepts and guided doubt-clearing."
        )
    elif overall_exam_pct is not None and overall_exam_pct < 65.0:
        score += 1
        triggered_factors.append(f"Average exam score is {overall_exam_pct}%")
        advisory_recommendations.append(
            "Assign structured chapter-wise practice worksheets and weekly mini-assessments."
        )

    if exam_trend == "Declining":
        score += 1
        triggered_factors.append("Recent examination trend shows a downward shift (>= 5 percentage points)")
        advisory_recommendations.append(
            "Compare recent answer scripts with earlier strong tests to identify specific topic gaps."
        )

    if weak_subjects:
        advisory_recommendations.append(
            f"Prioritize extra practice and revision clinics in: {', '.join(weak_subjects)}."
        )

    if not advisory_recommendations:
        advisory_recommendations.append(
            "Student metrics are steady. Continue regular practice tests and offer enrichment problems."
        )

    if score >= 4:
        support_priority = "High Support Priority"
    elif score >= 2:
        support_priority = "Moderate Support"
    else:
        support_priority = "On Track"

    return {
        "student_id": student.id,
        "student_name": student.full_name,
        "student_code": student.student_code,
        "support_priority": support_priority,
        "measured_data": {
            "attendance_percent": attendance_pct,
            "total_attendance_records": total_att,
            "absent_days": absent_att,
            "homework_completion_percent": hw_pct,
            "homework_completed": hw_completed,
            "homework_assigned": hw_total,
            "overall_exam_percent": overall_exam_pct,
            "exam_trend": exam_trend,
            "exam_series": exam_series,
            "subject_averages": subject_averages,
            "weak_subjects": weak_subjects,
            "class_chapter_completion_percent": chapter_completion_pct,
            "teacher_remarks_count": remarks_count,
        },
        "explainable_factors": triggered_factors,
        "advisory_recommendations": advisory_recommendations,
        "recommendation_disclaimer": (
            "Advisory recommendations are generated from transparent rule-based academic thresholds "
            "to support teacher mentoring, and are clearly distinct from measured institute records."
        ),
    }
