import re
from datetime import date, time
from decimal import Decimal, InvalidOperation
from typing import Optional, Union

THAI_MONTHS = {
    "ม.ค.": 1, "มกราคม": 1,
    "ก.พ.": 2, "กุมภาพันธ์": 2,
    "มี.ค.": 3, "มีนาคม": 3,
    "เม.ย.": 4, "เมษายน": 4,
    "พ.ค.": 5, "พฤษภาคม": 5,
    "มิ.ย.": 6, "มิถุนายน": 6,
    "ก.ค.": 7, "กรกฎาคม": 7,
    "ส.ค.": 8, "สิงหาคม": 8,
    "ก.ย.": 9, "กันยายน": 9,
    "ต.ค.": 10, "ตุลาคม": 10,
    "พ.ย.": 11, "พฤศจิกายน": 11,
    "ธ.ค.": 12, "ธันวาคม": 12,
}

# คำที่บ่งบอกว่าบรรทัดนี้ไม่ใช่ชื่อผู้รับ (เป็นชื่อธนาคาร, เลขบัญชี หรือรหัสอ้างอิง)
STOP_KEYWORDS_PATTERN = re.compile(
    r"(?:Biller\s*ID|Biler\s*ID|รหัสร้านค้า|รหัสธุรกรรม|เลขที่อ้างอิง|เลขที่รายการ|"
    r"จำนวนเงิน|จำนวน\s*:|ค่าธรรมเนียม|วันที่ทำรายการ|บัญชี|เลขที่บัญชี|พร้อมเพย์|PromptPay|"
    r"ข้อมูลเพิ่มเติมจากผู้ให้บริการ|"
    r"ธ\.|ธนาคาร|ออมสิน|กสิกร|ไทยพาณิชย์|กรุงไทย|กรุงเทพ|กรุงศรี|ทหารไทย|ธนชาต|"
    r"KBank|SCB|BBL|KTB|TTB|GSB|BAY|KKP|CIMB|UOB|TISCO|LHB|"
    r"XXX|xxx|X-\d{3,4}|x-\d{3,4}|\d{3}-|^\d{10,}$)",
    re.IGNORECASE,
)


def normalize_date(day, month, year) -> Optional[date]:
    day = int(day)
    month = int(month)
    year = int(year)

    if year < 100:
        year += 2500

    if year >= 2400:
        year -= 543

    try:
        return date(year, month, day)
    except ValueError:
        return None


def normalize_time(hour, minute) -> Optional[time]:
    try:
        return time(int(hour), int(minute))
    except ValueError:
        return None


def get_sorted_lines(ocr_data: Union[dict, str]) -> list[str]:
    """
    เรียงลำดับบรรทัดตามพิกัดแกน Y จากบนลงล่าง (หากส่ง dict จาก ocr.read มา)
    หรือตัดบรรทัดจาก str ตรงๆ หากส่งมาแค่ text
    """
    if isinstance(ocr_data, str):
        return [line.strip() for line in ocr_data.splitlines() if line.strip()]

    lines = ocr_data.get("lines", [])
    if not lines:
        return [line.strip() for line in ocr_data.get("text", "").splitlines() if line.strip()]

    def get_y(item: dict) -> float:
        box = item.get("box")
        if not box:
            return 0.0
        if isinstance(box[0], (list, tuple)):
            return float(box[0][1])
        return float(box[1])

    sorted_items = sorted(lines, key=get_y)
    return [item["text"].strip() for item in sorted_items if item.get("text", "").strip()]


def extract_receiver(lines: list[str]) -> Optional[str]:
    """
    ดึงชื่อผู้รับเงินจากรายการบรรทัดที่เรียงจากบนลงล่างแล้ว
    รองรับทั้งสลิปโอนเงินทั่วไป สลิปร้านค้า และสลิปเติมเงินพร้อมเพย์/E-Wallet
    """
    # วิธีที่ 1: เช็ก 'ข้อมูลเพิ่มเติมจากผู้ให้บริการ' (กรณีเติมเงินพร้อมเพย์ / E-Wallet ของ SCB)
    for idx, line in enumerate(lines):
        if "ข้อมูลเพิ่มเติมจากผู้ให้บริการ" in line and idx + 1 < len(lines):
            extra_info = lines[idx + 1].strip()
            if extra_info and "สแกนคิวอาร์" not in extra_info:
                return extra_info

    # วิธีที่ 2: ค้นหาจากคำว่า "ไปยัง" (รองรับสระ/วรรณยุกต์เพี้ยน เช่น ไปย๊ง, ไปยัง่)
    for idx, line in enumerate(lines):
        match = re.match(r"^ไปย[ั๊้็]ง[่้๊๋ั็]*\s*(.*)$", line)
        if match:
            collected = []
            # ล้างอักขระขยะหรือวรรณยุกต์ลอยต้นประโยคออก
            inline_name = re.sub(r"^[่้๊๋ั็\W_]+", "", match.group(1)).strip()
            if inline_name and not STOP_KEYWORDS_PATTERN.search(inline_name):
                collected.append(inline_name)

            # เก็บบรรทัดถัดไปต่อ (เผื่อชื่อร้านยาว 2 บรรทัด) จนกว่าจะเจอ stop keywords
            for next_line in lines[idx + 1:]:
                if STOP_KEYWORDS_PATTERN.search(next_line):
                    break
                collected.append(next_line)

            if collected:
                return " ".join(collected)

    # วิธีที่ 3 (Fallback): สำหรับสลิปที่ไม่มีคำว่า "ไปยัง" (เช่น K+, KTB, BBL)
    sender_account_passed = False
    collected = []

    for line in lines:
        if not sender_account_passed:
            if re.search(r"(?:XXX|xxx|\d{3}-)[\dX\-]{5,}", line):
                sender_account_passed = True
            continue

        # ข้ามบรรทัดที่ยังเป็นเลขบัญชีผู้โอน (กรณีเลขบัญชีมี 2 บรรทัด)
        if not collected and STOP_KEYWORDS_PATTERN.search(line):
            continue

        # หากเริ่มเก็บชื่อผู้รับแล้ว และเจอบรรทัดธนาคาร/เลขบัญชีผู้รับ ให้หยุดทันที
        if collected and STOP_KEYWORDS_PATTERN.search(line):
            break

        collected.append(line)

    return " ".join(collected) if collected else None


def extract_amount(text: str) -> Optional[Decimal]:
    """
    รองรับตัวเลขยอดเงินที่มีช่องว่างคั่นกลาง (เช่น '1 23.OO' -> '123.00')
    และกรณี OCR อ่านเลข 0 เพี้ยนเป็นตัว O หรือ o
    """
    match = re.search(
        r"จำนวน(?:เงิน)?\s*:?\s*([\d,Oo\s]+(?:\.\s*[\dOo]{1,2})?)",
        text
    )

    if not match:
        return None

    clean_num = (
        re.sub(r"\s+", "", match.group(1))
        .replace(",", "")
        .replace("O", "0")
        .replace("o", "0")
    )

    try:
        return Decimal(clean_num)
    except InvalidOperation:
        return None


def extract_datetime(text: str):
    """
    รองรับวันที่ทั้งปี 2 หลัก และ 4 หลัก:
    22/11/2569 - 08:16
    22 พ.ย. 2569-08:16
    9 มิ.ย. 64 01:41 U.
    """
    # 1. รูปแบบวันที่ตัวเลข
    numeric_pattern = (
        r"(\d{1,2})/(\d{1,2})/(\d{2,4})"
        r"\s*[-–]?\s*"
        r"(\d{1,2}):(\d{2})"
    )

    match = re.search(numeric_pattern, text)
    if match:
        day, month, year, hour, minute = map(int, match.groups())
        return (
            normalize_date(day, month, year),
            normalize_time(hour, minute)
        )

    # 2. รูปแบบวันที่ภาษาไทย (รองรับปี \d{2,4})
    month_pattern = "|".join(
        re.escape(month)
        for month in sorted(THAI_MONTHS, key=len, reverse=True)
    )

    thai_pattern = (
        rf"(\d{{1,2}})\s*"
        rf"({month_pattern})\s*"
        rf"(\d{{2,4}})\s*[-–]?\s*"
        rf"(\d{{1,2}}):(\d{{2}})"
    )

    match = re.search(thai_pattern, text, re.IGNORECASE)
    if not match:
        return None, None

    day, month_text, year, hour, minute = match.groups()
    month = THAI_MONTHS[month_text]

    return (
        normalize_date(day, month, year),
        normalize_time(hour, minute)
    )


def extract_slip(ocr_data: Union[dict, str]) -> dict:
    """
    รับได้ทั้ง dict จาก read_image(image_bytes) ที่มี {"text": ..., "lines": ...}
    หรือ str (result["text"]) แบบเดิม
    """
    lines = get_sorted_lines(ocr_data)
    normalized_text = "\n".join(lines)

    transaction_date, transaction_time = extract_datetime(normalized_text)

    return {
        "receiver_name": extract_receiver(lines),
        "amount": extract_amount(normalized_text),
        "transaction_date": transaction_date,
        "transaction_time": transaction_time,
        "category": None,
        "description": None,
    }