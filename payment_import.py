"""Import online payments (bank / UPI statements) into SpendWise.

Supported files: CSV, Excel (.xlsx/.xls) and text-based PDF (PhonePe-style
statements are parsed line by line; PDFs with real tables are read as tables).

Main entry point:
    df = parse_statement(uploaded_file, unsigned_type="Expense")

Returned DataFrame columns:
    Import (bool), Date (date), Description, Type, Amount, Category
"""

import csv
import re
from io import BytesIO, StringIO

import pandas as pd

EXPENSE_CATEGORIES = [
    "Food", "Travel", "Shopping", "Bills", "Entertainment",
    "Health", "Education", "Rent", "Subscriptions", "Other",
]
INCOME_CATEGORIES = [
    "Salary", "Business", "Freelance", "Investment", "Bonus", "Other",
]
ALL_CATEGORIES = EXPENSE_CATEGORIES + [
    c for c in INCOME_CATEGORIES if c not in EXPENSE_CATEGORIES
]

# Order matters: the first matching category wins.
EXPENSE_RULES = [
    ("Subscriptions", ["netflix", "hotstar", "spotify", "prime video",
                       "amazon prime", "youtube premium", "sonyliv", "zee5",
                       "apple.com", "google play", "subscription", "icloud"]),
    ("Rent", ["rent", "landlord", "pg charges", "hostel"]),
    ("Health", ["pharmacy", "pharma", "medical", "medplus", "apollo",
                "hospital", "clinic", "1mg", "pharmeasy", "doctor",
                "diagnostic", "lab ", "dental", "netmeds"]),
    ("Education", ["school", "college", "tuition", "udemy", "coursera",
                   "exam fee", "fees", "byju", "unacademy", "library",
                   "stationery", "university"]),
    ("Food", ["swiggy", "zomato", "restaurant", "cafe", "dominos", "pizza",
              "mcdonald", "kfc", "burger", "bakery", "dmart", "bigbasket",
              "blinkit", "zepto", "grocery", "kirana", "dairy", "milk",
              "chai", "juice", "hotel", "dhaba", "sweets", "tea ",
              "food", "mess", "canteen", "biryani"]),
    ("Travel", ["uber", "ola ", "olacabs", "rapido", "irctc", "redbus",
                "makemytrip", "goibibo", "petrol", "fuel", "hpcl", "bpcl",
                "iocl", "indianoil", "fastag", "metro", "railway", "flight",
                "indigo", "air india", "cab", "toll", "msrtc", "travel"]),
    ("Bills", ["electricity", "mseb", "msedcl", "recharge", "jio", "airtel",
               "vodafone", "bsnl", "gas bill", "water bill", "broadband",
               "dth", "tatasky", "insurance", "lic of india", "lic premium",
               "postpaid", "prepaid", "bill pay", "billdesk", "emi", "loan"]),
    ("Entertainment", ["bookmyshow", "cinema", "pvr", "inox", "movie",
                       "game", "gaming", "steam", "club", "amusement"]),
    ("Shopping", ["amazon", "flipkart", "myntra", "ajio", "meesho", "nykaa",
                  "mall", "store", "mart", "reliance", "trends", "lenskart",
                  "decathlon", "croma", "shop", "fashion", "cloth"]),
]

INCOME_RULES = [
    ("Salary", ["salary", "payroll", "sal cr", "wages"]),
    ("Bonus", ["bonus", "incentive"]),
    ("Freelance", ["freelance", "upwork", "fiverr", "consulting"]),
    ("Investment", ["interest", "dividend", "mutual fund", "zerodha", "groww",
                    "redemption", "maturity"]),
    ("Business", ["business", "sales", "invoice", "customer"]),
]


# ---------------------------------------------------------
# CATEGORY GUESSING
# ---------------------------------------------------------

def _matches(text, keyword):
    # keyword must start at a word boundary ("cab" matches "cab ride",
    # but "lic" does not match "clinic").
    return re.search(r"\b" + re.escape(keyword.strip()), text) is not None


def guess_category(description, txn_type):
    text = str(description or "").lower()
    rules = EXPENSE_RULES if txn_type == "Expense" else INCOME_RULES

    for category, keywords in rules:
        if any(_matches(text, k) for k in keywords):
            return category

    return "Other"


# ---------------------------------------------------------
# HELPERS
# ---------------------------------------------------------

def _to_amount(value):
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None

    text = str(value).strip()

    if not text or text.lower() in ("nan", "none", "-"):
        return None

    negative = text.startswith("-") or text.startswith("(") \
        or text.lower().endswith("dr")

    text = re.sub(r"[^\d.]", "", text)

    if not text or text == ".":
        return None

    try:
        number = float(text)
    except ValueError:
        return None

    return -number if negative else number


def _parse_date(value):
    """ISO dates (2026-11-05) are read as year-month-day.
    Everything else (05/11/2026, 05-Nov-2026) is read day-first (India)."""

    text = str(value).strip()

    if re.match(r"^\d{4}-\d{1,2}-\d{1,2}", text):
        return pd.to_datetime(text, errors="coerce")

    return pd.to_datetime(text, dayfirst=True, errors="coerce")


def _find_header_row(raw):
    """Bank files often have a few junk lines above the real header."""

    for i in range(min(len(raw), 30)):
        cells = [str(c).strip().lower() for c in raw.iloc[i].tolist()]
        joined = " | ".join(cells)

        has_date = any("date" in c for c in cells)
        has_money = any(
            k in joined
            for k in ("amount", "debit", "withdrawal", "credit", "deposit")
        )

        if has_date and has_money:
            return i

    return None


def _pick(columns, keywords, exclude=()):
    for col in columns:
        name = str(col).lower()
        if any(e in name for e in exclude):
            continue
        if any(k in name for k in keywords):
            return col
    return None


def _is_expense_word(text):
    t = str(text).lower()
    return any(k in t for k in ("debit", "dr", "paid", "sent", "expense",
                                "withdraw", "purchase"))


def _is_income_word(text):
    t = str(text).lower()
    return any(k in t for k in ("credit", "cr", "received", "income",
                                "deposit", "refund"))


# ---------------------------------------------------------
# TABLE (CSV / EXCEL) PARSER
# ---------------------------------------------------------

def _parse_table(raw, unsigned_type):
    raw = raw.dropna(how="all").reset_index(drop=True)

    header_row = _find_header_row(raw)

    if header_row is None:
        raise ValueError(
            "Could not find a header row. The file needs columns like "
            "Date, Description and Amount (or Debit / Credit)."
        )

    df = raw.iloc[header_row + 1:].copy()
    df.columns = [str(c).strip() for c in raw.iloc[header_row].tolist()]
    df = df.reset_index(drop=True)

    cols = list(df.columns)

    date_col = _pick(cols, ["date"], exclude=["value date"]) \
        or _pick(cols, ["date"])
    desc_col = _pick(cols, ["description", "narration", "details",
                            "particulars", "remarks", "merchant", "payee",
                            "name", "to/from"])
    debit_col = _pick(cols, ["debit", "withdrawal", "paid out", "dr amount"])
    credit_col = _pick(cols, ["credit", "deposit", "paid in", "cr amount"])
    amount_col = _pick(cols, ["amount"], exclude=["balance"])
    type_col = _pick(cols, ["type", "dr/cr", "cr/dr", "debit/credit"])

    if date_col is None:
        raise ValueError("No Date column found.")

    if not (debit_col or credit_col or amount_col):
        raise ValueError("No Amount / Debit / Credit column found.")

    records = []

    for _, row in df.iterrows():

        parsed_date = _parse_date(row[date_col])

        if pd.isna(parsed_date):
            continue

        description = str(row[desc_col]).strip() if desc_col else ""

        if description.lower() == "nan":
            description = ""

        amount = None
        txn_type = None

        if debit_col or credit_col:
            debit = _to_amount(row[debit_col]) if debit_col else None
            credit = _to_amount(row[credit_col]) if credit_col else None

            if debit and abs(debit) > 0:
                amount, txn_type = abs(debit), "Expense"
            elif credit and abs(credit) > 0:
                amount, txn_type = abs(credit), "Income"

        if amount is None and amount_col:
            value = _to_amount(row[amount_col])

            if value is None or value == 0:
                continue

            if type_col and str(row[type_col]).strip().lower() != "nan":
                word = row[type_col]

                if _is_income_word(word) and not _is_expense_word(word):
                    txn_type = "Income"
                elif _is_expense_word(word):
                    txn_type = "Expense"

            if txn_type is None:
                if value < 0:
                    txn_type = "Expense"
                else:
                    txn_type = unsigned_type

            amount = abs(value)

        if amount is None or amount <= 0:
            continue

        records.append((parsed_date.date(), description, txn_type, amount))

    return records


# ---------------------------------------------------------
# PDF PARSER
# ---------------------------------------------------------

# Example line (PhonePe style):
#   Nov 15, 2026 Paid to Swiggy DEBIT ₹450
_PHONEPE_LINE = re.compile(
    r"([A-Z][a-z]{2,8}\s+\d{1,2},\s+\d{4})\s+(.+?)\s+"
    r"(DEBIT|CREDIT)\s+(?:INR|Rs\.?|₹)?\s*([\d,]+(?:\.\d+)?)"
)


def parse_phonepe_text(text):
    records = []

    for match in _PHONEPE_LINE.finditer(text):
        date_text, description, kind, amount = match.groups()

        parsed = pd.to_datetime(date_text, errors="coerce")

        if pd.isna(parsed):
            continue

        records.append((
            parsed.date(),
            description.strip(),
            "Expense" if kind == "DEBIT" else "Income",
            float(amount.replace(",", ""))
        ))

    return records


def _parse_pdf(data, unsigned_type):
    import pdfplumber

    with pdfplumber.open(BytesIO(data)) as pdf:

        text_pages = []
        table_rows = []

        for page in pdf.pages:
            text_pages.append(page.extract_text() or "")

            for table in page.extract_tables() or []:
                table_rows.extend(table)

    # 1) PhonePe-style text lines
    records = parse_phonepe_text("\n".join(text_pages))

    if records:
        return records

    # 2) Real tables (many bank statements)
    if table_rows:
        raw = pd.DataFrame(table_rows)
        return _parse_table(raw, unsigned_type)

    raise ValueError(
        "No transactions found in this PDF. It may be a scanned image. "
        "Please download the statement as CSV/Excel from your bank app, "
        "or add the payments manually."
    )


# ---------------------------------------------------------
# IMAGE (RECEIPT / PAYMENT SCREENSHOT) PARSER  - uses OCR
# ---------------------------------------------------------
# Needs:  pip install pillow pytesseract
# and the Tesseract program installed on the computer
# (Windows: https://github.com/UB-Mannheim/tesseract/wiki).

IMAGE_TYPES = ("png", "jpg", "jpeg", "webp")

_MONTHS = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
}

# Checked in this order: the first keyword found on a line wins.
_TOTAL_KEYS = [
    "grand total", "total amount", "amount paid", "net payable",
    "net amount", "bill amount", "amount payable", "paid amount",
    "total", "paid", "amount",
]


def _setup_tesseract(pytesseract):
    import os
    import shutil

    if shutil.which("tesseract"):
        return

    for path in (
        r"C:\Program Files\Tesseract-OCR\tesseract.exe",
        r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
    ):
        if os.path.exists(path):
            pytesseract.pytesseract.tesseract_cmd = path
            return


def ocr_image_text(data):
    try:
        from PIL import Image, ImageOps
        import pytesseract
    except ImportError:
        raise ValueError(
            "Reading images needs: pip install pillow pytesseract"
        )

    _setup_tesseract(pytesseract)

    image = Image.open(BytesIO(data))
    image = ImageOps.exif_transpose(image).convert("L")

    # Small screenshots are read much better when enlarged.
    if image.width < 1400:
        factor = 1400 / image.width
        image = image.resize(
            (int(image.width * factor), int(image.height * factor))
        )

    image = ImageOps.autocontrast(image)

    # Dark-mode screenshots (light text on dark background): invert.
    if sum(image.resize((32, 32)).getdata()) / 1024 < 110:
        image = ImageOps.invert(image)

    try:
        # psm 6 reads normal blocks of text; psm 11 also finds big,
        # isolated text such as the amount on a payment screenshot.
        text = pytesseract.image_to_string(image, config="--psm 6")
        extra = pytesseract.image_to_string(image, config="--psm 11")

    except pytesseract.TesseractNotFoundError:
        raise ValueError(
            "The Tesseract OCR program is not installed on this computer. "
            "Install it (Windows: github.com/UB-Mannheim/tesseract/wiki) "
            "and run the app again."
        )

    known = {l.strip() for l in text.splitlines()}

    added = [
        l for l in extra.splitlines()
        if l.strip() and l.strip() not in known
    ]

    if added:
        text = text.rstrip() + "\n" + "\n".join(added) + "\n"

    return text


def _numbers_in(line):
    """All plausible money amounts in a text line."""

    found = []

    for m in re.finditer(r"\d[\d,]*(?:\.\d{1,2})?", line):

        before = line[m.start() - 1] if m.start() > 0 else " "
        after = line[m.end()] if m.end() < len(line) else " "

        # skip pieces of dates / times (05/11/2026, 10:30)
        if before in "/-:" or after in "/-:":
            continue

        token = m.group().rstrip(",")
        digits = re.sub(r"\D", "", token)

        # skip phone numbers / transaction ids
        if len(digits) > 8:
            continue

        try:
            value = float(token.replace(",", ""))
        except ValueError:
            continue

        if 0 < value < 10_000_000:
            found.append(value)

    return found


def extract_amount(text):
    lines = [l.strip() for l in text.splitlines() if l.strip()]

    # 1) a line that says Total / Amount Paid / ...
    for key in _TOTAL_KEYS:
        for line in lines:
            low = line.lower()

            if key not in low:
                continue

            if key == "total" and any(
                w in low for w in ("subtotal", "sub total", "tax", "gst")
            ):
                continue

            numbers = _numbers_in(line)

            if numbers:
                return numbers[-1]

    # 2) a line with a rupee marker
    for line in lines:
        if re.search(r"₹|\brs\b\.?|\binr\b", line.lower()):
            numbers = _numbers_in(line)

            if numbers:
                return max(numbers)

    # 3) a line that is only a number like "450" or "2450.00"
    #    (OCR often reads the rupee sign as a digit or symbol)
    for line in lines:
        if re.fullmatch(
            r"[^\dA-Za-z]{0,3}\s*[A-Za-z]?\s*[\d,]+(?:\.\d{1,2})?\s*[^\dA-Za-z]{0,3}",
            line
        ):
            numbers = _numbers_in(line)

            if numbers:
                return numbers[0]

    # 4) biggest decimal number in the text
    decimals = [
        n for n in _numbers_in(text) if n != int(n)
    ]

    return max(decimals) if decimals else None


def extract_date(text):
    from datetime import date as _date

    patterns = [
        (r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b", "ymd"),
        (r"\b(\d{1,2})[/\-.](\d{1,2})[/\-.](\d{2,4})\b", "dmy"),
        (r"\b(\d{1,2})(?:st|nd|rd|th)?\s+([A-Za-z]{3})[a-z]*,?\s+(\d{4})\b",
         "d_mon_y"),
        (r"\b([A-Za-z]{3})[a-z]*\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})\b",
         "mon_d_y"),
    ]

    for pattern, kind in patterns:
        for m in re.finditer(pattern, text):
            a, b, c = m.groups()

            try:
                if kind == "ymd":
                    y, mo, d = int(a), int(b), int(c)

                elif kind == "dmy":
                    d, mo, y = int(a), int(b), int(c)

                    if y < 100:
                        y += 2000

                elif kind == "d_mon_y":
                    d, y = int(a), int(c)
                    mo = _MONTHS[b.lower()]

                else:
                    d, y = int(b), int(c)
                    mo = _MONTHS[a.lower()]

                return _date(y, mo, d)

            except (ValueError, KeyError):
                continue

    return None


def extract_description(text):
    lines = [l.strip() for l in text.splitlines() if l.strip()]

    # UPI screenshots: "Paid to Swiggy", "Received from Raj"
    for line in lines:
        m = re.search(
            r"(?:paid to|payment to|sent to|to:|to\s|received from|from:)\s*(.+)",
            line,
            re.IGNORECASE
        )

        if m and re.search(r"[A-Za-z]{3}", m.group(1)):
            return m.group(0).strip()[:60]

    skip = ("receipt", "invoice", "tax invoice", "bill", "cash memo",
            "thank", "welcome", "gstin", "phone", "tel", "date",
            "transaction", "payment", "successful", "success",
            "completed", "paid", "upi", "ref", "powered", "google pay",
            "phonepe", "paytm", "banking name", "from")

    # Receipts: the shop name is usually the first real text line.
    for line in lines[:8]:
        letters = len(re.findall(r"[A-Za-z]", line))

        if letters >= 3 and letters >= len(line) * 0.5 \
                and not any(line.lower().startswith(s) for s in skip):
            return line[:60]

    return "Receipt"


def _parse_image(data, unsigned_type):
    from datetime import date as _date

    text = ocr_image_text(data)

    if not text.strip():
        raise ValueError("No text could be read from this image.")

    amount = extract_amount(text)
    txn_date = extract_date(text) or _date.today()
    description = extract_description(text)

    low = text.lower()

    is_income = (
        re.search(r"received from|credited|money received|refund", low)
        and not re.search(r"paid to|debited|payment to", low)
    )

    txn_type = "Income" if is_income else "Expense"

    return [(txn_date, description, txn_type, amount)], text


# ---------------------------------------------------------
# MAIN ENTRY POINT
# ---------------------------------------------------------

def parse_statement(uploaded_file, unsigned_type="Expense"):
    name = uploaded_file.name.lower()
    data = uploaded_file.getvalue()

    if name.endswith(".csv"):

        text = None

        for encoding in ("utf-8-sig", "utf-8", "latin1"):
            try:
                text = data.decode(encoding)
                break
            except UnicodeDecodeError:
                continue

        if text is None:
            raise ValueError("Could not read this CSV file.")

        # csv module copes with junk lines that have a different number
        # of columns (bank statements often start with account details).
        rows = [r for r in csv.reader(StringIO(text)) if any(r)]

        if not rows:
            raise ValueError("The CSV file is empty.")

        width = max(len(r) for r in rows)
        raw = pd.DataFrame([r + [""] * (width - len(r)) for r in rows])
        raw = raw.replace("", pd.NA)

        records = _parse_table(raw, unsigned_type)

    elif name.endswith((".xlsx", ".xls")):

        raw = pd.read_excel(BytesIO(data), header=None, dtype=str)
        records = _parse_table(raw, unsigned_type)

    elif name.endswith(".pdf"):

        records = _parse_pdf(data, unsigned_type)

    elif name.endswith(IMAGE_TYPES):

        records, ocr_text = _parse_image(data, unsigned_type)

    else:
        raise ValueError(
            "Unsupported file type. Use CSV, Excel, PDF or an image."
        )

    if not records:
        raise ValueError("No valid transactions found in the file.")

    is_image = name.endswith(IMAGE_TYPES)

    amount_missing = is_image and records[0][3] is None

    if amount_missing:
        # Let the user type the amount in the table.
        d, desc, kind, _ = records[0]
        records = [(d, desc, kind, 0.01)]

    df = pd.DataFrame(
        records,
        columns=["Date", "Description", "Type", "Amount"]
    )

    df["Category"] = [
        guess_category(d, t)
        for d, t in zip(df["Description"], df["Type"])
    ]

    if is_image and df.loc[0, "Category"] == "Other":
        # Shop name told us nothing: try the whole receipt text.
        df.loc[0, "Category"] = guess_category(ocr_text, df.loc[0, "Type"])

    df.insert(0, "Import", not amount_missing)

    df = df.sort_values("Date", ascending=False).reset_index(drop=True)

    if is_image:
        df.attrs["ocr_text"] = ocr_text
        df.attrs["amount_missing"] = amount_missing

    return df


def mark_duplicates(df, existing_transactions):
    """
    Untick Import for rows already saved in the database.

    existing_transactions = database.get_transactions(uid) rows:
    (id, user_id, type, amount, category, description, date)
    """

    seen = {
        (str(t[6]), round(float(t[3]), 2), str(t[2]))
        for t in existing_transactions
    }

    df = df.copy()
    df["Duplicate"] = [
        (str(d), round(float(a), 2), t) in seen
        for d, a, t in zip(df["Date"], df["Amount"], df["Type"])
    ]
    df.loc[df["Duplicate"], "Import"] = False

    return df