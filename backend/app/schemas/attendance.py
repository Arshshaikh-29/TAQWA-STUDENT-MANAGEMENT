from datetime import date, datetime
from typing import List, Optional
from pydantic import BaseModel, Field


class AttendanceEntryItem(BaseModel):
    student_id: int
    status: str = Field(pattern="^(Present|Absent|Late|Leave)$")
    remarks: Optional[str] = Field(default=None, max_length=255)


class AttendanceBulkMarkRequest(BaseModel):
    class_id: int
    batch_id: Optional[int] = None
    subject_id: Optional[int] = None
    attendance_date: date
    entries: List[AttendanceEntryItem] = Field(min_length=1)


class AttendanceCorrectionRequest(BaseModel):
    status: str = Field(pattern="^(Present|Absent|Late|Leave)$")
    remarks: Optional[str] = Field(default=None, max_length=255)
    correction_reason: str = Field(min_length=4, max_length=500)


class TeacherGPSCheckInRequest(BaseModel):
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    accuracy_meters: float = Field(ge=0, le=5000)
    client_timestamp: Optional[datetime] = None
    remarks: Optional[str] = Field(default=None, max_length=255)
