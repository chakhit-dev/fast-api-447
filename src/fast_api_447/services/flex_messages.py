import os
import urllib.parse
import requests
from datetime import datetime, date, timedelta

LINE_CHANNEL_ACCESS_TOKEN = os.getenv("LINE_CHANNEL_ACCESS_TOKEN", "")


def build_category_flex_message(state_id: str, slip_data: dict) -> dict:
    receiver = slip_data.get("receiver_name") or "ไม่ระบุผู้รับ"
    amount = f"{slip_data['amount']:,.2f} ฿" if slip_data.get("amount") is not None else "-"

    tx_date = slip_data.get("transaction_date")
    date_str = f"{tx_date.day:02d}/{tx_date.month:02d}/{tx_date.year + 543}" if tx_date else "-"

    tx_time = slip_data.get("transaction_time")
    time_str = tx_time.strftime("%H:%M") if tx_time else "-"

    def make_category_btn(icon: str, label: str) -> dict:
        postback_data = urllib.parse.urlencode({
            "action": "set_category",
            "state_id": state_id,
            "category": label,
        })
        return {
            "type": "box",
            "layout": "vertical",
            "backgroundColor": "#141414",
            "borderColor": "#2E2E2E",
            "borderWidth": "1px",
            "cornerRadius": "8px",
            "paddingAll": "12px",
            "flex": 1,
            "action": {
                "type": "postback",
                "label": label,
                "data": postback_data,
                "displayText": f"เลือกหมวดหมู่: {label}",
            },
            "contents": [
                {
                    "type": "text",
                    "text": icon,
                    "align": "center",
                    "size": "md",
                },
                {
                    "type": "text",
                    "text": label,
                    "color": "#FFFFFF",
                    "weight": "bold",
                    "size": "sm",
                    "align": "center",
                    "margin": "xs",
                },
            ],
        }

    def make_detail_row(title: str, value: str, value_color: str = "#FFFFFF", is_bold: bool = True) -> dict:
        return {
            "type": "box",
            "layout": "horizontal",
            "margin": "md",
            "contents": [
                {"type": "text", "text": title, "color": "#9E9E9E", "size": "sm", "flex": 2},
                {
                    "type": "text",
                    "text": value,
                    "color": value_color,
                    "size": "sm",
                    "weight": "bold" if is_bold else "regular",
                    "align": "end",
                    "flex": 4,
                    "wrap": True,
                },
            ],
        }

    return {
        "type": "flex",
        "altText": f"ตรวจพบรายการโอนเงิน {amount} ให้ {receiver}",
        "contents": {
            "type": "bubble",
            "size": "mega",
            "styles": {
                "body": {"backgroundColor": "#121212"},
            },
            "body": {
                "type": "box",
                "layout": "vertical",
                "paddingAll": "16px",
                "contents": [
                    {
                        "type": "box",
                        "layout": "vertical",
                        "backgroundColor": "#1E1E1E",
                        "borderColor": "#2E2E2E",
                        "borderWidth": "1px",
                        "cornerRadius": "12px",
                        "paddingAll": "16px",
                        "contents": [
                            {
                                "type": "text",
                                "text": "ตรวจพบรายการโอนเงิน",
                                "color": "#FFFFFF",
                                "weight": "bold",
                                "size": "md",
                            },
                            {"type": "separator", "color": "#333333", "margin": "md"},
                            make_detail_row("จ่ายให้", receiver),
                            make_detail_row("วันที่", date_str),
                            make_detail_row("เวลา", time_str),
                            make_detail_row("จำนวนเงิน", amount, value_color="#22C55E"),
                        ],
                    },
                    {
                        "type": "text",
                        "text": "จ่ายค่าอะไร?",
                        "color": "#FFFFFF",
                        "weight": "bold",
                        "size": "sm",
                        "margin": "lg",
                    },
                    {
                        "type": "box",
                        "layout": "horizontal",
                        "spacing": "sm",
                        "margin": "md",
                        "contents": [
                            make_category_btn("🍴", "ค่าอาหาร"),
                            make_category_btn("🚗", "ค่าเดินทาง"),
                        ],
                    },
                    {
                        "type": "box",
                        "layout": "horizontal",
                        "spacing": "sm",
                        "margin": "sm",
                        "contents": [
                            make_category_btn("🛍️", "ซื้อสินค้า"),
                            make_category_btn("🏠", "ค่าที่พัก"),
                        ],
                    },
                    {
                        "type": "box",
                        "layout": "horizontal",
                        "spacing": "sm",
                        "margin": "sm",
                        "contents": [
                            make_category_btn("🧾", "ค่าสาธารณูปโภค"),
                            make_category_btn("•••", "อื่น ๆ"),
                        ],
                    },
                    {
                        "type": "text",
                        "text": "เมื่อเลือกอื่น ๆ ให้ผู้ใช้พิมพ์รายละเอียดเพิ่มเติม",
                        "color": "#8E8E8E",
                        "size": "xxs",
                        "margin": "md",
                    },
                ],
            },
        },
    }


def build_summary_flex_message(state_id: str, data: dict) -> dict:
    receiver = data.get("receiver_name") or "ไม่ระบุผู้รับ"
    amount = f"{data['amount']:,.2f} บาท" if data.get("amount") is not None else "-"
    category = data.get("category") or "-"
    description = data.get("description") or "-"

    tx_date = data.get("transaction_date")
    date_str = f"{tx_date.day:02d}/{tx_date.month:02d}/{tx_date.year + 543}" if tx_date else "-"

    def make_bullet_row(label: str, value: str) -> dict:
        return {
            "type": "text",
            "text": f"•  {label}: {value}",
            "color": "#E5E5E5",
            "size": "sm",
            "margin": "sm",
            "wrap": True,
        }

    def make_action_btn(label: str, action_name: str, bg_color: str) -> dict:
        postback_data = urllib.parse.urlencode({
            "action": action_name,
            "state_id": state_id,
        })
        return {
            "type": "box",
            "layout": "vertical",
            "backgroundColor": bg_color,
            "cornerRadius": "8px",
            "paddingAll": "10px",
            "flex": 1,
            "action": {
                "type": "postback",
                "label": label,
                "data": postback_data,
                "displayText": label,
            },
            "contents": [
                {
                    "type": "text",
                    "text": label,
                    "color": "#FFFFFF",
                    "weight": "bold",
                    "size": "sm",
                    "align": "center",
                }
            ],
        }

    return {
        "type": "flex",
        "altText": f"สรุปรายการรายจ่าย {amount} ({category})",
        "contents": {
            "type": "bubble",
            "size": "mega",
            "styles": {"body": {"backgroundColor": "#121212"}},
            "body": {
                "type": "box",
                "layout": "vertical",
                "paddingAll": "16px",
                "contents": [
                    {
                        "type": "box",
                        "layout": "vertical",
                        "backgroundColor": "#1E1E1E",
                        "borderColor": "#2E2E2E",
                        "borderWidth": "1px",
                        "cornerRadius": "12px",
                        "paddingAll": "16px",
                        "contents": [
                            {
                                "type": "text",
                                "text": "สรุปรายการรายจ่าย",
                                "color": "#FFFFFF",
                                "weight": "bold",
                                "size": "md",
                            },
                            {"type": "separator", "color": "#333333", "margin": "md"},
                            make_bullet_row("จ่ายให้", receiver),
                            make_bullet_row("วันที่", date_str),
                            make_bullet_row("จำนวนเงิน", amount),
                            make_bullet_row("หมวดหมู่", category),
                            make_bullet_row("หมายเหตุ", description),
                        ],
                    },
                    {
                        "type": "box",
                        "layout": "horizontal",
                        "spacing": "sm",
                        "margin": "lg",
                        "contents": [
                            make_action_btn("ยืนยัน", "confirm", "#16A34A"),
                            # make_action_btn("แก้ไข", "edit", "#2563EB"),
                            make_action_btn("ยกเลิก", "cancel", "#DC2626"),
                        ],
                    },
                ],
            },
        },
    }


def build_income_summary_flex(state_id: str, data: dict) -> dict:
    receiver = data.get("receiver_name") or "-"
    amount = (
        f"{data['amount']:,.2f} บาท"
        if data.get("amount") is not None else "-"
    )

    category = data.get("category") or "รายรับ"
    description = data.get("description") or "-"

    tx_date = data.get("transaction_date")
    date_str = (
        f"{tx_date.day:02d}/{tx_date.month:02d}/{tx_date.year + 543}"
        if tx_date else "-"
    )

    tx_time = data.get("transaction_time")
    time_str = tx_time.strftime("%H:%M") if tx_time else "-"

    def make_row(label: str, value: str) -> dict:
        return {
            "type": "box",
            "layout": "horizontal",
            "margin": "md",
            "contents": [
                {
                    "type": "text",
                    "text": label,
                    "color": "#9E9E9E",
                    "size": "sm",
                    "flex": 2,
                },
                {
                    "type": "text",
                    "text": value,
                    "color": "#FFFFFF",
                    "size": "sm",
                    "weight": "bold",
                    "align": "end",
                    "flex": 4,
                    "wrap": True,
                },
            ],
        }

    def make_action_btn(
        label: str,
        action_name: str,
        bg_color: str
    ) -> dict:
        postback_data = urllib.parse.urlencode({
            "action": action_name,
            "state_id": state_id,
        })

        return {
            "type": "box",
            "layout": "vertical",
            "backgroundColor": bg_color,
            "cornerRadius": "8px",
            "paddingAll": "10px",
            "flex": 1,
            "action": {
                "type": "postback",
                "label": label,
                "data": postback_data,
                "displayText": label,
            },
            "contents": [
                {
                    "type": "text",
                    "text": label,
                    "color": "#FFFFFF",
                    "weight": "bold",
                    "size": "sm",
                    "align": "center",
                }
            ],
        }

    return {
        "type": "flex",
        "altText": f"สรุปรายการรายรับ {amount}",
        "contents": {
            "type": "bubble",
            "size": "mega",
            "styles": {
                "body": {
                    "backgroundColor": "#121212"
                }
            },
            "body": {
                "type": "box",
                "layout": "vertical",
                "paddingAll": "16px",
                "contents": [
                    {
                        "type": "box",
                        "layout": "vertical",
                        "backgroundColor": "#1E1E1E",
                        "borderColor": "#2E2E2E",
                        "borderWidth": "1px",
                        "cornerRadius": "12px",
                        "paddingAll": "16px",
                        "contents": [
                            {
                                "type": "text",
                                "text": "สรุปรายการรายรับ",
                                "color": "#FFFFFF",
                                "weight": "bold",
                                "size": "lg",
                            },
                            {
                                "type": "separator",
                                "color": "#333333",
                                "margin": "md",
                            },
                            make_row("วันที่", date_str),
                            make_row("เวลา", time_str),
                            make_row("แหล่งที่มา", receiver),
                            make_row("จำนวนเงิน", amount),
                            make_row("หมวดหมู่", category),
                            make_row("รายละเอียด", description),
                            {
                                "type": "text",
                                "text": "รายรับ",
                                "color": "#22C55E",
                                "weight": "bold",
                                "size": "sm",
                                "margin": "lg",
                            },
                        ],
                    },
                    {
                        "type": "box",
                        "layout": "horizontal",
                        "spacing": "sm",
                        "margin": "lg",
                        "contents": [
                            make_action_btn(
                                "ยืนยัน",
                                "confirm",
                                "#16A34A"
                            ),
                            # make_action_btn(
                            #     "แก้ไข",
                            #     "edit",
                            #     "#2563EB"
                            # ),
                            make_action_btn(
                                "ยกเลิก",
                                "cancel",
                                "#DC2626"
                            ),
                        ],
                    },
                ],
            },
        },
    }

def build_today_expense_flex(data: dict) -> dict:
    total_expense = float(data.get("total_expense", 0))
    today = data.get("date")
    total_transactions = data.get("total_transactions", 0)

    # แปลงวันที่เป็น พ.ศ.
    if today:
        if isinstance(today, str):
            today = datetime.strptime(today, "%Y-%m-%d").date()

        date_str = (
            f"{today.day:02d}/{today.month:02d}/{today.year + 543}"
        )
    else:
        date_str = "-"

    # ข้อความกรณีไม่มีรายจ่าย
    if total_transactions == 0:
        detail_text = "วันนี้คุณยังไม่มีรายการรายจ่าย 🎉"
    else:
        detail_text = f"วันนี้คุณมีรายจ่ายทั้งหมด {total_transactions} รายการ"

    return {
        "type": "flex",
        "altText": f"สรุปรายจ่ายวันนี้ {total_expense:,.2f} บาท",
        "contents": {
            "type": "bubble",
            "size": "mega",
            "styles": {
                "body": {
                    "backgroundColor": "#121212"
                }
            },
            "body": {
                "type": "box",
                "layout": "vertical",
                "paddingAll": "20px",
                "contents": [
                    {
                        "type": "text",
                        "text": "📊 สรุปรายจ่ายวันนี้",
                        "color": "#FFFFFF",
                        "weight": "bold",
                        "size": "lg",
                    },
                    {
                        "type": "text",
                        "text": date_str,
                        "color": "#9E9E9E",
                        "size": "sm",
                        "margin": "sm",
                    },
                    {
                        "type": "separator",
                        "color": "#333333",
                        "margin": "lg",
                    },
                    {
                        "type": "box",
                        "layout": "vertical",
                        "backgroundColor": "#1E1E1E",
                        "cornerRadius": "12px",
                        "paddingAll": "20px",
                        "margin": "lg",
                        "contents": [
                            {
                                "type": "text",
                                "text": "รายจ่ายทั้งหมด",
                                "color": "#9E9E9E",
                                "size": "sm",
                                "align": "center",
                            },
                            {
                                "type": "text",
                                "text": f"{total_expense:,.2f}",
                                "color": "#EF4444",
                                "weight": "bold",
                                "size": "3xl",
                                "align": "center",
                                "margin": "md",
                            },
                            {
                                "type": "text",
                                "text": "บาท",
                                "color": "#9E9E9E",
                                "size": "sm",
                                "align": "center",
                            },
                        ],
                    },
                    {
                        "type": "separator",
                        "color": "#333333",
                        "margin": "lg",
                    },
                    {
                        "type": "text",
                        "text": detail_text,
                        "color": "#E5E5E5",
                        "size": "sm",
                        "align": "center",
                        "wrap": True,
                        "margin": "lg",
                    },
                    {
                        "type": "text",
                        "text": "ขอบคุณที่ใช้บริการ 💰",
                        "color": "#8E8E8E",
                        "size": "xs",
                        "align": "center",
                        "margin": "lg",
                    },
                ],
            },
        },
    }



def build_today_expense_flex(data: dict) -> dict:
    total_expense = float(data.get("total_expense", 0))
    today = data.get("date")
    total_transactions = data.get("total_transactions", 0)

    # แปลงวันที่เป็น พ.ศ.
    if today:
        if isinstance(today, str):
            today = datetime.strptime(today, "%Y-%m-%d").date()

        date_str = (
            f"{today.day:02d}/{today.month:02d}/{today.year + 543}"
        )
    else:
        date_str = "-"

    # ข้อความกรณีไม่มีรายจ่าย
    if total_transactions == 0:
        detail_text = "วันนี้คุณยังไม่มีรายการรายจ่าย 🎉"
    else:
        detail_text = f"วันนี้คุณมีรายจ่ายทั้งหมด {total_transactions} รายการ"

    return {
        "type": "flex",
        "altText": f"สรุปรายจ่ายวันนี้ {total_expense:,.2f} บาท",
        "contents": {
            "type": "bubble",
            "size": "mega",
            "styles": {
                "body": {
                    "backgroundColor": "#121212"
                }
            },
            "body": {
                "type": "box",
                "layout": "vertical",
                "paddingAll": "20px",
                "contents": [
                    {
                        "type": "text",
                        "text": "📊 สรุปรายจ่ายวันนี้",
                        "color": "#FFFFFF",
                        "weight": "bold",
                        "size": "lg",
                    },
                    {
                        "type": "text",
                        "text": date_str,
                        "color": "#9E9E9E",
                        "size": "sm",
                        "margin": "sm",
                    },
                    {
                        "type": "separator",
                        "color": "#333333",
                        "margin": "lg",
                    },
                    {
                        "type": "box",
                        "layout": "vertical",
                        "backgroundColor": "#1E1E1E",
                        "cornerRadius": "12px",
                        "paddingAll": "20px",
                        "margin": "lg",
                        "contents": [
                            {
                                "type": "text",
                                "text": "รายจ่ายทั้งหมด",
                                "color": "#9E9E9E",
                                "size": "sm",
                                "align": "center",
                            },
                            {
                                "type": "text",
                                "text": f"{total_expense:,.2f}",
                                "color": "#EF4444",
                                "weight": "bold",
                                "size": "3xl",
                                "align": "center",
                                "margin": "md",
                            },
                            {
                                "type": "text",
                                "text": "บาท",
                                "color": "#9E9E9E",
                                "size": "sm",
                                "align": "center",
                            },
                        ],
                    },
                    {
                        "type": "separator",
                        "color": "#333333",
                        "margin": "lg",
                    },
                    {
                        "type": "text",
                        "text": "ขอบคุณที่ใช้บริการ 💰",
                        "color": "#8E8E8E",
                        "size": "xs",
                        "align": "center",
                        "margin": "lg",
                    },
                ],
            },
        },
    }


def reply_line_message(reply_token: str, messages: list[dict]):
    token = os.getenv("LINE_CHANNEL_ACCESS_TOKEN", LINE_CHANNEL_ACCESS_TOKEN)
    url = "https://api.line.me/v2/bot/message/reply"
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {token}",
    }
    payload = {
        "replyToken": reply_token,
        "messages": messages,
    }
    response = requests.post(url, headers=headers, json=payload, timeout=10)
    if not response.ok:
        print("LINE API ERROR:", response.status_code, response.text, flush=True)
    response.raise_for_status()
    return response.json()