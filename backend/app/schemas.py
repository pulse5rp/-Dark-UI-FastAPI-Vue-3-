import re
from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator

USERNAME_PATTERN = re.compile(r"^[a-zA-Z0-9_.-]+$")


class RegisterRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=32)
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    confirm_password: str = Field(..., min_length=8, max_length=128)

    @field_validator("username", mode="before")
    @classmethod
    def normalize_username(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip()
        return value

    @field_validator("username")
    @classmethod
    def validate_username_format(cls, value: str) -> str:
        if not USERNAME_PATTERN.match(value):
            raise ValueError(
                "Имя пользователя может содержать только латинские буквы, цифры, '_', '.' и '-'."
            )
        if value[0] in "._-" or value[-1] in "._-":
            raise ValueError(
                "Имя пользователя должно начинаться и заканчиваться буквой или цифрой."
            )
        return value

    @field_validator("password")
    @classmethod
    def validate_password_strength(cls, value: str) -> str:
        if not any(ch.islower() for ch in value):
            raise ValueError("Пароль должен содержать хотя бы одну строчную букву.")
        if not any(ch.isupper() for ch in value):
            raise ValueError("Пароль должен содержать хотя бы одну заглавную букву.")
        if not any(ch.isdigit() for ch in value):
            raise ValueError("Пароль должен содержать хотя бы одну цифру.")
        if not any(not ch.isalnum() for ch in value):
            raise ValueError("Пароль должен содержать хотя бы один специальный символ.")
        return value

    @model_validator(mode="after")
    def passwords_match(self) -> "RegisterRequest":
        if self.password != self.confirm_password:
            raise ValueError("Пароли не совпадают.")
        return self


class RegisterResponse(BaseModel):
    id: int
    username: str
    email: str
    created_at: str
    message: str


class LoginRequest(BaseModel):
    identifier: str = Field(..., min_length=1, max_length=254)
    password: str = Field(..., min_length=1, max_length=128)

    @field_validator("identifier", mode="before")
    @classmethod
    def normalize_identifier(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip()
        return value


class LoginResponse(BaseModel):
    id: int
    username: str
    email: str
    created_at: str
    message: str


class AvailabilityResponse(BaseModel):
    field: str
    available: bool
    message: str
