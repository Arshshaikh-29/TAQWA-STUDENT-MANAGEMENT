from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.auth import Permission, Role, RolePermission
from app.models.institute import InstituteSettings

DEFAULT_ROLES = [
    ("super_admin", "Full unrestricted institutional authority"),
    ("admin", "Institute administrator with configurable permissions"),
    ("teacher", "Faculty portal restricted to assigned classes and subjects"),
    ("student", "Student portal with read-only academic records and homework submission"),
    ("parent", "Parent portal restricted to linked children"),
]

DEFAULT_PERMISSIONS = [
    ("students.manage", "students", "Create, edit, import, export, and promote students"),
    ("teachers.manage", "teachers", "Create and manage faculty accounts and assignments"),
    ("academics.manage", "academics", "Manage classes, batches, subjects, and timetables"),
    ("attendance.manage", "attendance", "Mark and correct student attendance"),
    ("exams.manage", "examinations", "Create exams, enter and correct marks"),
    ("homework.manage", "homework", "Assign homework and upload study materials"),
    ("finance.view", "finance", "View fee structures, collections, and expense reports"),
    ("finance.manage", "finance", "Create fee plans, record payments, and manage expenses"),
    ("crm.manage", "crm", "Manage admission enquiries and conversions"),
    ("settings.manage", "settings", "Update institute configuration and audit logs"),
    ("users.manage", "users", "Create accounts, reset passwords, and manage permissions"),
]

ROLE_DEFAULT_PERMS = {
    "super_admin": [p[0] for p in DEFAULT_PERMISSIONS],
    "admin": [p[0] for p in DEFAULT_PERMISSIONS],
    "teacher": ["attendance.manage", "exams.manage", "homework.manage"],
    "student": [],
    "parent": [],
}


def bootstrap_rbac_and_institute(db: Session) -> None:
    role_map = {}
    for name, desc in DEFAULT_ROLES:
        r = db.execute(select(Role).where(Role.name == name)).scalar_one_or_none()
        if not r:
            r = Role(name=name, description=desc)
            db.add(r)
            db.flush()
        role_map[name] = r

    perm_map = {}
    for code, module, desc in DEFAULT_PERMISSIONS:
        p = db.execute(select(Permission).where(Permission.code == code)).scalar_one_or_none()
        if not p:
            p = Permission(code=code, module=module, description=desc)
            db.add(p)
            db.flush()
        perm_map[code] = p

    for rname, pcodes in ROLE_DEFAULT_PERMS.items():
        role = role_map[rname]
        for code in pcodes:
            perm = perm_map[code]
            exists = db.execute(
                select(RolePermission).where(
                    RolePermission.role_id == role.id,
                    RolePermission.permission_id == perm.id,
                )
            ).scalar_one_or_none()
            if not exists:
                db.add(RolePermission(role_id=role.id, permission_id=perm.id))

    inst = db.execute(select(InstituteSettings).limit(1)).scalar_one_or_none()
    if not inst:
        db.add(
            InstituteSettings(
                institute_name="Taqwa Education Hub",
                tagline="Study Centre | Counseling Services | Education Hub",
                address="Dost Apartment, Room 202, Tanwar Nagar, Near NCP Office, Mumbra, Maharashtra, India",
                contact_phone="9004698510",
                contact_email="office@taqwaeducationhub.in",
                principal_name="Principal, Taqwa Education Hub",
                geofence_latitude=19.1765,
                geofence_longitude=73.0258,
                geofence_radius_meters=200,
                low_attendance_threshold=75.0,
            )
        )
    db.commit()
