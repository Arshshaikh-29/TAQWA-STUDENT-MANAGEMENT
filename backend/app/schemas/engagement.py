from datetime import date
from typing import List, Optional
from pydantic import BaseModel, Field


class AdmissionEnquiryCreate(BaseModel):
    student_name: str = Field(min_length=2, max_length=140)
    parent_name: str = Field(min_length=2, max_length=140)
    parent_contact: str = Field(min_length=8, max_length=20)
    interested_standard: int = Field(ge=5, le=12)
    board: str = Field(min_length=2, max_length=60)
    source: str = Field(default="Walk-in", max_length=60)
    status: str = Field(
        default="New",
        pattern="^(New|Contacted|Interested|Follow-up|Admitted|Not Interested)$",
    )
    counsellor_user_id: Optional[int] = None
    follow_up_date: Optional[date] = None
    remarks: Optional[str] = None


class AdmissionEnquiryUpdate(BaseModel):
    status: Optional[str] = Field(
        default=None,
        pattern="^(New|Contacted|Interested|Follow-up|Admitted|Not Interested)$",
    )
    counsellor_user_id: Optional[int] = None
    follow_up_date: Optional[date] = None
    remarks: Optional[str] = None


class ConvertEnquiryRequest(BaseModel):
    date_of_birth: date
    gender: str = Field(pattern="^(Male|Female|Other)$")
    class_id: int
    batch_id: Optional[int] = None
    academic_year_id: int
    address: str = Field(min_length=4)
    guardian_relation: str = Field(default="Father", max_length=40)


class ParentMeetingCreate(BaseModel):
    title: str = Field(min_length=2, max_length=180)
    student_id: int
    parent_id: Optional[int] = None
    teacher_id: Optional[int] = None
    meeting_date: date
    time_slot: str = Field(min_length=3, max_length=50)
    academic_concerns: Optional[str] = None


class ParentMeetingUpdate(BaseModel):
    status: Optional[str] = Field(
        default=None, pattern="^(Scheduled|Completed|Cancelled|Parent Absent)$"
    )
    parent_attended: Optional[bool] = None
    academic_concerns: Optional[str] = None
    meeting_remarks: Optional[str] = None
    follow_up_actions: Optional[str] = None


class NotificationCreate(BaseModel):
    recipient_user_id: Optional[int] = None
    target_role: Optional[str] = Field(default=None, pattern="^(admin|teacher|student|parent|all)$")
    target_class_id: Optional[int] = None
    category: str = Field(
        pattern="^(Homework|Attendance|Examinations|Marks|Fees|Timetable|Announcements|Parent Meetings|Notices)$"
    )
    title: str = Field(min_length=2, max_length=180)
    message: str = Field(min_length=4)


class StudentRemarkCreate(BaseModel):
    student_id: int
    category: str = Field(
        default="Academic",
        pattern="^(Academic|Attendance|Homework|Conduct|Appreciation)$",
    )
    remark: str = Field(min_length=4)
    visible_to_parent: bool = True


class RCARecordCreate(BaseModel):
    student_id: int
    weak_topics: List[str] = []
    teacher_observations: Optional[str] = None
    remedial_plan: Optional[str] = None
    extra_practice_assigned: Optional[str] = None
    status: str = Field(default="Open", pattern="^(Open|In Progress|Improved|Resolved)$")


class RCARecordUpdate(BaseModel):
    weak_topics: Optional[List[str]] = None
    teacher_observations: Optional[str] = None
    remedial_plan: Optional[str] = None
    extra_practice_assigned: Optional[str] = None
    status: Optional[str] = Field(default=None, pattern="^(Open|In Progress|Improved|Resolved)$")
