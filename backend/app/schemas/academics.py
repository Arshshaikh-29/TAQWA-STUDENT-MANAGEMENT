from datetime import date, time
from typing import List, Optional
from pydantic import BaseModel, Field


class ExamSubjectInput(BaseModel):
    subject_id: int
    max_marks: float = Field(gt=0, le=500)
    passing_marks: float = Field(ge=0, le=500)
    exam_date: Optional[date] = None


class ExaminationCreate(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    category: str = Field(
        pattern="^(Weekly Test|Chapter Test|Unit Test|Preliminary Examination|Board Preparation|Mock Examination)$"
    )
    class_id: int
    batch_id: Optional[int] = None
    academic_year_id: int
    board_template: str = Field(default="SSC", pattern="^(SSC|HSC|CBSE|ICSE)$")
    start_date: date
    end_date: date
    is_published: bool = True
    description: Optional[str] = None
    subjects: List[ExamSubjectInput] = Field(min_length=1)


class MarkEntryItem(BaseModel):
    student_id: int
    marks_obtained: Optional[float] = Field(default=None, ge=0, le=500)
    is_absent: bool = False
    remarks: Optional[str] = Field(default=None, max_length=255)


class MarksBulkEntryRequest(BaseModel):
    examination_subject_id: int
    entries: List[MarkEntryItem] = Field(min_length=1)


class MarkCorrectionRequest(BaseModel):
    marks_obtained: Optional[float] = Field(default=None, ge=0, le=500)
    is_absent: bool = False
    remarks: Optional[str] = Field(default=None, max_length=255)
    correction_reason: str = Field(min_length=4, max_length=500)


class HomeworkCreate(BaseModel):
    title: str = Field(min_length=2, max_length=180)
    description: str = Field(min_length=4)
    chapter_name: Optional[str] = Field(default=None, max_length=140)
    class_id: int
    batch_id: Optional[int] = None
    subject_id: int
    due_date: date
    allow_submission: bool = True
    attachment_file_id: Optional[str] = None
    is_important_questions: bool = False


class HomeworkSubmissionRequest(BaseModel):
    submission_text: Optional[str] = None
    attachment_file_id: Optional[str] = None


class HomeworkReviewRequest(BaseModel):
    status: str = Field(pattern="^(Pending|Submitted|Checked|Late|Incomplete)$")
    teacher_feedback: Optional[str] = None


class StudyMaterialCreate(BaseModel):
    title: str = Field(min_length=2, max_length=180)
    category: str = Field(
        pattern="^(Notes|Question Paper|Important Questions|Formula Sheet|Reference)$"
    )
    chapter_name: Optional[str] = Field(default=None, max_length=140)
    description: Optional[str] = None
    class_id: int
    batch_id: Optional[int] = None
    subject_id: int
    file_id: Optional[str] = None


class TimetableSlotCreate(BaseModel):
    academic_year_id: int
    class_id: int
    batch_id: Optional[int] = None
    subject_id: int
    teacher_id: int
    day_of_week: int = Field(ge=0, le=6)
    start_time: time
    end_time: time
    room: str = Field(default="Room 202", max_length=50)


class TimetableSlotUpdate(BaseModel):
    teacher_id: Optional[int] = None
    substitute_teacher_id: Optional[int] = None
    day_of_week: Optional[int] = Field(default=None, ge=0, le=6)
    start_time: Optional[time] = None
    end_time: Optional[time] = None
    room: Optional[str] = Field(default=None, max_length=50)
    is_cancelled: Optional[bool] = None
    cancellation_note: Optional[str] = Field(default=None, max_length=255)


class TeacherLeaveCreate(BaseModel):
    start_date: date
    end_date: date
    reason: str = Field(min_length=4)


class TeacherLeaveReview(BaseModel):
    status: str = Field(pattern="^(Approved|Rejected)$")
    review_remarks: Optional[str] = Field(default=None, max_length=255)
    substitute_teacher_id: Optional[int] = None
