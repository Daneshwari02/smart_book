import re
from typing import Optional, List
from pydantic import BaseModel, Field, EmailStr, field_validator

# Basic validation regexes
USERNAME_REGEX = re.compile(r"^[a-zA-Z0-9_\-]+$")
PHONE_REGEX = re.compile(r"^\+?[0-9\s\-()]+$")

class UserSignup(BaseModel):
    username: str = Field(..., min_length=3, max_length=50)
    password: str = Field(..., min_length=6, max_length=100)

    @field_validator("username")
    @classmethod
    def validate_username(cls, value: str) -> str:
        if not USERNAME_REGEX.match(value):
            raise ValueError("Username can only contain alphanumeric characters, underscores, and hyphens.")
        return value

class UserLogin(BaseModel):
    username: str
    password: str

class ContactCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    phone: str = Field(..., min_length=3, max_length=30)
    email: Optional[str] = None
    company: Optional[str] = Field(None, max_length=100)
    address: Optional[str] = Field(None, max_length=200)
    tags: Optional[str] = Field(None, max_length=100)  # Comma-separated list
    is_favorite: Optional[bool] = False

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, value: str) -> str:
        value = value.strip()
        if not PHONE_REGEX.match(value):
            raise ValueError("Phone number must contain only numbers, spaces, parentheses, hyphens, and optional '+' prefix.")
        return value

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: Optional[str]) -> Optional[str]:
        if not value:
            return None
        value = value.strip()
        # Simple email regex validation
        email_regex = re.compile(r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$")
        if not email_regex.match(value):
            raise ValueError("Invalid email format.")
        return value

class ContactUpdate(ContactCreate):
    pass

class ContactResponse(BaseModel):
    id: int
    name: str
    phone: str
    email: Optional[str] = None
    company: Optional[str] = None
    address: Optional[str] = None
    tags: Optional[str] = None
    is_favorite: bool
    created_at: str
    updated_at: str
