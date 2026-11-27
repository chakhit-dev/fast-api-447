
import os
import json
import requests
import urllib.parse

from dotenv import load_dotenv
from fastapi import FastAPI, Request, HTTPException
from starlette.concurrency import run_in_threadpool

from fast_api_447.services.ocr_service import read_image
from fast_api_447.services.slip_extractor import extract_slip
from fast_api_447.services.db import insert_confirmed_slip

load_dotenv()

CHANNEL_ACCESS_TOKEN = os.getenv("LINE_CHANNEL_ACCESS_TOKEN")

if not CHANNEL_ACCESS_TOKEN:
    raise RuntimeError("LINE_CHANNEL_ACCESS_TOKEN not found")

from fast_api_447.services.draft_store import (
    save_draft,
    get_draft,
    update_draft_category,
    update_draft_description,
    pop_draft,
)
from fast_api_447.services.flex_messages import (
    build_category_flex_message,
    build_summary_flex_message,
    reply_line_message,
)

app = FastAPI()

# DOWNLOAD IMAGE FROM LINE

def download_line_image(message_id: str):

    url = (
        f"https://api-data.line.me/v2/"
        f"bot/message/{message_id}/content"
    )

    response = requests.get(
        url,
        headers={
            "Authorization": f"Bearer {CHANNEL_ACCESS_TOKEN}"
        },
        timeout=30
    )

    response.raise_for_status()

    return response.content

# IMAGE HANDLER
async def handle_image(event):

    message_id = event["message"]["id"]

    print("Downloading image:", message_id, flush=True)

    # Download image
    image_bytes = await run_in_threadpool(
        download_line_image,
        message_id
    )

    print(
        "Image downloaded:",
        len(image_bytes),
        "bytes",
        flush=True
    )

    # OCR
    result = await run_in_threadpool(
        read_image,
        image_bytes
    )

    text = result["text"]

    print("\n========== OCR RESULT ==========")
    print(text)
    print("================================", flush=True)

    return text

@app.get("/")
def read_root():
    return {"Hello": "World"}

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

            print("MESSAGE TYPE:", msg_type, flush=True)

            # TEXT
            if msg_type == "text":

                text = msg.get("text")

                print("TEXT:", text, flush=True)

            # IMAGE
            elif msg_type == "image":

                try:
                    ocr_text = await handle_image(event)
                    slip_data = extract_slip(ocr_text)
                    print("OCR COMPLETED:", ocr_text, flush=True)

                    filtertext = extract_slip(ocr_text)
                    

                    print('filtertext : ', filtertext)

                    # เช็กว่าอ่านยอดเงินได้หรือไม่
                    if slip_data.get("amount") is None:
                        if reply_token:
                            await run_in_threadpool(
                                reply_line_message,
                                reply_token,
                                [{"type": "text", "text": "ไม่สามารถอ่านยอดเงินจากสลิปได้ กรุณาส่งภาพที่ชัดเจนอีกครั้ง"}],
                            )
                        continue

                    # เก็บลง RAM ชั่วคราว (ยังไม่ INSERT ลง MariaDB)
                    draft_id = save_draft(
                        user_id=user_id,
                        slip_data=slip_data,
                        message_id=message_id,
                        raw_ocr_text=ocr_text,
                    )

                    # ส่งการ์ดเลือกหมวดหมู่กลับไปให้ผู้ใช้
                    if reply_token:
                        category_flex = build_category_flex_message(
                            slip_id=draft_id,
                            slip_data=slip_data,
                        )
                        await run_in_threadpool(reply_line_message, reply_token, [category_flex])

                except Exception as e:

                    print(
                        "OCR ERROR:",
                        repr(e),
                        flush=True
                    )

        elif event_type == "follow":

            print("มีลูกค้าเพิ่มเพื่อน", flush=True)

        elif event_type == "unfollow":

            print("ลูกค้าบล็อก OA", flush=True)

        elif event_type == "postback":

            print("POSTBACK:", event.get("postback"), flush=True)

            raw_data = event.get("postback", {}).get("data", "")
            print("POSTBACK:", raw_data, flush=True)

            params = urllib.parse.parse_qs(raw_data)
            action = params.get("action", [None])[0]
            # รองรับทั้ง key ชื่อ draft_id และ slip_id เผื่อใน build_category_flex_message ใช้ชื่อ slip_id
            draft_id = params.get("draft_id", params.get("slip_id", [None]))[0]

            # 2.1 กดเลือกหมวดหมู่
            if action == "set_category" and draft_id:
                category = params.get("category", [""])[0]
                record = update_draft_category(user_id, draft_id, category)

                if not record:
                    if reply_token:
                        await run_in_threadpool(
                            reply_line_message,
                            reply_token,
                            [{"type": "text", "text": "รายการนี้หมดอายุแล้ว กรุณาส่งรูปสลิปใหม่อีกครั้ง"}],
                        )
                    continue

                # ถ้าเลือก "อื่น ๆ" ให้ถามรายละเอียดเพิ่มเติมก่อน
                if category == "อื่น ๆ":
                    if reply_token:
                        await run_in_threadpool(
                            reply_line_message,
                            reply_token,
                            [{"type": "text", "text": "กรุณาพิมพ์รายละเอียดเพิ่มเติมสำหรับรายการนี้:"}],
                        )
                else:
                    summary_flex = build_summary_flex_message(draft_id=draft_id, data=record["data"])
                    if reply_token:
                        await run_in_threadpool(reply_line_message, reply_token, [summary_flex])

            # 2.2 กดปุ่ม "ยืนยัน" -> บันทึกลง MariaDB จริง
            elif action == "confirm" and draft_id:
                final_data = pop_draft(user_id, draft_id)
                if not final_data:
                    if reply_token:
                        await run_in_threadpool(
                            reply_line_message,
                            reply_token,
                            [{"type": "text", "text": "รายการนี้ถูกบันทึกไปแล้วหรือหมดอายุครับ"}],
                        )
                    continue

                inserted_id = await run_in_threadpool(insert_confirmed_slip, final_data)
                print(f"INSERTED TO MARIADB ID: {inserted_id}", flush=True)

                if reply_token:
                    await run_in_threadpool(
                        reply_line_message,
                        reply_token,
                        [{"type": "text", "text": "✅ บันทึกรายการรายจ่ายเรียบร้อยแล้ว"}],
                    )

            # 2.3 กดปุ่ม "แก้ไข" -> ส่งการ์ดเลือกหมวดหมู่กลับไปใหม่
            elif action == "edit" and draft_id:
                record = get_draft(user_id, draft_id)
                if record and reply_token:
                    category_flex = build_category_flex_message(
                        slip_id=draft_id,
                        slip_data=record["data"],
                    )
                    await run_in_threadpool(reply_line_message, reply_token, [category_flex])

            # 2.4 กดปุ่ม "ยกเลิก" -> ลบออกจาก RAM โดยไม่ลง MariaDB
            elif action == "cancel" and draft_id:
                pop_draft(user_id, draft_id)
                if reply_token:
                    await run_in_threadpool(
                        reply_line_message,
                        reply_token,
                        [{"type": "text", "text": "❌ ยกเลิกรายการเรียบร้อยแล้ว"}],
                    )

        elif event_type == "unsend":

            print("UNSEND:", event.get("unsend"), flush=True)

    return {"status": "ok"}
