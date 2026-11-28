import os
import json
import requests
import urllib.parse

import time
import uuid
from decimal import Decimal, InvalidOperation
from datetime import datetime

from dotenv import load_dotenv
from fastapi import FastAPI, Request, HTTPException
from starlette.concurrency import run_in_threadpool

from fast_api_447.services.ocr_service import read_image
from fast_api_447.services.slip_extractor import extract_slip
from fast_api_447.services.db import insert_transaction, getSummeryCatetogy, getTodayExpense, update_transaction, delete_transaction
from fastapi import Body, HTTPException

load_dotenv()

CHANNEL_ACCESS_TOKEN = os.getenv("LINE_CHANNEL_ACCESS_TOKEN")

if not CHANNEL_ACCESS_TOKEN:
    raise RuntimeError("LINE_CHANNEL_ACCESS_TOKEN not found")

from fast_api_447.services.flex_messages import (
    build_category_flex_message,
    build_summary_flex_message,
    reply_line_message,
    build_income_summary_flex,
    build_today_expense_flex,
)

from fast_api_447.services.user_state import (
    create_user_state,
    get_user_state,
    update_user_state,
    clear_user_state,
)

app = FastAPI()


# DOWNLOAD IMAGE FROM LINE
def download_line_image(message_id: str):
    url = f"https://api-data.line.me/v2/bot/message/{message_id}/content"
    response = requests.get(
        url,
        headers={"Authorization": f"Bearer {CHANNEL_ACCESS_TOKEN}"},
        timeout=30,
    )
    response.raise_for_status()
    return response.content


# IMAGE HANDLER
async def handle_image(event):
    message_id = event["message"]["id"]
    print("Downloading image:", message_id, flush=True)

    image_bytes = await run_in_threadpool(download_line_image, message_id)
    print("Image downloaded:", len(image_bytes), "bytes", flush=True)

    result = await run_in_threadpool(read_image, image_bytes)
    text = result["text"]

    print("\n========== OCR RESULT ==========")
    print(text)
    print("================================", flush=True)

    return text


@app.get("/")
def read_root():
    return {"Hello": "World"}

@app.post("/user/{user_id}")
def get_user(user_id: str):
    data = getSummeryCatetogy(user_id)
    return data

@app.patch("/update_transaction/{user_id}/{transaction_id}")
def update_user_transaction(
    user_id: str,
    transaction_id: int,
    data: dict = Body(...)
):
    allowed_fields = {
        "receiver_name",
        "amount",
        "category",
        "description",
        "transaction_date",
        "transaction_time",
    }

    # ตรวจสอบ Field ที่ส่งมา
    if not data:
        raise HTTPException(400, "ไม่มีข้อมูลที่ต้องการแก้ไข")

    invalid_fields = set(data.keys()) - allowed_fields

    if invalid_fields:
        raise HTTPException(
            400,
            f"ไม่อนุญาตให้แก้ไข Field: {invalid_fields}"
        )

    if any(value is None for value in data.values()):
        raise HTTPException(400, "ห้ามส่งค่า null")

    success = update_transaction(
        user_id,
        transaction_id,
        data
    )

    if not success:
        raise HTTPException(404, "ไม่พบรายการนี้")

    return {
        "status": "success",
        "message": "แก้ไขรายการเรียบร้อยแล้ว",
        "transaction_id": transaction_id
    }

@app.delete("/delete_transaction/{user_id}/{transaction_id}")
def delete_user_transaction(
    user_id: str,
    transaction_id: int
):
    success = delete_transaction(
        user_id,
        transaction_id
    )

    if not success:
        raise HTTPException(
            status_code=404,
            detail="ไม่พบรายการนี้"
        )

    return {
        "status": "success",
        "message": "ลบรายการเรียบร้อยแล้ว",
        "transaction_id": transaction_id
    }

# LINE WEBHOOK
@app.post("/webhook")
async def line_webhook(request: Request):
    print("\n========== WEBHOOK RECEIVED ==========", flush=True)
    data = await request.json()
    events = data.get("events", [])
    print(f"TOTAL EVENTS: {len(events)}", flush=True)

    for event in events:
        event_type = event.get("type")
        reply_token = event.get("replyToken")
        user_id = event.get("source", {}).get("userId")

        print("EVENT TYPE:", event_type, flush=True)

        if event_type == "message":
            msg = event.get("message", {})
            msg_type = msg.get("type")
            message_id = msg.get("id")
            state = get_user_state(user_id)

            print("MESSAGE TYPE:", msg_type, flush=True)

            if msg_type == "text":
                text = msg.get("text", "").strip()
                print("TEXT:", text, flush=True)

                # 1. เริ่ม Flow เพิ่มรายรับ (Manual)
                if text == "เพิ่มรายรับ":
                    create_user_state(
                        user_id=user_id,
                        source="manual",
                        step="waiting_amount",
                        data={
                            "user_id": user_id,
                            "message_id": None,
                            "receiver_name": None,
                            "amount": None,
                            "type": "income",
                            "transaction_date": datetime.now().date(),
                            "transaction_time": datetime.now().time().replace(microsecond=0),
                            "category": "รายรับ",
                            "description": None,
                            "raw_ocr_text": None,
                        },
                    )

                    if reply_token:
                        await run_in_threadpool(
                            reply_line_message,
                            reply_token,
                            [{"type": "text", "text": "พิมพ์จำนวนเงิน:"}],
                        )

                # 2. รับจำนวนเงิน + เก็บ message_id (Manual)
                elif state and state["source"] == "manual" and state["step"] == "waiting_amount":
                    try:
                        amount = Decimal(text.replace(",", ""))
                        if not amount.is_finite() or amount <= 0:
                            raise ValueError()
                    except (InvalidOperation, ValueError):
                        reply = "กรุณาพิมพ์จำนวนเงินให้ถูกต้อง เช่น 1500 หรือ 1,500.50"
                    else:
                        update_user_state(
                            user_id=user_id,
                            state_id=state["state_id"],
                            updates={
                                "amount": amount,
                                "message_id": message_id,
                            },
                            step="waiting_receiver",
                        )
                        reply = "กรุณาพิมพ์แหล่งที่มา / ชื่อผู้โอน หรือพิมพ์ - เพื่อข้าม"

                    if reply_token:
                        await run_in_threadpool(
                            reply_line_message,
                            reply_token,
                            [{"type": "text", "text": reply}],
                        )

                # 3. รับแหล่งที่มา / ผู้โอน -> เก็บลง receiver_name (Manual)
                elif state and state["source"] == "manual" and state["step"] == "waiting_receiver":
                    receiver_name = None if text == "-" else text
                    update_user_state(
                        user_id=user_id,
                        state_id=state["state_id"],
                        updates={"receiver_name": receiver_name},
                        step="waiting_description",
                    )

                    if reply_token:
                        await run_in_threadpool(
                            reply_line_message,
                            reply_token,
                            [{"type": "text", "text": "กรุณาพิมพ์รายละเอียดรายรับ หรือพิมพ์ - เพื่อข้าม"}],
                        )

                # 4. รับรายละเอียดรายรับ (Manual)
                elif state and state["source"] == "manual" and state["step"] == "waiting_description":
                    description = None if text == "-" else text
                    updated_state = update_user_state(
                        user_id=user_id,
                        state_id=state["state_id"],
                        updates={"description": description},
                        step="waiting_confirm",
                    )

                    flex = build_income_summary_flex(
                        state_id=updated_state["state_id"],
                        data=updated_state["data"],
                    )

                    if reply_token:
                        await run_in_threadpool(
                            reply_line_message,
                            reply_token,
                            [flex],
                        )

                # 5. รับรายละเอียดเพิ่มเติมกรณีเลือกหมวดหมู่ "อื่น ๆ" (OCR)
                elif state and state["source"] == "ocr" and state["step"] == "waiting_other_description":
                    updated_state = update_user_state(
                        user_id=user_id,
                        state_id=state["state_id"],
                        updates={"description": text},
                        step="waiting_confirm",
                    )

                    summary_flex = build_summary_flex_message(
                        state_id=updated_state["state_id"],
                        data=updated_state["data"],
                    )

                    if reply_token:
                        await run_in_threadpool(
                            reply_line_message,
                            reply_token,
                            [summary_flex],
                        )

                elif text == "สรุปรายการใช้จ่าย":
                    try:
                        data = await run_in_threadpool(
                            getTodayExpense,
                            user_id
                        )

                        print("TODAY EXPENSE DATA:", data, flush=True)

                        flex_msg = build_today_expense_flex(data)

                        await run_in_threadpool(
                            reply_line_message,
                            reply_token,
                            [flex_msg]
                        )

                    except Exception as e:
                        print("TODAY EXPENSE ERROR:", repr(e), flush=True)

            # IMAGE (OCR)
            elif msg_type == "image":
                try:
                    ocr_text = await handle_image(event)
                    slip_data = extract_slip(ocr_text)
                    print("OCR COMPLETED:", ocr_text, flush=True)

                    if slip_data.get("amount") is None:
                        if reply_token:
                            await run_in_threadpool(
                                reply_line_message,
                                reply_token,
                                [{"type": "text", "text": "ไม่สามารถอ่านยอดเงินจากสลิปได้ กรุณาส่งภาพที่ชัดเจนอีกครั้ง"}],
                            )
                        continue

                    state_data = {
                        **slip_data,
                        "user_id": user_id,
                        "message_id": message_id,
                        "type": slip_data.get("type", "expense"),
                        "category": None,
                        "description": slip_data.get("description"),
                        "raw_ocr_text": ocr_text,
                    }

                    new_state = create_user_state(
                        user_id=user_id,
                        source="ocr",
                        step="waiting_category",
                        data=state_data,
                    )

                    if reply_token:
                        category_flex = build_category_flex_message(
                            state_id=new_state["state_id"],
                            slip_data=new_state["data"],
                        )
                        await run_in_threadpool(reply_line_message, reply_token, [category_flex])

                except Exception as e:
                    print("OCR ERROR:", repr(e), flush=True)

        elif event_type == "follow":
            print("มีลูกค้าเพิ่มเพื่อน", flush=True)

        elif event_type == "unfollow":
            print("ลูกค้าบล็อก OA", flush=True)

        elif event_type == "postback":
            raw_data = event.get("postback", {}).get("data", "")
            print("POSTBACK:", raw_data, flush=True)

            params = urllib.parse.parse_qs(raw_data)
            action = params.get("action", [None])[0]
            state_id = params.get("state_id", [None])[0]

            # 1. กดเลือกหมวดหมู่
            if action == "set_category" and state_id:
                category = params.get("category", [""])[0]
                next_step = "waiting_other_description" if category == "อื่น ๆ" else "waiting_confirm"

                record = update_user_state(
                    user_id=user_id,
                    state_id=state_id,
                    updates={"category": category},
                    step=next_step,
                )

                if not record:
                    if reply_token:
                        await run_in_threadpool(
                            reply_line_message,
                            reply_token,
                            [{"type": "text", "text": "รายการนี้หมดอายุแล้ว กรุณาส่งรูปสลิปใหม่อีกครั้ง"}],
                        )
                    continue

                if category == "อื่น ๆ":
                    if reply_token:
                        await run_in_threadpool(
                            reply_line_message,
                            reply_token,
                            [{"type": "text", "text": "กรุณาพิมพ์รายละเอียดเพิ่มเติมสำหรับรายการนี้:"}],
                        )
                else:
                    summary_flex = build_summary_flex_message(
                        state_id=record["state_id"],
                        data=record["data"],
                    )
                    if reply_token:
                        await run_in_threadpool(reply_line_message, reply_token, [summary_flex])

            # 2. กดปุ่ม "ยืนยัน" -> บันทึกลง MariaDB และเคลียร์ State
            elif action == "confirm" and state_id:
                record = get_user_state(user_id)
                if not record or record.get("state_id") != state_id:
                    if reply_token:
                        await run_in_threadpool(
                            reply_line_message,
                            reply_token,
                            [{"type": "text", "text": "รายการนี้ถูกบันทึกไปแล้วหรือหมดอายุครับ"}],
                        )
                    continue

                final_data = record["data"]
                clear_user_state(user_id, state_id=state_id)

                inserted_id = await run_in_threadpool(insert_transaction, final_data)
                print(f"INSERTED TO MARIADB ID: {inserted_id}", flush=True)

                if reply_token:
                    msg_success = (
                        "✅ บันทึกรายการรายรับเรียบร้อยแล้ว"
                        if record.get("source") == "manual"
                        else "✅ บันทึกรายการรายจ่ายเรียบร้อยแล้ว"
                    )
                    await run_in_threadpool(
                        reply_line_message,
                        reply_token,
                        [{"type": "text", "text": msg_success}],
                    )

            # 4. กดปุ่ม "ยกเลิก" -> ลบ State ออกจาก RAM
            elif action == "cancel" and state_id:
                clear_user_state(user_id, state_id=state_id)
                if reply_token:
                    await run_in_threadpool(
                        reply_line_message,
                        reply_token,
                        [{"type": "text", "text": "❌ ยกเลิกรายการเรียบร้อยแล้ว"}],
                    )

        elif event_type == "unsend":
            print("UNSEND:", event.get("unsend"), flush=True)

    return {"status": "ok"}