from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import select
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
)
from app.core.files import save_private_upload
from app.models.auth import User
from app.models.engagement import UploadedFile
from app.models.people import Student, Teacher

router = APIRouter(prefix="/files", tags=["Private File Storage"])
settings = get_settings()

VALID_SCOPES = {
    "student_photo",
    "student_doc",
    "teacher_photo",
    "homework",
    "submission",
    "study_material",
}


@router.post("/upload", status_code=status.HTTP_201_CREATED)
async def upload_private_file(
    scope_type: str = Form(...),
    scope_class_id: Optional[int] = Form(default=None),
    scope_student_id: Optional[int] = Form(default=None),
    file: UploadFile = File(...),
    request: Request = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if scope_type not in VALID_SCOPES:
        raise HTTPException(status_code=400, detail="Invalid upload scope.")

    role = current_user.role.name
    if scope_type in {"student_photo", "student_doc", "teacher_photo"} and role not in ADMIN_ROLES:
        raise HTTPException(status_code=403, detail="Only administrators may upload profile documents.")
    if scope_type in {"homework", "study_material"} and role not in (*ADMIN_ROLES, ROLE_TEACHER):
        raise HTTPException(status_code=403, detail="Only teachers or admins may upload course files.")
    if scope_type == "submission" and role != ROLE_STUDENT:
        raise HTTPException(status_code=403, detail="Only students may upload assignment submissions.")

    if scope_type == "submission":
        st = get_student_for_user(db, current_user)
        scope_student_id = st.id
        scope_class_id = st.class_id

    allowed_exts = (
        {".jpg", ".jpeg", ".png", ".webp"}
        if scope_type in {"student_photo", "teacher_photo"}
        else {".pdf", ".jpg", ".jpeg", ".png", ".webp"}
    )
    file_uuid, original_name, content_type, size_bytes, stored_name = await save_private_upload(
        file, allowed_exts=allowed_exts
    )

    uf = UploadedFile(
        file_uuid=file_uuid,
        original_name=original_name,
        stored_path=stored_name,
        content_type=content_type,
        size_bytes=size_bytes,
        scope_type=scope_type,
        scope_class_id=scope_class_id,
        scope_student_id=scope_student_id,
        uploaded_by_user_id=current_user.id,
    )
    db.add(uf)

    # Link profile photo/docs automatically if student/teacher ID given
    if scope_type == "student_photo" and scope_student_id:
        st = db.get(Student, scope_student_id)
        if st:
            st.photo_file_id = file_uuid
    elif scope_type == "student_doc" and scope_student_id:
        st = db.get(Student, scope_student_id)
        if st:
            docs = list(st.document_file_ids or [])
            docs.append(file_uuid)
            st.document_file_ids = docs

    record_audit_log(
        db,
        action="file.uploaded",
        entity_type="uploaded_file",
        entity_id=file_uuid,
        actor_user_id=current_user.id,
        actor_role=role,
        details={"scope_type": scope_type, "size_bytes": size_bytes, "content_type": content_type},
        request=request,
    )
    db.commit()
    return {
        "file_uuid": file_uuid,
        "original_name": original_name,
        "content_type": content_type,
        "size_bytes": size_bytes,
    }


@router.get("/{file_uuid}")
def download_private_file(
    file_uuid: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    uf = db.execute(select(UploadedFile).where(UploadedFile.file_uuid == file_uuid)).scalar_one_or_none()
    if not uf:
        raise HTTPException(status_code=404, detail="File not found.")

    role = current_user.role.name
    if role not in ADMIN_ROLES:
        if uf.scope_student_id is not None:
            assert_student_access(db, current_user, uf.scope_student_id)
        elif uf.scope_class_id is not None:
            if role == ROLE_STUDENT:
                st = get_student_for_user(db, current_user)
                if st.class_id != uf.scope_class_id:
                    raise HTTPException(status_code=403, detail="Unauthorized file access.")
            elif role == ROLE_PARENT:
                linked = get_parent_linked_student_ids(db, current_user)
                cids = {s.class_id for s in db.execute(select(Student).where(Student.id.in_(linked))).scalars().all()} if linked else set()
                if uf.scope_class_id not in cids:
                    raise HTTPException(status_code=403, detail="Unauthorized file access.")
            elif role == ROLE_TEACHER:
                assert_teacher_scope(db, current_user, class_id=uf.scope_class_id)
        elif uf.uploaded_by_user_id != current_user.id:
            raise HTTPException(status_code=403, detail="Unauthorized file access.")

    file_path = (settings.upload_path / uf.stored_path).resolve()
    if not file_path.exists() or settings.upload_path not in file_path.parents:
        raise HTTPException(status_code=404, detail="Stored file missing.")

    return FileResponse(
        path=str(file_path),
        media_type=uf.content_type,
        filename=uf.original_name,
    )
