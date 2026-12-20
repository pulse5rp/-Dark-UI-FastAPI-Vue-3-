from contextlib import asynccontextmanager
import sqlite3
from typing import Optional

from fastapi import FastAPI, HTTPException, Query, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from .config import CORS_ORIGINS, DATABASE_PATH, FRONTEND_DIR
from .database import get_connection, init_db
from .schemas import (
    AvailabilityResponse,
    LoginRequest,
    LoginResponse,
    RegisterRequest,
    RegisterResponse,
)
from .security import hash_password, verify_password


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db(DATABASE_PATH)
    yield


app = FastAPI(
    title="Dark UI Registration API",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _format_validation_error(err: dict) -> tuple[str, str]:
    loc = [str(part) for part in err.get("loc", []) if part != "body"]
    field = loc[-1] if loc else "general"
    msg = err.get("msg", "Некорректное значение.")

    if msg.startswith("Value error, "):
        msg = msg.removeprefix("Value error, ")
    elif "at least" in msg and "characters" in msg:
        min_len = err.get("ctx", {}).get("min_length", "")
        msg = f"Минимальная длина: {min_len} символов."
    elif "at most" in msg and "characters" in msg:
        max_len = err.get("ctx", {}).get("max_length", "")
        msg = f"Максимальная длина: {max_len} символов."
    elif "not a valid email address" in msg or "valid email" in msg.lower():
        msg = "Введите корректный адрес электронной почты."
    elif "Field required" in msg:
        msg = "Поле обязательно для заполнения."

    if "Пароли не совпадают" in msg:
        field = "confirm_password"

    return field, msg


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(_: Request, exc: RequestValidationError):
    field_errors: dict[str, str] = {}
    for err in exc.errors():
        field, message = _format_validation_error(err)
        if field not in field_errors:
            field_errors[field] = message

    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        content={
            "detail": "Проверьте корректность заполнения полей.",
            "errors": field_errors,
        },
    )


@app.get("/api/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/auth/check-availability", response_model=AvailabilityResponse)
def check_availability(
    username: Optional[str] = Query(default=None, min_length=1, max_length=64),
    email: Optional[str] = Query(default=None, min_length=1, max_length=254),
) -> AvailabilityResponse:
    if bool(username) == bool(email):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Укажите ровно одно поле: username или email.",
        )

    with get_connection(DATABASE_PATH) as conn:
        if username is not None:
            normalized = username.strip().lower()
            row = conn.execute(
                "SELECT 1 FROM users WHERE username_lower = ?",
                (normalized,),
            ).fetchone()
            available = row is None
            return AvailabilityResponse(
                field="username",
                available=available,
                message=(
                    "Имя пользователя свободно."
                    if available
                    else "Это имя пользователя уже занято."
                ),
            )

        assert email is not None
        normalized_email = email.strip().lower()
        row = conn.execute(
            "SELECT 1 FROM users WHERE email_lower = ?",
            (normalized_email,),
        ).fetchone()
        available = row is None
        return AvailabilityResponse(
            field="email",
            available=available,
            message=(
                "Email свободен."
                if available
                else "Этот email уже зарегистрирован."
            ),
        )


@app.post(
    "/api/auth/register",
    response_model=RegisterResponse,
    status_code=status.HTTP_201_CREATED,
)
def register_user(payload: RegisterRequest) -> RegisterResponse | JSONResponse:
    username_clean = payload.username.strip()
    username_lower = username_clean.lower()
    email_clean = str(payload.email).strip()
    email_lower = email_clean.lower()

    with get_connection(DATABASE_PATH) as conn:
        conflict_errors: dict[str, str] = {}

        existing_username = conn.execute(
            "SELECT 1 FROM users WHERE username_lower = ?",
            (username_lower,),
        ).fetchone()
        if existing_username is not None:
            conflict_errors["username"] = "Это имя пользователя уже занято."

        existing_email = conn.execute(
            "SELECT 1 FROM users WHERE email_lower = ?",
            (email_lower,),
        ).fetchone()
        if existing_email is not None:
            conflict_errors["email"] = "Этот email уже зарегистрирован."

        if conflict_errors:
            return JSONResponse(
                status_code=status.HTTP_409_CONFLICT,
                content={
                    "detail": "Пользователь с такими данными уже существует.",
                    "errors": conflict_errors,
                },
            )

        password_hash = hash_password(payload.password)

        try:
            cursor = conn.execute(
                """
                INSERT INTO users (username, username_lower, email, email_lower, password_hash)
                VALUES (?, ?, ?, ?, ?)
                """,
                (username_clean, username_lower, email_clean, email_lower, password_hash),
            )
            conn.commit()
            user_row = conn.execute(
                "SELECT id, username, email, created_at FROM users WHERE id = ?",
                (cursor.lastrowid,),
            ).fetchone()
        except sqlite3.IntegrityError:
            return JSONResponse(
                status_code=status.HTTP_409_CONFLICT,
                content={
                    "detail": "Пользователь с такими данными уже существует.",
                    "errors": {
                        "username": "Проверьте уникальность имени пользователя или email."
                    },
                },
            )

    return RegisterResponse(
        id=user_row["id"],
        username=user_row["username"],
        email=user_row["email"],
        created_at=user_row["created_at"],
        message="Аккаунт успешно создан! Добро пожаловать.",
    )


@app.post("/api/auth/login", response_model=LoginResponse)
def login_user(payload: LoginRequest) -> LoginResponse | JSONResponse:
    identifier_lower = payload.identifier.strip().lower()

    with get_connection(DATABASE_PATH) as conn:
        user_row = conn.execute(
            """
            SELECT id, username, email, password_hash, created_at
            FROM users
            WHERE username_lower = ? OR email_lower = ?
            """,
            (identifier_lower, identifier_lower),
        ).fetchone()

    if user_row is None or not verify_password(payload.password, user_row["password_hash"]):
        return JSONResponse(
            status_code=status.HTTP_401_UNAUTHORIZED,
            content={"detail": "Неверный логин или пароль."},
        )

    return LoginResponse(
        id=user_row["id"],
        username=user_row["username"],
        email=user_row["email"],
        created_at=user_row["created_at"],
        message="Вы успешно вошли в аккаунт.",
    )


if FRONTEND_DIR.exists():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")
