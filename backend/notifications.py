import psycopg
from fastapi import APIRouter, Depends

from auth import get_current_user
from database import get_db


router = APIRouter(prefix="/api/notifications", tags=["notifications"])

# Уведомления создаёт только сервер (например, при добавлении в корзину),
# поэтому POST-маршрута для создания здесь больше нет.


@router.get("")
def get_notifications(
    user: dict = Depends(get_current_user),
    connection: psycopg.Connection = Depends(get_db),
):
    rows = connection.execute(
        """
        SELECT id, text, created_at, is_read
        FROM notifications
        WHERE user_id = %s
        ORDER BY id DESC
        LIMIT 50
        """,
        (user["id"],),
    ).fetchall()
    connection.commit()
    return rows


@router.post("/read-all")
def mark_notifications_read(
    user: dict = Depends(get_current_user),
    connection: psycopg.Connection = Depends(get_db),
):
    connection.execute(
        """
        UPDATE notifications
        SET is_read = TRUE
        WHERE user_id = %s AND is_read = FALSE
        """,
        (user["id"],),
    )
    connection.commit()
    return {"status": "ok"}
