import time
import uuid
from typing import Optional

# เก็บข้อมูลชั่วคราวใน RAM: { user_id: {"draft_id": ..., "expires_at": ..., "data": ...} }
# (หากรันหลาย Worker หรือมี Redis อยู่แล้ว สามารถเปลี่ยนมาใช้ Redis SETEX แทนได้เลยครับ)
_DRAFT_STORE: dict[str, dict] = {}
DRAFT_TTL_SECONDS = 1800  # หมดอายุใน 30 นาที


def save_draft(user_id: str, slip_data: dict, message_id: str, raw_ocr_text: str) -> str:
    """เก็บข้อมูลหลังอ่าน OCR ไว้ใน RAM (ยังไม่ลง DB) และคืนค่า draft_id"""
    draft_id = uuid.uuid4().hex[:12]
    _DRAFT_STORE[user_id] = {
        "draft_id": draft_id,
        "expires_at": time.time() + DRAFT_TTL_SECONDS,
        "awaiting_description": False,
        "data": {
            "user_id": user_id,
            "message_id": message_id,
            "receiver_name": slip_data.get("receiver_name"),
            "amount": slip_data.get("amount"),
            "transaction_date": slip_data.get("transaction_date"),
            "transaction_time": slip_data.get("transaction_time"),
            "category": None,
            "description": None,
            "raw_ocr_text": raw_ocr_text,
        },
    }
    return draft_id


def get_draft(user_id: str, draft_id: Optional[str] = None) -> Optional[dict]:
    """ดึงข้อมูล Draft ปัจจุบันของผู้ใช้ (เช็กหมดอายุและเช็ก draft_id ให้ตรงกับปุ่มที่กด)"""
    record = _DRAFT_STORE.get(user_id)
    if not record:
        return None
    if time.time() > record["expires_at"]:
        _DRAFT_STORE.pop(user_id, None)
        return None
    if draft_id and record["draft_id"] != draft_id:
        return None
    return record


def update_draft_category(user_id: str, draft_id: str, category: str) -> Optional[dict]:
    record = get_draft(user_id, draft_id)
    if not record:
        return None
    record["data"]["category"] = category
    # หากเลือก "อื่น ๆ" ให้เปิดสถานะรอรับข้อความรายละเอียดเพิ่มเติม
    record["awaiting_description"] = (category == "อื่น ๆ")
    return record


def update_draft_description(user_id: str, description: str) -> Optional[dict]:
    record = get_draft(user_id)
    if not record or not record.get("awaiting_description"):
        return None
    record["data"]["description"] = description
    record["awaiting_description"] = False
    return record


def pop_draft(user_id: str, draft_id: str) -> Optional[dict]:
    """ดึงข้อมูลออกพร้อมลบทิ้งจาก RAM (ใช้ตอนกด 'ยืนยัน' หรือ 'ยกเลิก')"""
    record = get_draft(user_id, draft_id)
    if not record:
        return None
    _DRAFT_STORE.pop(user_id, None)
    return record["data"]