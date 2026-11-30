from datetime import date
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field


class InstituteSettingsUpdate(BaseModel):
    institute_name: Optional[str] = Field(default=None, max_length=180)
    tagline: Optional[str] = Field(default=None, max_length=255)
    address: Optional[str] = None
    contact_phone: Optional[str] = Field(default=None, max_length=30)
    contact_email: Optional[str] = Field(default=None, max_length=180)
    principal_name: Optional[str] = Field(default=None, max_length=140)
    geofence_latitude: Optional[float] = Field(default=None, ge=-90, le=90)
    geofence_longitude: Optional[float] = Field(default=None, ge=-180, le=180)
    geofence_radius_meters: Optional[int] = Field(default=None, ge=25, le=5000)
    low_attendance_threshold: Optional[float] = Field(default=None, ge=30, le=100)
    supported_boards: Optional[List[str]] = None
    report_card_templates: Optional[Dict[str, Any]] = None
    whatsapp_integration_enabled: Optional[bool] = None


class InstituteSettingsResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    institute_name: str
    tagline: str
    address: str
    contact_phone: str
    contact_email: Optional[str]
    principal_name: str
    geofence_latitude: float
    geofence_longitude: float
    geofence_radius_meters: int
    low_attendance_threshold: float
    supported_boards: List[str]
    report_card_templates: Dict[str, Any]
    whatsapp_integration_enabled: bool


class AcademicYearCreate(BaseModel):
    name: str = Field(min_length=4, max_length=40)
    start_date: date
    end_date: date
    is_current: bool = False


class AcademicYearResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    start_date: date
    end_date: date
    is_current: bool


class SchoolClassCreate(BaseModel):
    name: Optional[str] = Field(default=None, max_length=80)
    standard: int = Field(ge=5, le=12)
    board: str = Field(min_length=2, max_length=60)
    division: str = Field(default="A", min_length=1, max_length=20)


class SchoolClassResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    standard: int
    board: str
    division: str
    is_active: bool


class BatchCreate(BaseModel):
    class_id: int
    name: str = Field(min_length=2, max_length=80)
    timing: str = Field(min_length=3, max_length=80)
    room: Optional[str] = Field(default=None, max_length=50)
    capacity: int = Field(default=40, ge=1, le=200)


class BatchResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    class_id: int
    name: str
    timing: str
    room: Optional[str]
    capacity: int
    is_active: bool


class SubjectCreate(BaseModel):
    class_id: int
    name: str = Field(min_length=2, max_length=100)
    code: str = Field(min_length=2, max_length=30)
    max_marks: float = Field(default=100.0, gt=0, le=500)
    total_chapters: int = Field(default=12, ge=1, le=100)


class SubjectChapterUpdate(BaseModel):
    completed_chapters: int = Field(ge=0, le=100)
    total_chapters: Optional[int] = Field(default=None, ge=1, le=100)


class SubjectResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    class_id: int
    name: str
    code: str
    max_marks: float
    total_chapters: int
    completed_chapters: int
    is_active: bool
