from pydantic import BaseModel, EmailStr, Field, StringConstraints
from typing import Optional
from typing_extensions import Annotated


PasswordStr = Annotated[str, StringConstraints(min_length=8, max_length=256)]


class UserCreate(BaseModel):
    email: EmailStr
    password: PasswordStr


class UserOut(BaseModel):
    id: str
    email: EmailStr


class TokenOut(BaseModel):
    access_token: str
    token_type: str = Field(default="bearer")
    expires_in: int
