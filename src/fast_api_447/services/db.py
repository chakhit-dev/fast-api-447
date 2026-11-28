import os
from typing import Optional
import pymysql
from pymysql.cursors import DictCursor
from datetime import datetime, date, timedelta

print("DB_HOST:", os.getenv("DB_HOST"))
print("DB_PORT:", os.getenv("DB_PORT"))
print("DB_USER:", os.getenv("DB_USER"))
print("DB_NAME:", repr(os.getenv("DB_NAME")))


def get_db_connection():
    return pymysql.connect(
        host=os.getenv("DB_HOST", ""),
        port=int(os.getenv("DB_PORT", "")),
        user=os.getenv("DB_USER", ""),
        password=os.getenv("DB_PASSWORD", ""),
        database=os.getenv("DB_NAME", ""),
        charset="utf8mb4",
        cursorclass=DictCursor,
        autocommit=False,
    )


def insert_transaction(data: dict) -> Optional[int]:
    """บันทึกรายการรายรับและรายจ่ายลง MariaDB"""
    sql = """
        INSERT IGNORE INTO slip_transactions (
            user_id, message_id, receiver_name, amount, type,
            transaction_date, transaction_time, category, description, raw_ocr_text
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
    """
    values = (
        data["user_id"],
        data.get("message_id"),
        data.get("receiver_name"),
        data["amount"],
        data.get("type", "expense"),
        data.get("transaction_date"),
        data.get("transaction_time"),
        data.get("category"),
        data.get("description"),
        data.get("raw_ocr_text"),
    )

    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            affected = cursor.execute(sql, values)
            conn.commit()
            return cursor.lastrowid if affected > 0 else None
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

def getSummeryCatetogy(user_id: str):
    sql = """
        SELECT receiver_name, category, type, amount, transaction_date, transaction_time
        FROM slip_transactions
        WHERE user_id = %s
        ORDER BY transaction_date DESC, transaction_time DESC
    """

    conn = get_db_connection()

    try:
        with conn.cursor() as cursor:
            cursor.execute(sql, (user_id,))
            data = cursor.fetchall()

            for row in data:
                row["transaction_time"] = str(row["transaction_time"])

            return data

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()