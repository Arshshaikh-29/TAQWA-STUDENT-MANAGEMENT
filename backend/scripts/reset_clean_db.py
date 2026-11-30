"""
Clean database reset script for Taqwa Education Hub.
Removes ALL dummy/sample students, teachers, parents, classes, batches, subjects,
attendance, exams, marks, homework, fees, receipts, expenses, CRM enquiries,
meetings, RCA records, remarks, and notifications.

Preserves ONLY:
  1. RBAC roles, permissions & role_permissions
  2. Taqwa Education Hub official institute settings
  3. One active Academic Year (2026-2027)
  4. Existing Super Admin account(s) (or creates one if ADMIN_EMAIL & ADMIN_PASSWORD env vars are given)
"""
import os
import secrets
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import delete, select

from app.core.bootstrap import bootstrap_rbac_and_institute
from app.core.database import SessionLocal
from app.core.security import hash_password, validate_password_strength
from app.models.academics import (
    Examination,
    ExaminationSubject,
    Homework,
    HomeworkSubmission,
    Mark,
    StudyMaterial,
    TeacherLeave,
    Timetable,
)
from app.models.attendance import Attendance, TeacherAttendance
from app.models.auth import LoginAttempt, Role, User, UserPermission, UserSession
from app.models.engagement import (
    AdmissionEnquiry,
    AuditLog,
    Notification,
    ParentMeeting,
    RCARecord,
    StudentRemark,
    UploadedFile,
)
from app.models.finance import Expense, FeeStructure, Payment, Receipt
from app.models.institute import AcademicYear, Batch, SchoolClass, Subject
from app.models.people import (
    Enrollment,
    Parent,
    ParentStudentLink,
    Student,
    Teacher,
    TeacherAssignment,
)


def main() -> None:
    db = SessionLocal()
    try:
        bootstrap_rbac_and_institute(db)

        # Delete all operational & dummy records in safe FK order
        tables_to_purge = [
            AuditLog,
            LoginAttempt,
            UserSession,
            UploadedFile,
            Notification,
            ParentMeeting,
            AdmissionEnquiry,
            RCARecord,
            StudentRemark,
            Receipt,
            Payment,
            FeeStructure,
            Expense,
            HomeworkSubmission,
            Homework,
            StudyMaterial,
            Mark,
            ExaminationSubject,
            Examination,
            TeacherLeave,
            Timetable,
            TeacherAttendance,
            Attendance,
            TeacherAssignment,
            Enrollment,
            ParentStudentLink,
            Student,
            Parent,
            Teacher,
            Subject,
            Batch,
            SchoolClass,
            AcademicYear,
        ]
        for model in tables_to_purge:
            db.execute(delete(model))

        # Remove all non-super_admin users (dummy teachers, students, parents)
        super_role = db.execute(select(Role).where(Role.name == "super_admin")).scalar_one()
        non_admins = db.execute(select(User).where(User.role_id != super_role.id)).scalars().all()
        for u in non_admins:
            db.delete(u)
        db.flush()

        # Ensure 1 clean current academic year exists so admin can immediately add classes/students
        db.add(
            AcademicYear(
                name="2026-2027",
                start_date=date(2026, 6, 1),
                end_date=date(2027, 4, 30),
                is_current=True,
            )
        )

        # Ensure at least one Super Admin account exists
        super_admins = db.execute(select(User).where(User.role_id == super_role.id)).scalars().all()
        created_cred = None
        if not super_admins:
            email = os.environ.get("ADMIN_EMAIL", "admin@taqwaeducationhub.in").strip().lower()
            name = os.environ.get("ADMIN_NAME", "Taqwa Super Admin").strip()
            pw = os.environ.get("ADMIN_PASSWORD") or f"Tq#{secrets.token_hex(4)}A9!"
            validate_password_strength(pw)
            db.add(
                User(
                    email=email,
                    full_name=name,
                    phone="9004698510",
                    role_id=super_role.id,
                    password_hash=hash_password(pw),
                    is_active=True,
                )
            )
            created_cred = (email, pw)

        db.commit()
        print("===============================================================")
        print("DATABASE CLEANED SUCCESSFULLY — ALL DUMMY DATA REMOVED")
        print("  Students: 0 | Teachers: 0 | Parents: 0 | Classes: 0")
        print("  Active Academic Year: 2026-2027")
        if created_cred:
            print(f"  Super Admin Created: {created_cred[0]} / {created_cred[1]}")
        else:
            print(f"  Preserved Super Admin: {', '.join(u.email for u in super_admins)}")
        print("===============================================================")
    finally:
        db.close()


if __name__ == "__main__":
    main()
