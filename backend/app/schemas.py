from pydantic import BaseModel, EmailStr, ConfigDict
from typing import Optional

class UserBase(BaseModel):
    email: EmailStr
    full_name: str

class UserCreate(UserBase):
    password: str

class UserResponse(UserBase):
    user_id: int
    phone: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)

class Token(BaseModel):
    access_token: str
    token_type: str

class StudentProfileBase(BaseModel):
    college: Optional[str] = None
    degree: Optional[str] = None
    branch: Optional[str] = None
    graduation_year: Optional[int] = None
    skills: Optional[str] = None

class StudentProfileUpdate(StudentProfileBase):
    pass

class StudentProfileResponse(StudentProfileBase):
    Profile_id: int
    user_id: int

    model_config = ConfigDict(from_attributes=True)

class ResumeResponse(BaseModel):
    resume_id: int
    user_id: int
    file_name: str
    file_type: Optional[str] = None
    uploaded_at: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)
