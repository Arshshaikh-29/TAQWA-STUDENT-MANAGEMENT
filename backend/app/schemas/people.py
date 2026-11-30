from datetime import date
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, EmailStr, Field


class StudentCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=140)
    date_of_birth: date
    gender: str = Field(pattern="^(Male|Female|Other)$")
    class_id: int
    batch_id: Optional[int] = None
    academic_year_id: int
    board: str = Field(min_length=2, max_length=60)
    phone: Optional[str] = Field(default=None, max_length=20)
    email: Optional[EmailStr] = None
    guardian_name: str = Field(min_length=2, max_length=140)
    guardian_phone: str = Field(min_length=8, max_length=20)
    guardian_relation: str = Field(default="Father", max_length=40)
    address: str = Field(min_length=4)
    admission_date: date
    previous_school: Optional[str] = Field(default=None, max_length=180)
    previous_percentage: Optional[str] = Field(default=None, max_length=30)
    previous_academic_records: Optional[Dict[str, Any]] = None
    create_portal_account: bool = False
    portal_password: Optional[str] = Field(default=None, min_length=8, max_length=128)


class StudentUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=140)
    date_of_birth: Optional[date] = None
    gender: Optional[str] = Field(default=None, pattern="^(Male|Female|Other)$")
    class_id: Optional[int] = None
    batch_id: Optional[int] = None
    board: Optional[str] = Field(default=None, max_length=60)
    phone: Optional[str] = Field(default=None, max_length=20)
    email: Optional[EmailStr] = None
    guardian_name: Optional[str] = Field(default=None, max_length=140)
    guardian_phone: Optional[str] = Field(default=None, max_length=20)
    guardian_relation: Optional[str] = Field(default=None, max_length=40)
    address: Optional[str] = None
    previous_school: Optional[str] = None
    previous_percentage: Optional[str] = None
    previous_academic_records: Optional[Dict[str, Any]] = None
    is_active: Optional[bool] = None


class StudentPromoteRequest(BaseModel):
    student_ids: List[int] = Field(min_length=1)
    target_academic_year_id: int
    target_class_id: int
    target_batch_id: Optional[int] = None


class StudentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: Optional[int]
    student_code: str
    full_name: str
    date_of_birth: date
    gender: str
    class_id: int
    class_name: Optional[str] = None
    batch_id: Optional[int]
    batch_name: Optional[str] = None
    academic_year_id: int
    board: str
    phone: Optional[str]
    email: Optional[str]
    guardian_name: str
    guardian_phone: str
    guardian_relation: str
    address: str
    admission_date: date
    previous_school: Optional[str]
    previous_percentage: Optional[str]
    previous_academic_records: Optional[Dict[str, Any]]
    photo_file_id: Optional[str]
    document_file_ids: List[str] = []
    is_active: bool


class TeacherCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=140)
    email: EmailStr
    phone: str = Field(min_length=8, max_length=20)
    password: str = Field(min_length=8, max_length=128)
    qualification: str = Field(min_length=2, max_length=160)
    experience_years: int = Field(default=0, ge=0, le=60)
    specialization: str = Field(min_length=2, max_length=160)
    joining_date: date
    employment_status: str = Field(default="Active", max_length=30)
    address: Optional[str] = None


class TeacherUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, max_length=140)
    phone: Optional[str] = Field(default=None, max_length=20)
    qualification: Optional[str] = Field(default=None, max_length=160)
    experience_years: Optional[int] = Field(default=None, ge=0, le=60)
    specialization: Optional[str] = Field(default=None, max_length=160)
    employment_status: Optional[str] = Field(default=None, max_length=30)
    address: Optional[str] = None
    is_active: Optional[bool] = None


class TeacherAssignmentCreate(BaseModel):
    teacher_id: int
    class_id: int
    batch_id: Optional[int] = None
    subject_id: int
    academic_year_id: int


class ParentCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=140)
    email: EmailStr
    phone: str = Field(min_length=8, max_length=20)
    password: str = Field(min_length=8, max_length=128)
    occupation: Optional[str] = Field(default=None, max_length=120)
    address: Optional[str] = None
    student_ids: List[int] = []
    relationship_type: str = Field(default="Father", max_length=40)


class ParentLinkRequest(BaseModel):
    student_id: int
    relationship_type: str = Field(default="Guardian", max_length=40)
    is_primary: bool = True
