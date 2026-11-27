# import sys
# from pathlib import Path

# # Project root
# PROJECT_ROOT = Path(__file__).resolve().parents[3]

# # OCR Model directory
# MODEL_DIR = PROJECT_ROOT / "models" / "OpenThai2.1-OCR-Text"

# if not MODEL_DIR.exists():
#     raise FileNotFoundError(f"OCR model not found: {MODEL_DIR}")

# # Register OCR runtime
# sys.path.insert(0, str(MODEL_DIR))

# from runtime.line_engine import LineOCR

# # Load OCR model once
# ocr = LineOCR(str(MODEL_DIR), threads=1)


# def read_image(image_bytes: bytes) -> dict:
#     result = ocr.read(image_bytes)

#     return {
#         "text": result["text"],
#         "lines": result["lines"],
#     }

import io
import sys
from pathlib import Path
from PIL import Image, ImageChops

# Project root
PROJECT_ROOT = Path(__file__).resolve().parents[3]

# OCR Model directory
MODEL_DIR = PROJECT_ROOT / "models" / "OpenThai2.1-OCR-Text"

if not MODEL_DIR.exists():
    raise FileNotFoundError(f"OCR model not found: {MODEL_DIR}")

# Register OCR runtime
sys.path.insert(0, str(MODEL_DIR))

from runtime.line_engine import LineOCR

# Load OCR model once
ocr = LineOCR(str(MODEL_DIR), threads=1)


import io
from PIL import Image, ImageChops, ImageEnhance


def preprocess_slip_image(image_bytes: bytes) -> bytes:
    """
    ตัดขอบส่วนเกิน ขยายภาพ และเพิ่มความคมชัด (Contrast)
    ช่วยให้ OCR อ่านตัวเลขขนาดเล็กชิดขอบขวา (เช่น 319.00) บนพื้นหลังลายน้ำได้ครบถ้วน
    """
    img = Image.open(io.BytesIO(image_bytes)).convert("RGB")

    # 1. ตัดขอบสีพื้นหลังส่วนเกิน
    bg = Image.new(img.mode, img.size, img.getpixel((0, 0)))
    diff = ImageChops.difference(img, bg)
    bbox = diff.getbbox()
    if bbox:
        img = img.crop(bbox)

    # 2. ขยายภาพให้กว้างอย่างน้อย 1200px เพื่อให้ตัวเลขเล็กๆ คมชัด
    if img.width < 1200:
        scale = 1200 / img.width
        new_size = (int(img.width * scale), int(img.height * scale))
        img = img.resize(new_size, Image.Resampling.LANCZOS)

    # 3. แปลงเป็น Grayscale และเพิ่ม Contrast + Sharpness ตัดลายน้ำพื้นหลัง
    img = img.convert("L")
    img = ImageEnhance.Contrast(img).enhance(1.6)
    img = ImageEnhance.Sharpness(img).enhance(1.5)
    img = img.convert("RGB")

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()

def read_image(image_bytes: bytes) -> dict:
    clean_bytes = preprocess_slip_image(image_bytes)
    result = ocr.read(clean_bytes)

    return {
        "text": result["text"],
        "lines": result["lines"],
    }