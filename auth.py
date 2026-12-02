import os
from datetime import datetime, timedelta, timezone

import jwt
import psycopg
from dotenv import load_dotenv
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt.exceptions import InvalidTokenError
from pydantic import BaseModel, Field
from pwdlib import PasswordHash

from database import get_db


load_dotenv()

router = APIRouter(prefix="/api/auth", tags=["auth"])

password_hasher = PasswordHash.recommended()
bearer_scheme = HTTPBearer(auto_error=False)

SECRET_KEY = os.getenv("GAMEUP_SECRET_KEY")

if not SECRET_KEY:
    raise RuntimeError(
        "Не найден GAMEUP_SECRET_KEY. Проверь файл .env рядом с index.py"
    )

ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24


class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=30)
    email: str = Field(
        min_length=5,
        max_length=254,
        pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$",
    )
    password: str = Field(min_length=8, max_length=128)


class UserLogin(BaseModel):
    username: str = Field(min_length=3, max_length=30)
    password: str = Field(min_length=8, max_length=128)


def find_user(connection: psycopg.Connection, username: str):
    username = username.strip().lower()

    return connection.execute(
        """
        SELECT id, username, email, hashed_password
        FROM users
        WHERE username = %s
        """,
        (username,),
    ).fetchone()


def create_access_token(username: str) -> str:
    expires_at = datetime.now(timezone.utc) + timedelta(
        minutes=ACCESS_TOKEN_EXPIRE_MINUTES
    )

    return jwt.encode(
        {"sub": username, "exp": expires_at},
        SECRET_KEY,
        algorithm=ALGORITHM,
    )


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(
    data: UserCreate,
    connection: psycopg.Connection = Depends(get_db),
):
    username = data.username.strip().lower()
    email = data.email.strip().lower()

    existing_user = connection.execute(
        """
        SELECT username, email
        FROM users
        WHERE username = %s OR email = %s
        """,
        (username, email),
    ).fetchone()

    if existing_user:
        if existing_user["username"] == username:
            detail = "Это имя пользователя уже занято"
        else:
            detail = "Этот email уже зарегистрирован"

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=detail,
        )

    hashed_password = password_hasher.hash(data.password)

    try:
        connection.execute(
            """
            INSERT INTO users (username, email, hashed_password)
            VALUES (%s, %s, %s)
            """,
            (username, email, hashed_password),
        )
        connection.commit()

    except psycopg.errors.UniqueViolation:
        connection.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Имя пользователя или email уже зарегистрированы",
        )

    return {
        "message": "Аккаунт создан",
        "user": {
            "username": username,
            "email": email,
        },
    }


@router.post("/login")
def login(
    data: UserLogin,
    connection: psycopg.Connection = Depends(get_db),
):
    user = find_user(connection, data.username)
    connection.commit()

    if user is None or not password_hasher.verify(
        data.password,
        user["hashed_password"],
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Неправильное имя пользователя или пароль",
        )

    token = create_access_token(user["username"])

    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "username": user["username"],
            "email": user["email"],
        },
    }


@router.get("/me")
def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    connection: psycopg.Connection = Depends(get_db),
):
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Нужен вход в аккаунт",
        headers={"WWW-Authenticate": "Bearer"},
    )

    if credentials is None:
        raise unauthorized

    try:
        payload = jwt.decode(
            credentials.credentials,
            SECRET_KEY,
            algorithms=[ALGORITHM],
        )
        username = payload.get("sub")

        if not username:
            raise unauthorized

    except InvalidTokenError:
        raise unauthorized

    user = find_user(connection, username)
    connection.commit()

    if user is None:
        raise unauthorized

    return {
        "username": user["username"],
        "email": user["email"],
    }