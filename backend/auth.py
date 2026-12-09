import os
from datetime import datetime, timedelta, timezone

import jwt
import psycopg
from dotenv import load_dotenv
from fastapi import APIRouter, Cookie, Depends, HTTPException, Response, status
from jwt.exceptions import InvalidTokenError
from pwdlib import PasswordHash
from pydantic import BaseModel, Field

from database import get_db


load_dotenv()

router = APIRouter(prefix="/api/auth", tags=["auth"])

password_hasher = PasswordHash.recommended()
# Фиктивный хеш: нужен, чтобы проверка пароля занимала одинаковое время,
# даже если пользователя с таким логином не существует.
DUMMY_HASH = password_hasher.hash("gameup-dummy-password")

SECRET_KEY = os.getenv("GAMEUP_SECRET_KEY")

if not SECRET_KEY:
    raise RuntimeError(
        "Не найден GAMEUP_SECRET_KEY. Проверь файл .env рядом с index.py"
    )

ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24
SESSION_COOKIE_NAME = "gameup_session"

# На продакшене (HTTPS) добавь в .env: GAMEUP_COOKIE_SECURE=true
COOKIE_SECURE = os.getenv("GAMEUP_COOKIE_SECURE", "false").lower() == "true"

# Любой нормальный email: что-то@что-то.домен
EMAIL_PATTERN = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
# В имени пользователя нельзя "@" и пробелы, чтобы оно не путалось с email
USERNAME_PATTERN = r"^[^@\s]+$"


class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=30, pattern=USERNAME_PATTERN)
    email: str = Field(min_length=5, max_length=254, pattern=EMAIL_PATTERN)
    password: str = Field(min_length=8, max_length=128)


class UserLogin(BaseModel):
    # Сюда можно передать и имя пользователя, и email
    username: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=128)


def find_user(connection: psycopg.Connection, username: str):
    username = username.strip().lower()

    return connection.execute(
        """
        SELECT id, username, email, hashed_password, is_admin
        FROM users
        WHERE username = %s
        """,
        (username,),
    ).fetchone()


def find_user_by_login(connection: psycopg.Connection, login: str):
    login = login.strip().lower()

    return connection.execute(
        """
        SELECT id, username, email, hashed_password, is_admin
        FROM users
        WHERE username = %s OR email = %s
        ORDER BY (username = %s) DESC
        LIMIT 1
        """,
        (login, login, login),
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


def public_user(user: dict) -> dict:
    return {
        "id": user["id"],
        "username": user["username"],
        "email": user["email"],
        "is_admin": user["is_admin"],
    }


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
        "user": {"username": username, "email": email},
    }


@router.post("/login")
def login(
    data: UserLogin,
    response: Response,
    connection: psycopg.Connection = Depends(get_db),
):
    user = find_user_by_login(connection, data.username)
    connection.commit()

    # Проверяем пароль всегда (даже для несуществующего пользователя),
    # чтобы по времени ответа нельзя было угадать, есть ли такой логин.
    hashed = user["hashed_password"] if user else DUMMY_HASH
    password_ok = password_hasher.verify(data.password, hashed)

    if user is None or not password_ok:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Неправильный логин или пароль",
        )

    token = create_access_token(user["username"])

    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite="lax",
        max_age=ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        path="/",
    )

    return {"user": public_user(user)}


@router.get("/me")
def get_current_user(
    token: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    connection: psycopg.Connection = Depends(get_db),
):
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Нужен вход в аккаунт",
    )

    if not token:
        raise unauthorized

    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username = payload.get("sub")

        if not username:
            raise unauthorized

    except InvalidTokenError:
        raise unauthorized

    user = find_user(connection, username)

    if user is None:
        raise unauthorized

    return public_user(user)


def require_admin(user: dict = Depends(get_current_user)):
    """Зависимость для маршрутов, доступных только администратору."""
    if not user.get("is_admin"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Недостаточно прав",
        )
    return user


@router.post("/logout")
def logout(response: Response):
    response.delete_cookie(
        key=SESSION_COOKIE_NAME,
        path="/",
        samesite="lax",
    )
    return {"message": "Вы вышли из аккаунта"}
