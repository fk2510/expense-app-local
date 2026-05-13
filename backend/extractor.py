"""
Receipt extraction engine — no AI required.
Handles digital PDFs (pdfplumber) and scanned PDFs (Tesseract OCR).
"""

import re
from datetime import datetime
from typing import Optional
import pdfplumber
import pytesseract
from pdf2image import convert_from_bytes
from PIL import Image
import io


# ── Patterns ──────────────────────────────────────────────────────────────────

DATE_PATTERNS = [
    r"\b(\d{1,2})[.\-/](\d{1,2})[.\-/](\d{2,4})\b",   # 04.05.2026 / 4-5-26
    r"\b(\d{4})[.\-/](\d{1,2})[.\-/](\d{1,2})\b",       # 2026-05-04
    r"\b(\d{1,2})\s+(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+(\d{4})\b",
]

MONTH_MAP = {"jan":1,"feb":2,"mar":3,"apr":4,"may":5,"jun":6,
             "jul":7,"aug":8,"sep":9,"oct":10,"nov":11,"dec":12}

AMOUNT_PATTERNS = [
    r"(?:total|amount|gesamt|betrag|sum|summe|to\s*pay|zu\s*zahlen|grand\s*total)[^\d€$£]*([€$£]?\s*[\d,\.]+)",
    r"([€$£]\s*[\d,\.]{4,})",                            # €1,234.56
    r"\b([\d]{1,4}[,.][\d]{2})\s*(?:EUR|€|USD|DKK|GBP|CHF|SEK|NOK)\b",
]

CURRENCY_PATTERN = r"\b(EUR|€|USD|\$|DKK|GBP|£|CHF|SEK|NOK|PLN|CZK)\b"

RECEIPT_NO_PATTERNS = [
    r"(?:receipt|invoice|beleg|rechnung|nr\.?|no\.?|#)[^\w]*([\w\-\/]{3,20})",
    r"\b(INV|REC|RE|BEL|R)[\-\s]?(\d{3,10})\b",
]

DESCRIPTION_KEYWORDS = {
    "hotel":        "Hotel",
    "übernachtung": "Hotel",
    "accommodation":"Hotel",
    "zimmer":       "Hotel",
    "room":         "Hotel",
    "fuel":         "Fuel",
    "kraftstoff":   "Fuel",
    "benzin":       "Fuel",
    "diesel":       "Fuel",
    "petrol":       "Fuel",
    "tankstelle":   "Fuel",
    "shell":        "Fuel",
    "bp ":          "Fuel",
    "aral":         "Fuel",
    "esso":         "Fuel",
    "sixt":         "Car rental",
    "hertz":        "Car rental",
    "avis":         "Car rental",
    "europcar":     "Car rental",
    "enterprise":   "Car rental",
    "mietwagen":    "Car rental",
    "car rental":   "Car rental",
    "taxi":         "Taxi",
    "uber":         "Taxi",
    "bolt":         "Taxi",
    "lyft":         "Taxi",
    "cab":          "Taxi",
    "train":        "Train ticket",
    "bahn":         "Train ticket",
    "rail":         "Train ticket",
    "flight":       "Flight",
    "flug":         "Flight",
    "airline":      "Flight",
    "airport":      "Flight",
    "lufthansa":    "Flight",
    "ryanair":      "Flight",
    "easyjet":      "Flight",
    "parking":      "Parking",
    "parken":       "Parking",
    "restaurant":   "Meal",
    "bistro":       "Meal",
    "café":         "Meal",
    "cafe":         "Meal",
    "mcdonald":     "Meal",
    "subway":       "Meal",
}

CURRENCY_SYMBOL_MAP = {"€": "EUR", "$": "USD", "£": "GBP"}

EUR_RATES = {
    "EUR": 1.0, "USD": 0.92, "GBP": 1.17, "DKK": 0.134,
    "CHF": 1.04, "SEK": 0.088, "NOK": 0.086, "PLN": 0.23, "CZK": 0.041,
}


# ── Helpers ───────────────────────────────────────────────────────────────────

def normalise_amount(raw: str) -> float:
    raw = re.sub(r"[€$£\s]", "", raw)
    # European format: 1.234,56 → 1234.56
    if re.search(r"\d{1,3}\.\d{3},\d{2}", raw):
        raw = raw.replace(".", "").replace(",", ".")
    # Has comma as decimal: 80,22
    elif re.search(r"^\d+,\d{2}$", raw):
        raw = raw.replace(",", ".")
    else:
        raw = raw.replace(",", "")
    try:
        return round(float(raw), 2)
    except ValueError:
        return 0.0


def parse_date(text: str) -> Optional[str]:
    for pat in DATE_PATTERNS[:2]:
        for m in re.finditer(pat, text, re.IGNORECASE):
            g = m.groups()
            try:
                if len(g[2]) <= 2:
                    year = 2000 + int(g[2])
                else:
                    year = int(g[2])
                # Detect ISO vs DMY
                if pat.startswith(r"\b(\d{4})"):
                    d, mo = int(g[2]), int(g[1])
                    year = int(g[0])
                else:
                    d, mo = int(g[0]), int(g[1])
                if 1 <= mo <= 12 and 1 <= d <= 31:
                    return f"{d:02d}.{mo:02d}.{year}"
            except Exception:
                continue
    # Word month
    for m in re.finditer(DATE_PATTERNS[2], text, re.IGNORECASE):
        d, mon, yr = m.group(1), m.group(2).lower()[:3], m.group(3)
        mo = MONTH_MAP.get(mon)
        if mo:
            return f"{int(d):02d}.{mo:02d}.{yr}"
    return None


def detect_description(text: str) -> str:
    lower = text.lower()
    for kw, label in DESCRIPTION_KEYWORDS.items():
        if kw in lower:
            return label
    # Fall back to first non-empty non-numeric line
    for line in text.splitlines():
        line = line.strip()
        if line and not re.match(r"^[\d\s\W]+$", line) and len(line) > 3:
            return line[:60]
    return "Expense"


def detect_currency(text: str) -> str:
    m = re.search(CURRENCY_PATTERN, text, re.IGNORECASE)
    if m:
        sym = m.group(1)
        return CURRENCY_SYMBOL_MAP.get(sym, sym.upper())
    return "EUR"


def extract_amount(text: str) -> float:
    for pat in AMOUNT_PATTERNS:
        m = re.search(pat, text, re.IGNORECASE)
        if m:
            val = normalise_amount(m.group(1))
            if val > 0:
                return val
    # Last resort: largest plausible number in doc
    amounts = []
    for m in re.finditer(r"\b(\d{1,5}[,\.]\d{2})\b", text):
        v = normalise_amount(m.group(1))
        if 1.0 < v < 50000:
            amounts.append(v)
    return max(amounts) if amounts else 0.0


def extract_receipt_no(text: str) -> Optional[str]:
    for pat in RECEIPT_NO_PATTERNS:
        m = re.search(pat, text, re.IGNORECASE)
        if m:
            parts = [g for g in m.groups() if g]
            return "".join(parts)[:20]
    return None


def to_eur(amount: float, currency: str) -> float:
    rate = EUR_RATES.get(currency.upper(), 1.0)
    return round(amount * rate, 2)


# ── PDF text extraction ───────────────────────────────────────────────────────

def extract_text_digital(pdf_bytes: bytes) -> str:
    """Extract text from a digital (text-layer) PDF."""
    text_parts = []
    with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
        for page in pdf.pages:
            t = page.extract_text()
            if t:
                text_parts.append(t)
    return "\n".join(text_parts)


def extract_text_ocr(pdf_bytes: bytes) -> str:
    """Convert PDF pages to images and run Tesseract OCR."""
    images = convert_from_bytes(pdf_bytes, dpi=200)
    text_parts = []
    for img in images:
        text = pytesseract.image_to_string(img, lang="eng+deu")
        text_parts.append(text)
    return "\n".join(text_parts)


def is_scanned(pdf_bytes: bytes) -> bool:
    """Return True if PDF has no extractable text layer (i.e. it's a scan)."""
    with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
        for page in pdf.pages:
            t = page.extract_text()
            if t and len(t.strip()) > 20:
                return False
    return True


# ── Main entry point ──────────────────────────────────────────────────────────

def extract_from_pdf(pdf_bytes: bytes, filename: str) -> dict:
    """
    Extract a single expense item from a PDF receipt.
    Returns a dict with: date, description, currency, value_in_currency, value_in_eur, receipt_no, source_file, scanned
    """
    scanned = is_scanned(pdf_bytes)
    if scanned:
        text = extract_text_ocr(pdf_bytes)
    else:
        text = extract_text_digital(pdf_bytes)

    date = parse_date(text) or ""
    description = detect_description(text)
    currency = detect_currency(text)
    amount = extract_amount(text)
    receipt_no = extract_receipt_no(text)
    eur = to_eur(amount, currency)

    return {
        "date": date,
        "description": description,
        "currency": currency,
        "value_in_currency": amount,
        "value_in_eur": eur,
        "receipt_no": receipt_no or "",
        "source_file": filename,
        "scanned": scanned,
    }
