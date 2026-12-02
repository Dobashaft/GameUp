from pydantic import BaseModel, Field
from auth import router as auth_router
from database import init_db
from fastapi.middleware.cors import CORSMiddleware

from fastapi import Depends, FastAPI, HTTPException, status
from psycopg import Connection

from database import get_db, init_db


app = FastAPI(
    title="GameUp API",
    description="API for GameUp application",
    version="1.0.0",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5500",
        "http://localhost:5500",
    ],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

init_db()
app.include_router(auth_router)


class GameCreate(BaseModel):
    name: str = Field(
        ...,
        title="Game Name",
        description="The name of the game",
    )
    genre: str = Field(
        ...,
        title="Game Genre",
        description="The genre of the game",
    )
    release_year: int = Field(
        ...,
        title="Release Year",
        description="The year the game was released",
    )
    platform: str = Field(
        default="PC",
        title="Platform",
        description="The platform for the game",
    )
    image_url: str | None = None




@app.get(
    "/api/health",
    status_code=status.HTTP_200_OK,
    summary="Health Check",
    description="Check the health of the API",
)
def health_check():
    return {"status": "healthy"}


@app.get(
    "/api/games",
    status_code=status.HTTP_200_OK,
    summary="Get All Games",
)
def get_games(connection: Connection = Depends(get_db)):
    result = connection.execute(
        """
        SELECT id, name, genre, release_year, platform, image_url
        FROM games
        ORDER BY id
        """
    )
    games = result.fetchall()
    connection.commit()
    return games


@app.post(
    "/api/games",
    status_code=status.HTTP_201_CREATED,
    summary="Create Game",
)
def create_game(
    game: GameCreate,
    connection: Connection = Depends(get_db),
):
    result = connection.execute(
        """
        INSERT INTO games (name, genre, release_year, platform, image_url)
        VALUES (%s, %s, %s, %s, %s)
        RETURNING id, name, genre, release_year, platform, image_url
        """,
        (
            game.name,
            game.genre,
            game.release_year,
            game.platform,
            game.image_url,
        ),
    )
    new_game = result.fetchone()
    connection.commit()
    return new_game