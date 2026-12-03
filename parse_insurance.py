import re
from datetime import datetime

import pdfplumber
from PIL import Image
import pytesseract


# =========================================================
# TEXT EXTRACTION
# =========================================================

def _extract_text(path):

    lower = str(path).lower()

    if lower.endswith(".pdf"):

        text = ""

        with pdfplumber.open(path) as pdf:

            for page in pdf.pages:

                t = page.extract_text(
                    layout=True,
                    x_density=6,
                    y_density=8
                ) or ""

                text += t + "\n"

        # If PDF has almost no useful text layer,
        # use OCR.
        if len(text.strip()) < 40:

            text = _ocr_pdf(path)

        return text

    else:

        img = Image.open(path)

        return pytesseract.image_to_string(
            img
        )


# =========================================================
# OCR PDF
# =========================================================

def _ocr_pdf(path):

    from pdf2image import convert_from_path

    text = ""

    images = convert_from_path(
        path,
        dpi=300
    )

    for img in images:

        # Normal OCR
        text += (
            pytesseract.image_to_string(
                img,
                config="--psm 6"
            )
            + "\n"
        )

    return text


# =========================================================
# NORMALIZE OCR TEXT
# =========================================================

def _normalize_text(text):

    if not text:
        return ""

    text = text.replace("\r", "\n")

    text = text.replace("—", "-")
    text = text.replace("–", "-")

    # Normalize non-breaking spaces
    text = text.replace("\xa0", " ")

    # Common OCR characters
    text = text.replace("“", '"')
    text = text.replace("”", '"')
    text = text.replace("‘", "'")
    text = text.replace("’", "'")

    return text


# =========================================================
# NORMALIZE OCR LINE
# =========================================================

def _normalize_ocr_line(text):

    if not text:
        return ""

    text = str(text)

    replacements = {

        # Letters frequently mistaken for numbers
        "O": "0",
        "o": "0",

        "I": "1",
        "l": "1",
        "|": "1",

    }

    for old, new in replacements.items():

        text = text.replace(
            old,
            new
        )

    return text


# =========================================================
# FIRST MATCH
# =========================================================

def _first(
    pattern,
    text,
    flags=re.IGNORECASE
):

    m = re.search(
        pattern,
        text,
        flags
    )

    if m:

        return m.group(1).strip()

    return ""


# =========================================================
# TODAY'S DATE
# =========================================================

def _today_date():

    return datetime.now().strftime(
        "%d/%m/%Y"
    )


# =========================================================
# CLEAN NUMBER
# =========================================================

def _clean_number(value):

    if not value:
        return ""

    value = str(value).strip()

    # OCR corrections
    replacements = {

        "O": "0",
        "o": "0",

        "I": "1",
        "l": "1",
        "|": "1",

        "S": "5",
        "s": "5",

    }

    for old, new in replacements.items():

        value = value.replace(
            old,
            new
        )

    # Remove currency symbols
    value = re.sub(
        r"(NPR|NRP|RS\.?|₹)",
        "",
        value,
        flags=re.IGNORECASE
    )

    # Remove spaces
    value = re.sub(
        r"\s+",
        "",
        value
    )

    # Keep only number-related characters
    value = re.sub(
        r"[^0-9.,]",
        "",
        value
    )

    # If multiple dots exist, keep the last one
    if value.count(".") > 1:

        parts = value.split(".")

        value = (
            "".join(parts[:-1])
            + "."
            + parts[-1]
        )

    # Remove commas
    value = value.replace(
        ",",
        ""
    )

    return value


# =========================================================
# CHECK IF VALUE LOOKS LIKE AN AMOUNT
# =========================================================

def _is_valid_amount(value):

    if not value:
        return False

    value = _clean_number(
        value
    )

    if not value:
        return False

    try:

        number = float(value)

    except ValueError:

        return False

    # Amount should be positive
    if number <= 0:
        return False

    # Ignore ridiculously long OCR numbers
    if number > 999999999999:
        return False

    return True


# =========================================================
# EXTRACT NUMBER FROM TEXT CHUNK
# =========================================================

def _guess_amount(chunk):

    if not chunk:
        return ""

    original = str(chunk)

    # =====================================================
    # First try decimal numbers
    # =====================================================

    decimal_patterns = [

        # 8,501.15
        r"\d[\d,\s]*\.\s*\d{1,2}",

        # 8501.15
        r"\d+\.\d{1,2}",

        # 8 501.15
        r"\d[\d\s]*\.\s*\d{1,2}",

    ]

    for pattern in decimal_patterns:

        matches = re.findall(
            pattern,
            original
        )

        for match in matches:

            value = _clean_number(
                match
            )

            if _is_valid_amount(value):

                return value


    # =====================================================
    # Whole number
    # =====================================================

    whole_patterns = [

        # 8,501
        r"\d{1,3}(?:,\d{3})+",

        # 8501
        r"\d{3,}",

        # 8 501
        r"\d[\d\s]{2,}",

    ]

    for pattern in whole_patterns:

        matches = re.findall(
            pattern,
            original
        )

        for match in matches:

            value = _clean_number(
                match
            )

            if _is_valid_amount(value):

                return value

    return ""


# =========================================================
# FIND CURRENCY + AMOUNT
# =========================================================

def _find_currency_amount(text):

    if not text:
        return ""

    patterns = [

        # NPR 8,501.15
        r"""
        \bN\s*P\s*R\b
        \s*
        ([0-9OIl|,\s]+\.\s*[0-9OIl]{1,2})
        """,

        # NRP 8,501.15
        r"""
        \bN\s*R\s*P\b
        \s*
        ([0-9OIl|,\s]+\.\s*[0-9OIl]{1,2})
        """,

        # RS 8,501.15
        r"""
        \bR\s*S\.?
        \s*
        ([0-9OIl|,\s]+\.\s*[0-9OIl]{1,2})
        """,

        # NPR 8501
        r"""
        \bN\s*P\s*R\b
        \s*
        ([0-9OIl|,\s]{2,})
        """,

        # NRP 8501
        r"""
        \bN\s*R\s*P\b
        \s*
        ([0-9OIl|,\s]{2,})
        """,

        # Rs 8501
        r"""
        \bR\s*S\.?
        \s*
        ([0-9OIl|,\s]{2,})
        """,

    ]

    for pattern in patterns:

        match = re.search(
            pattern,
            text,
            re.IGNORECASE |
            re.VERBOSE
        )

        if match:

            amount = _guess_amount(
                match.group(1)
            )

            if amount:

                return amount

    return ""


# =========================================================
# FIND TOTAL AMOUNT
# =========================================================

def _extract_total_amount(text):

    if not text:
        return ""

    # =====================================================
    # NORMALIZED VERSION
    # =====================================================

    norm = re.sub(
        r"[ \t]+",
        " ",
        text
    )

    # =====================================================
    # 1. TOTAL AMOUNT + CURRENCY + NUMBER
    # =====================================================

    patterns = [

        r"""
        TOTAL\s*
        A[A-Z0-9]*OUNT
        .*?
        (?:N\s*P\s*R|N\s*R\s*P|R\s*S\.?)
        \s*
        ([0-9OIl|,\s]+\.\s*[0-9OIl]{1,2})
        """,

        r"""
        TOTAL\s*
        A[A-Z0-9]*OUNT
        .*?
        (?:N\s*P\s*R|N\s*R\s*P|R\s*S\.?)
        \s*
        ([0-9OIl|,\s]+)
        """,

        r"""
        TOTAL\s*
        A[A-Z0-9]*OUNT
        .*?
        ([0-9OIl|,\s]+\.\s*[0-9OIl]{1,2})
        """,

        r"""
        TOTAL\s*
        A[A-Z0-9]*OUNT
        .*?
        ([0-9OIl|,\s]{2,})
        """,

    ]

    for pattern in patterns:

        match = re.search(
            pattern,
            norm,
            re.IGNORECASE |
            re.VERBOSE |
            re.DOTALL
        )

        if match:

            amount = _guess_amount(
                match.group(1)
            )

            if amount:

                return amount


    # =====================================================
    # 2. TOTAL PREMIUM
    # =====================================================

    premium_patterns = [

        r"""
        TOTAL\s*
        PREMIUM
        .*?
        (?:N\s*P\s*R|N\s*R\s*P|R\s*S\.?)?
        \s*
        ([0-9OIl|,\s]+\.\s*[0-9OIl]{1,2})
        """,

        r"""
        TOTAL\s*
        PREMIUM
        .*?
        ([0-9OIl|,\s]{2,})
        """,

    ]

    for pattern in premium_patterns:

        match = re.search(
            pattern,
            norm,
            re.IGNORECASE |
            re.VERBOSE |
            re.DOTALL
        )

        if match:

            amount = _guess_amount(
                match.group(1)
            )

            if amount:

                return amount


    # =====================================================
    # 3. LINE-BY-LINE SEARCH
    # =====================================================

    lines = text.splitlines()

    total_keywords = [

        r"TOTAL\s*A[A-Z0-9]*OUNT",

        r"TOTAL\s*PREMIUM",

        r"PREMIUM\s*TOTAL",

        r"NET\s*PREMIUM",

        r"TOTAL\s*PAYABLE",

        r"AMOUNT\s*PAYABLE",

    ]

    for i, line in enumerate(lines):

        if not line.strip():
            continue

        if not any(
            re.search(
                keyword,
                line,
                re.IGNORECASE
            )
            for keyword in total_keywords
        ):
            continue

        # -------------------------------------------------
        # Current line
        # -------------------------------------------------

        amount = _guess_amount(
            line
        )

        if amount:

            return amount


        # -------------------------------------------------
        # Current line after OCR normalization
        # -------------------------------------------------

        normalized_line = _normalize_ocr_line(
            line
        )

        amount = _guess_amount(
            normalized_line
        )

        if amount:

            return amount


        # -------------------------------------------------
        # Next 1-4 lines
        # -------------------------------------------------

        for offset in range(
            1,
            5
        ):

            if i + offset >= len(lines):

                break

            next_line = lines[
                i + offset
            ]

            amount = _guess_amount(
                next_line
            )

            if amount:

                return amount


        # -------------------------------------------------
        # Combined next lines
        # -------------------------------------------------

        combined = ""

        for offset in range(
            1,
            5
        ):

            if i + offset >= len(lines):

                break

            combined += (
                " "
                + lines[i + offset]
            )

            amount = _guess_amount(
                combined
            )

            if amount:

                return amount


    # =====================================================
    # 4. SEARCH CURRENCY + AMOUNT ANYWHERE
    # =====================================================

    amount = _find_currency_amount(
        text
    )

    if amount:

        return amount


    # =====================================================
    # 5. SEARCH BOTTOM SECTION
    #
    # Insurance totals are commonly near the bottom.
    # =====================================================

    bottom_text = "\n".join(
        lines[
            max(
                0,
                len(lines) - 40
            ):
        ]
    )

    # First try currency
    amount = _find_currency_amount(
        bottom_text
    )

    if amount:

        return amount


    # Then look around total-related words
    for match in re.finditer(
        r"""
        TOTAL|
        PREMIUM|
        PAYABLE|
        AMOUNT
        """,
        bottom_text,
        re.IGNORECASE |
        re.VERBOSE
    ):

        start = max(
            0,
            match.start() - 80
        )

        end = min(
            len(bottom_text),
            match.end() + 150
        )

        chunk = bottom_text[
            start:end
        ]

        amount = _guess_amount(
            chunk
        )

        if amount:

            return amount


    # =====================================================
    # 6. LAST RESORT
    #
    # Search for decimal amounts in the last part
    # of the document.
    # =====================================================

    decimal_matches = re.findall(
        r"""
        \d[\d,\s]*\.\s*\d{1,2}
        """,
        bottom_text,
        re.VERBOSE
    )

    candidates = []

    for value in decimal_matches:

        cleaned = _clean_number(
            value
        )

        if _is_valid_amount(
            cleaned
        ):

            try:

                candidates.append(
                    float(cleaned)
                )

            except ValueError:

                pass


    if candidates:

        # Usually the largest decimal value near
        # the bottom is the premium/total.
        largest = max(
            candidates
        )

        if largest.is_integer():

            return str(
                int(largest)
            )

        return (
            f"{largest:.2f}"
            .rstrip("0")
            .rstrip(".")
        )


    return ""


# =========================================================
# AMOUNT WORDS CLEANING
# =========================================================

def _clean_amount_words(text):

    if not text:

        return ""

    text = text.replace(
        "\n",
        " "
    )

    text = re.sub(
        r"\s+",
        " ",
        text
    )

    replacements = [

        (
            r"\bnd\b",
            "and"
        ),

        (
            r"\bN[dD]\b",
            "and"
        ),

        (
            r"\b8nd\b",
            "and"
        ),

    ]

    for pattern, replacement in replacements:

        text = re.sub(
            pattern,
            replacement,
            text,
            flags=re.IGNORECASE
        )

    text = re.split(
        r"Total\s+Sum\s+Insured",
        text,
        flags=re.IGNORECASE
    )[0]

    return text.strip(
        " :.-"
    )


# =========================================================
# NUMBER TO WORDS
# =========================================================

ONES = [

    "",
    "One",
    "Two",
    "Three",
    "Four",
    "Five",
    "Six",
    "Seven",
    "Eight",
    "Nine",
    "Ten",
    "Eleven",
    "Twelve",
    "Thirteen",
    "Fourteen",
    "Fifteen",
    "Sixteen",
    "Seventeen",
    "Eighteen",
    "Nineteen",

]


TENS = [

    "",
    "",
    "Twenty",
    "Thirty",
    "Forty",
    "Fifty",
    "Sixty",
    "Seventy",
    "Eighty",
    "Ninety",

]


def number_to_words(number):

    number = int(number)

    if number == 0:

        return "Zero"

    if number < 20:

        return ONES[number]

    if number < 100:

        return (
            TENS[number // 10]
            +
            (
                " "
                + ONES[number % 10]
                if number % 10
                else ""
            )
        )

    if number < 1000:

        return (
            ONES[number // 100]
            + " Hundred"
            +
            (
                " "
                + number_to_words(
                    number % 100
                )
                if number % 100
                else ""
            )
        )

    if number < 100000:

        return (
            number_to_words(
                number // 1000
            )
            + " Thousand"
            +
            (
                " "
                + number_to_words(
                    number % 1000
                )
                if number % 1000
                else ""
            )
        )

    if number < 10000000:

        return (
            number_to_words(
                number // 100000
            )
            + " Lakh"
            +
            (
                " "
                + number_to_words(
                    number % 100000
                )
                if number % 100000
                else ""
            )
        )

    return (
        number_to_words(
            number // 10000000
        )
        + " Crore"
        +
        (
            " "
            + number_to_words(
                number % 10000000
            )
            if number % 10000000
            else ""
        )
    )


# =========================================================
# GENERATE AMOUNT WORDS
# =========================================================

def _amount_to_words(amount):

    if not amount:

        return ""

    amount = str(amount)

    amount = amount.replace(
        ",",
        ""
    )

    try:

        value = float(amount)

    except ValueError:

        return ""

    rupees = int(
        value
    )

    paisa = int(
        round(
            (value - rupees) * 100
        )
    )

    if paisa == 100:

        rupees += 1

        paisa = 0

    rupee_words = number_to_words(
        rupees
    )

    if paisa:

        paisa_words = number_to_words(
            paisa
        )

        return (
            f"{rupee_words} RUPEES "
            f"and {paisa_words} Paisa Only"
        )

    return (
        f"{rupee_words} RUPEES Only"
    )


# =========================================================
# INSURER
# =========================================================

def _extract_insurer(text):

    insurer = ""

    for line in text.splitlines():

        line = line.strip()

        if len(line) < 6:

            continue

        if re.search(
            r"insurance",
            line,
            re.IGNORECASE
        ):

            insurer = re.split(
                r"\bMARINE\b",
                line,
                flags=re.IGNORECASE
            )[0].strip()

            if insurer:

                break

    return insurer


# =========================================================
# INSURED BLOCK
# =========================================================

def _extract_insured_block(text):

    lines = text.splitlines()

    block_lines = []

    label_idx = None

    for i, line in enumerate(lines):

        if re.search(
            r"name\s*and\s*address",
            line,
            re.IGNORECASE
        ):

            label_idx = i

            break


    if label_idx is None:

        for i, line in enumerate(lines):

            if re.search(
                r"of\s*insured",
                line,
                re.IGNORECASE
            ):

                label_idx = i

                break


    if label_idx is not None:

        block_lines = lines[
            label_idx:
            label_idx + 6
        ]


    return "\n".join(
        block_lines
    ).strip()


# =========================================================
# ACCEPTANCE NUMBER
# =========================================================

def _extract_acceptance_no(text):

    patterns = [

        r"""
        Acceptance\s*No[.,]?
        \s*[:\-]?\s*
        ([0-9]{4,})
        """,

        r"""
        Acceptance
        \s*No
        \s*[:\-]?\s*
        ([0-9]{4,})
        """,

    ]

    for pattern in patterns:

        value = _first(
            pattern,
            text,
            re.IGNORECASE |
            re.VERBOSE
        )

        if value:

            return value

    return ""



# =========================================================
# CUSTOM DUTY DECLARATION PARSER
# =========================================================

_OFFICE_QUALIFIER = (
    r"ICP|ICD|I\.C\.P\.?|I\.C\.D\.?|Dry\s*Port|"
    r"Integrated\s+Check\s*Post|Inland\s+Container\s+Depot"
)
_OFFICE_STOPWORDS = {
    "via", "to", "from", "at", "the", "of", "in", "by", "for", "and", "nepal", "no", "name",
}


def _extract_custom_office(text):
    """Extract the FULL customs office name exactly as written, including any
    qualifier, e.g. 'Birgunj Customs Office ICP', 'Birgunj Customs Office ICD',
    'Birgunj ICD Customs Office', 'Bhairahawa Customs Office'."""
    if not text:
        return ""

    pattern = re.compile(
        r"(?P<pre>(?:[A-Za-z][A-Za-z.&/-]*[ \t]+){0,3}?)"        # up to 3 words before
        r"(?P<core>Customs?[ \t]+Office)\b"
        r"(?:[ \t]*[-,(]?[ \t]*(?P<post>" + _OFFICE_QUALIFIER + r")\b\)?)?",
        re.IGNORECASE,
    )

    candidates = []
    for m in pattern.finditer(text):
        words = (m.group("pre") or "").split()
        # keep only the words after the last stop word ("... Nepal via Birgunj")
        for i in range(len(words) - 1, -1, -1):
            if words[i].lower().strip(".,:") in _OFFICE_STOPWORDS:
                words = words[i + 1:]
                break
        if not words:
            continue
        # "A Customs Office" is just the generic form label
        if len(words) == 1 and words[0].lower() in ("a", "an"):
            continue
        name = " ".join(words + [re.sub(r"\s+", " ", m.group("core"))])
        post = m.group("post")
        if post:
            name += " " + re.sub(r"\s+", " ", post).upper()
        name = re.sub(r"\s+", " ", name).strip(" .:-")
        qualified = bool(
            post or re.search(r"\b(" + _OFFICE_QUALIFIER + r")\b", " ".join(words), re.I)
        )
        candidates.append((qualified, name))

    if not candidates:
        return ""
    # Prefer a name that carries ICP / ICD / Dry Port, otherwise the first one found.
    for qualified, name in candidates:
        if qualified:
            return name
    return candidates[0][1]


def _extract_custom_reference(text):
    """Extract the beneficiary/creditor code and customs reference date."""
    if not text:
        return "", ""

    patterns = [
        # Layout/text layer: Customs Reference ... M 90819 26/08/2026
        r"Customs\s+Reference\s+(?:Ma\.Le\.Pa\.Fa\.No\.\s*89\s*)?"
        r"(?:\n|\s)+([Mm]\s*\d{4,})\s+(\d{2}/\d{2}/\d{4})",
        # Generic fallback anywhere in the declaration.
        r"\b([Mm]\s*\d{4,})\s+(\d{2}/\d{2}/\d{4})\b",
    ]

    for pattern in patterns:
        m = re.search(pattern, text, re.IGNORECASE | re.DOTALL)
        if m:
            code = re.sub(r"\s+", " ", m.group(1)).strip()
            return code, m.group(2)

    return "", ""


def _extract_total_declaration(text):
    """Extract ONLY the number attached to the 'Total declaration' label."""
    if not text:
        return ""

    # The PDF text layer keeps the accounting section in reading order:
    # Total declaration ... 560,936.00 ... NPR.
    patterns = [
        r"Total\s+declaration\s*[:\-]?\s*"
        r"(?:N\s*P\s*R\s*)?([0-9][0-9,\s]*\.[0-9]{2})",
        # Allow intervening labels/whitespace caused by PDF extraction.
        r"Total\s+declaration.*?([0-9][0-9,\s]*\.[0-9]{2})\s*N?P?R?",
    ]

    for pattern in patterns:
        m = re.search(pattern, text, re.IGNORECASE | re.DOTALL)
        if m:
            value = _clean_number(m.group(1))
            if _is_valid_amount(value):
                return value

    # Layout-independent fallback: locate the label and inspect a generous
    # window, while preferring the largest monetary figure near that label.
    m = re.search(r"Total\s+declaration", text, re.IGNORECASE)
    if m:
        chunk = text[m.start():m.start() + 800]
        candidates = []
        for raw in re.findall(r"\d[\d,\s]*\.\d{2}", chunk):
            value = _clean_number(raw)
            if _is_valid_amount(value):
                candidates.append(value)
        if candidates:
            return max(candidates, key=lambda x: float(x))

    return ""


def _extract_importer(text):
    """Extract field 8 Importer without pulling the importer number/date."""
    if not text:
        return ""

    # With pdfplumber layout=True the importer is directly below field 8.
    m = re.search(
        r"\b8\s+Importer\b.*?\n\s*([^\n]+?)\s+X\s*$",
        text,
        re.IGNORECASE | re.MULTILINE,
    )
    if m:
        value = m.group(1).strip()
        # Remove the importer number if it shares the same line.
        value = re.sub(r"\s+No\.\s*\d+", "", value, flags=re.I)
        if value:
            return value

    # More tolerant fallback: take the first line after the Importer label
    # that looks like a company name and is not the registration number.
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if re.search(r"\b8\s+Importer\b", line, re.I):
            for candidate in lines[i:i + 6]:
                candidate = re.sub(r"\s+", " ", candidate).strip()
                candidate = re.sub(r"^.*?\bNo\.\s*\d+\s+", "", candidate, flags=re.I)
                if re.search(r"Pvt|Private|Ltd|Limited|Industr|Company", candidate, re.I):
                    candidate = re.sub(r"\s+X\s*$", "", candidate, flags=re.I).strip()
                    return candidate

    return ""


def parse_custom_duty_form(path):
    """
    Parse the Nepal Customs Declaration used for a Custom Office payment.

    For the supplied P PLAST 90819 declaration the source values are:
      Customs office: Bhairahawa Customs Office
      Beneficiary code: M 90819
      Customs date: 26/08/2026
      Importer: Panchakanya Plast Pvt. Ltd.
      Total declaration: 560,936.00

    The HBL transaction date is intentionally generated separately by app.py
    from today's computer date.
    """
    text = _normalize_text(_extract_text(path))
    data = {"raw_text": text}

    data["customs_office"] = _extract_custom_office(text)
    data["beneficiary_code"], data["customs_date"] = _extract_custom_reference(text)
    data["insured_raw"] = _extract_importer(text)
    data["total_amount"] = _extract_total_declaration(text)
    data["amount_words"] = _amount_to_words(data["total_amount"]) if data["total_amount"] else ""
    data["issue_date"] = _today_date()
    data["acceptance_no"] = ""
    data["insurer_raw"] = data["customs_office"]

    # If the PDF text layer is unexpectedly incomplete, OCR the document once
    # more and fill only fields that were missing. This avoids replacing good
    # text-layer values with noisier OCR values.
    if not all([
        data["customs_office"],
        data["beneficiary_code"],
        data["customs_date"],
        data["insured_raw"],
        data["total_amount"],
    ]):
        try:
            ocr_text = _normalize_text(_ocr_pdf(path))
            if not data["customs_office"]:
                data["customs_office"] = _extract_custom_office(ocr_text)
            if not data["beneficiary_code"] or not data["customs_date"]:
                code, cdate = _extract_custom_reference(ocr_text)
                data["beneficiary_code"] = data["beneficiary_code"] or code
                data["customs_date"] = data["customs_date"] or cdate
            if not data["insured_raw"]:
                data["insured_raw"] = _extract_importer(ocr_text)
            if not data["total_amount"]:
                data["total_amount"] = _extract_total_declaration(ocr_text)
            if data["total_amount"] and not data["amount_words"]:
                data["amount_words"] = _amount_to_words(data["total_amount"])
            data["raw_text"] += "\n\n--- OCR FALLBACK ---\n" + ocr_text
        except Exception:
            pass

    return data

# =========================================================
# MAIN PARSER
# =========================================================

def parse_insurance_form(path):

    # =====================================================
    # EXTRACT TEXT
    # =====================================================

    text = _extract_text(
        path
    )

    text = _normalize_text(
        text
    )


    data = {}


    # =====================================================
    # INSURER
    # =====================================================

    data["insurer_raw"] = (
        _extract_insurer(
            text
        )
    )


    # =====================================================
    # INSURED
    # =====================================================

    data["insured_raw"] = (
        _extract_insured_block(
            text
        )
    )


    # =====================================================
    # DATE
    # =====================================================

    # NEVER OCR the date.
    data["issue_date"] = (
        _today_date()
    )


    # =====================================================
    # TOTAL AMOUNT
    # =====================================================

    total_amount = (
        _extract_total_amount(
            text
        )
    )

    data["total_amount"] = (
        total_amount
    )


    # =====================================================
    # AMOUNT WORDS
    # =====================================================

    if total_amount:

        data["amount_words"] = (
            _amount_to_words(
                total_amount
            )
        )

    else:

        words = _first(
            r"""
            Total\s*
            Premium\s*
            In\s*
            Words
            \s*[:\-]?\s*
            (.+?)
            (?:
                Total\s*
                Sum\s*
                Insured
                |
                $
            )
            """,
            text,
            re.IGNORECASE |
            re.VERBOSE |
            re.DOTALL
        )

        data["amount_words"] = (
            _clean_amount_words(
                words
            )
        )


    # =====================================================
    # ACCEPTANCE NUMBER
    # =====================================================

    data["acceptance_no"] = (
        _extract_acceptance_no(
            text
        )
    )


    # =====================================================
    # RAW TEXT
    # =====================================================

    data["raw_text"] = text


    return data


# =========================================================
# COMMAND LINE TEST
# =========================================================

if __name__ == "__main__":

    import sys
    import json

    if len(sys.argv) < 2:

        print(
            "Usage:"
        )

        print(
            "python parse_insurance.py yourfile.pdf"
        )

        sys.exit(1)


    result = parse_insurance_form(
        sys.argv[1]
    )


    print(
        json.dumps(
            result,
            indent=2,
            ensure_ascii=False
        )
    )