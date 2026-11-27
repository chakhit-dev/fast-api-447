import os
from typing import Optional
import pymysql
from pymysql.cursors import DictCursor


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


def insert_confirmed_slip(data: dict) -> Optional[int]:
    """บันทึกลง MariaDB เฉพาะตอนที่ผู้ใช้กดปุ่ม 'ยืนยัน' เท่านั้น"""
    sql = """
        INSERT IGNORE INTO slip_transactions (
            user_id, message_id, receiver_name, amount,
            transaction_date, transaction_time, category, description, raw_ocr_text
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
    """
    values = (
        data["user_id"],
        data.get("message_id"),
        data.get("receiver_name"),
        data["amount"],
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