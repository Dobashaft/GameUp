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


def init_db():
    with psycopg.connect(DATABASE_URL) as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id BIGSERIAL PRIMARY KEY,
                username VARCHAR(30) NOT NULL UNIQUE,
                email VARCHAR(254) NOT NULL UNIQUE,
                hashed_password VARCHAR(255) NOT NULL
            )
            """
        )

        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS games (
                id BIGSERIAL PRIMARY KEY,
                name VARCHAR(200) NOT NULL,
                genre VARCHAR(100) NOT NULL,
                release_year INTEGER NOT NULL,
                platform VARCHAR(100) NOT NULL DEFAULT 'PC',
                image_url TEXT
            )
            """
        )