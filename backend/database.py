import os

import psycopg
from dotenv import load_dotenv
from psycopg.rows import dict_row


load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    raise RuntimeError(
        "Не найдена DATABASE_URL. Проверь файл .env рядом с index.py"
    )


def get_db():
    connection = psycopg.connect(
        DATABASE_URL,
        row_factory=dict_row,
    )

    try:
        yield connection
    finally:
        connection.close()


SCHEMA_STATEMENTS = (
    """
    CREATE TABLE IF NOT EXISTS users (
        id BIGSERIAL PRIMARY KEY,
        username VARCHAR(30) NOT NULL UNIQUE,
        email VARCHAR(254) NOT NULL UNIQUE,
        hashed_password VARCHAR(255) NOT NULL,
        is_admin BOOLEAN NOT NULL DEFAULT FALSE
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS games (
        id BIGSERIAL PRIMARY KEY,
        name VARCHAR(200) NOT NULL,
        genre VARCHAR(100) NOT NULL,
        release_year INTEGER NOT NULL,
        platform VARCHAR(100) NOT NULL DEFAULT 'PC',
        image_url TEXT,
        category VARCHAR(30) NOT NULL DEFAULT 'games',
        subcategory VARCHAR(50),
        price NUMERIC(10, 2) NOT NULL DEFAULT 0,
        currency VARCHAR(3) NOT NULL DEFAULT 'KZT'
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS cart_items (
        id BIGSERIAL PRIMARY KEY,
        user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        game_id BIGINT NOT NULL REFERENCES games(id) ON DELETE CASCADE,
        quantity INTEGER NOT NULL DEFAULT 1 CHECK (quantity > 0),
        UNIQUE (user_id, game_id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS notifications (
        id BIGSERIAL PRIMARY KEY,
        user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        text TEXT NOT NULL,
        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        is_read BOOLEAN NOT NULL DEFAULT FALSE
    )
    """,
    # --- Дополнения для уже существующих баз (старые таблицы без новых колонок) ---
    "ALTER TABLE users ADD COLUMN IF NOT EXISTS is_admin BOOLEAN NOT NULL DEFAULT FALSE",
    "ALTER TABLE games ADD COLUMN IF NOT EXISTS category VARCHAR(30) NOT NULL DEFAULT 'games'",
    "ALTER TABLE games ADD COLUMN IF NOT EXISTS subcategory VARCHAR(50)",
    "ALTER TABLE games ADD COLUMN IF NOT EXISTS price NUMERIC(10, 2) NOT NULL DEFAULT 0",
    "ALTER TABLE games ADD COLUMN IF NOT EXISTS currency VARCHAR(3) NOT NULL DEFAULT 'KZT'",
    # --- Индексы ---
    "CREATE INDEX IF NOT EXISTS idx_notifications_user ON notifications (user_id, id DESC)",
    "CREATE INDEX IF NOT EXISTS idx_games_category ON games (category)",
)


def init_db():
    with psycopg.connect(DATABASE_URL) as connection:
        for statement in SCHEMA_STATEMENTS:
            connection.execute(statement)
