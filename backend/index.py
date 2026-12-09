from decimal import Decimal

from fastapi import Depends, FastAPI, status
from fastapi.middleware.cors import CORSMiddleware
from psycopg import Connection
from pydantic import BaseModel, Field, field_validator

from auth import require_admin, router as auth_router
from cart import router as cart_router
from database import get_db, init_db
from notifications import router as notifications_router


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
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

init_db()

app.include_router(auth_router)
app.include_router(cart_router)
app.include_router(notifications_router)


class GameCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=150)
    genre: str = Field(..., min_length=1, max_length=80)
    release_year: int = Field(..., ge=1950, le=2100)
    platform: str = Field(default="PC", max_length=50)
    image_url: str | None = Field(default=None, max_length=2000)

    category: str = Field(
        default="games",
        pattern=r"^(games|gift-cards|subscriptions|marketplace)$",
    )
    subcategory: str | None = Field(default=None, max_length=50)
    price: Decimal = Field(gt=0, max_digits=10, decimal_places=2)
    # Код валюты: ровно 3 заглавные латинские буквы (KZT, USD, ...)
    currency: str = Field(default="KZT", pattern=r"^[A-Z]{3}$")

    @field_validator("image_url")
    @classmethod
    def check_image_url(cls, value: str | None):
        if value is None:
            return None
        value = value.strip()
        if not value:
            return None
        if value.lower().startswith(("javascript:", "data:", "vbscript:")):
            raise ValueError("Недопустимая ссылка на изображение")
        return value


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
        SELECT id, name, genre, release_year, platform, image_url,
               category, subcategory, price, currency
        FROM games
        ORDER BY id
        """
    )
    return result.fetchall()


@app.post(
    "/api/games",
    status_code=status.HTTP_201_CREATED,
    summary="Create Game (admin only)",
)
def create_game(
    game: GameCreate,
    _admin: dict = Depends(require_admin),
    connection: Connection = Depends(get_db),
):
    row = connection.execute(
        """
        INSERT INTO games
            (name, genre, release_year, platform, image_url,
             category, subcategory, price, currency)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        RETURNING id, name, genre, release_year, platform, image_url,
                  category, subcategory, price, currency
        """,
        (
            game.name,
            game.genre,
            game.release_year,
            game.platform,
            game.image_url,
            game.category,
            game.subcategory,
            game.price,
            game.currency,
        ),
    ).fetchone()

    connection.commit()
    return row
