from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, EmailStr, Field


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class GoogleLoginRequest(BaseModel):
    credential: str = Field(min_length=20, max_length=4096)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


class AdminResetPasswordRequest(BaseModel):
    new_password: str = Field(min_length=8, max_length=128)
    must_change_password: bool = True


class UserCreateRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=140)
    phone: Optional[str] = Field(default=None, max_length=20)
    role_name: str = Field(pattern="^(super_admin|admin|teacher|student|parent)$")
    password: str = Field(min_length=8, max_length=128)


class UserUpdateRequest(BaseModel):
    email: Optional[EmailStr] = None
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=140)
    phone: Optional[str] = Field(default=None, max_length=20)
    is_active: Optional[bool] = None
    role_name: Optional[str] = Field(default=None, pattern="^(super_admin|admin|teacher|student|parent)$")


class PermissionOverrideItem(BaseModel):
    permission_code: str
    is_granted: bool


class UpdateUserPermissionsRequest(BaseModel):
    overrides: List[PermissionOverrideItem]


class UserMeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    full_name: str
    phone: Optional[str]
    role: str
    is_active: bool
    must_change_password: bool
    permissions: List[str]
    last_login_at: Optional[datetime]
    teacher_id: Optional[int] = None
    student_id: Optional[int] = None
    parent_id: Optional[int] = None


class UserListItem(BaseModel):
    id: int
    email: str
    full_name: str
    phone: Optional[str]
    role: str
    is_active: bool
    last_login_at: Optional[datetime]
    created_at: datetime
    permissions: List[str] = []
