import psycopg
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from auth import get_current_user
from database import get_db


router = APIRouter(prefix="/api/cart", tags=["cart"])

MAX_QUANTITY = 99


class CartItemCreate(BaseModel):
    game_id: int = Field(gt=0)
    quantity: int = Field(default=1, ge=1, le=MAX_QUANTITY)


class CartItemUpdate(BaseModel):
    quantity: int = Field(ge=0, le=MAX_QUANTITY)


@router.get("/items")
def get_cart(
    user: dict = Depends(get_current_user),
    connection: psycopg.Connection = Depends(get_db),
):
    items = connection.execute(
        """
        SELECT
            games.id AS game_id,
            games.name,
            games.genre,
            games.platform,
            games.image_url,
            games.price,
            games.currency,
            cart_items.quantity
        FROM cart_items
        JOIN games ON games.id = cart_items.game_id
        WHERE cart_items.user_id = %s
        ORDER BY cart_items.id
        """,
        (user["id"],),
    ).fetchall()
    connection.commit()
    return items


@router.post("/items", status_code=status.HTTP_201_CREATED)
def add_to_cart(
    data: CartItemCreate,
    user: dict = Depends(get_current_user),
    connection: psycopg.Connection = Depends(get_db),
):
    game = connection.execute(
        "SELECT id, name FROM games WHERE id = %s",
        (data.game_id,),
    ).fetchone()

    if game is None:
        connection.commit()
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Игра не найдена",
        )

    # LEAST(..., 99): количество не может вырасти выше лимита
    item = connection.execute(
        """
        INSERT INTO cart_items (user_id, game_id, quantity)
        VALUES (%s, %s, %s)
        ON CONFLICT (user_id, game_id)
        DO UPDATE SET quantity = LEAST(
            cart_items.quantity + EXCLUDED.quantity,
            %s
        )
        RETURNING game_id, quantity
        """,
        (user["id"], data.game_id, data.quantity, MAX_QUANTITY),
    ).fetchone()

    # Уведомление создаёт сервер, а не браузер
    connection.execute(
        "INSERT INTO notifications (user_id, text) VALUES (%s, %s)",
        (user["id"], f"Добавлено в корзину: {game['name']}"),
    )

    connection.commit()
    return item


@router.delete("/items/{game_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_from_cart(
    game_id: int,
    user: dict = Depends(get_current_user),
    connection: psycopg.Connection = Depends(get_db),
):
    deleted_item = connection.execute(
        """
        DELETE FROM cart_items
        WHERE user_id = %s AND game_id = %s
        RETURNING game_id
        """,
        (user["id"], game_id),
    ).fetchone()
    connection.commit()

    if deleted_item is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Товар не найден в корзине",
        )

    return None


@router.patch("/items/{game_id}")
def update_cart_item_quantity(
    game_id: int,
    data: CartItemUpdate,
    user: dict = Depends(get_current_user),
    connection: psycopg.Connection = Depends(get_db),
):
    if data.quantity == 0:
        deleted = connection.execute(
            """
            DELETE FROM cart_items
            WHERE user_id = %s AND game_id = %s
            RETURNING game_id
            """,
            (user["id"], game_id),
        ).fetchone()
        connection.commit()

        if deleted is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Товар не найден в корзине",
            )
        return {"game_id": game_id, "quantity": 0}

    row = connection.execute(
        """
        UPDATE cart_items
        SET quantity = %s
        WHERE user_id = %s AND game_id = %s
        RETURNING game_id, quantity
        """,
        (data.quantity, user["id"], game_id),
    ).fetchone()
    connection.commit()

    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Товар не найден в корзине",
        )

    return row
