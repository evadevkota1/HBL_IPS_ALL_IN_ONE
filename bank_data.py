"""
Parses Bank_AC_Numbers.xlsx into a structured lookup:
  - COMPANIES: list of {section, bank, branch, name, account, note}
  - INSURANCE: list of {idx, insurer, account, bank, branch}

Sections that look like "1. Himalayan Bank(patan)" become bank/branch pairs.
The special "*INSURANCE" section has a two-row pattern:
    (idx, insurer_name, account, ...)
    (None, "HBL Bank \\ Thamel", ...)
where the second row names the paying bank + branch for that insurer.
"""
import re
import openpyxl

EXCEL_PATH = "bank_ac_numbers.xlsx"

SECTION_RE = re.compile(r"^\s*\*?\s*\d*\.?\s*(.+?)\s*\(([^)]+)\)\s*$")


def _split_bank_branch(header):
    """'1. Himalayan Bank(patan)' -> ('Himalayan Bank', 'patan')"""
    header = header.strip()
    m = SECTION_RE.match(header)
    if m:
        return m.group(1).strip(), m.group(2).strip()
    return header, ""


def load_bank_data(path=EXCEL_PATH):
    wb = openpyxl.load_workbook(path, data_only=True)
    ws = wb["Sheet1"]
    rows = list(ws.iter_rows(values_only=True))

    companies = []
    insurance = []

    current_section = None
    current_bank, current_branch = None, None
    in_insurance_section = False

    i = 0
    n = len(rows)
    while i < n:
        row = rows[i]
        idx, col_b, col_c, col_d = row[0], row[1], row[2], row[3]

        # Section header rows: col A is None/blank-ish AND col B is a text label
        # that is not itself a company+account row (no numeric account in col C)
        is_header = (
            isinstance(col_b, str)
            and col_b.strip() != ""
            and (col_c is None or (isinstance(col_c, str) and not any(ch.isdigit() for ch in col_c)))
            and (idx is None or isinstance(idx, str))
        )

        if is_header and ("bank" in col_b.lower() or col_b.strip().startswith("*")):
            current_section = col_b.strip()
            if "insurance" in col_b.lower() and col_b.strip().startswith("*"):
                in_insurance_section = True
                current_bank, current_branch = None, None
            else:
                in_insurance_section = False
                current_bank, current_branch = _split_bank_branch(col_b)
            i += 1
            continue

        if in_insurance_section:
            if isinstance(idx, int) and isinstance(col_b, str) and col_c:
                insurer_name = col_b.strip()
                account = str(col_c).strip()
                bank, branch = "", ""
                # look ahead: the next row usually holds "HBL Bank \ Thamel" style info
                if i + 1 < n:
                    nxt = rows[i + 1]
                    if nxt[0] is None and isinstance(nxt[1], str) and nxt[1].strip():
                        info = nxt[1].strip()
                        parts = re.split(r"[\\/]", info)
                        bank = parts[0].strip()
                        branch = parts[1].strip() if len(parts) > 1 else ""
                        i += 1  # consume the info row
                insurance.append({
                    "idx": idx,
                    "insurer": insurer_name,
                    "account": account,
                    "bank": bank,
                    "branch": branch,
                })
            i += 1
            continue

        # Regular company/account rows within a bank section
        if current_bank and isinstance(col_b, str) and col_b.strip() and col_c:
            name = col_b.strip()
            account = str(col_c).strip()
            note = col_d.strip() if isinstance(col_d, str) else ""
            companies.append({
                "section": current_section,
                "bank": current_bank,
                "branch": current_branch,
                "name": name,
                "account": account,
                "note": note,
            })

        i += 1

    return {
        "companies": companies,
        "insurance": insurance,
        "accounts": load_all_accounts(path),
    }


# ---------------------------------------------------------------------------
# ALL ACCOUNTS  (used by Self Transfer: any account -> any account)
# ---------------------------------------------------------------------------
NUMBERED_SECTION_RE = re.compile(r"^\s*\d+\s*\.")
NOISE_WORDS = ("swift", "ifs", "ifc", "ifsc", "strand road", "kolkata-1")


def _clean_account(value):
    """'0110045557800015 (Current)' -> ('0110045557800015', 'Current'); '1700...=' -> '1700...'"""
    text = str(value).strip()
    note = ""
    m = re.search(r"\(([^)]*)\)", text)
    if m:
        note = m.group(1).strip()
        text = text.replace(m.group(0), "")
    text = text.replace("=", "").strip()
    return text, note


def _split_bank_info(info):
    """'Everest Bank \\ Pulchwok' -> ('Everest Bank', 'Pulchwok')"""
    parts = [p.strip() for p in re.split(r"[\\/]", info) if p.strip()]
    bank = parts[0] if parts else info.strip()
    branch = parts[1] if len(parts) > 1 else ""
    return bank, branch


def load_all_accounts(path=EXCEL_PATH):
    """Every account written in the banking Excel, as a flat list of
    {name, bank, branch, account, note, group}. `group` is 'Company',
    'Insurance' or 'Other' (Trimurti, logistics parties, etc.)."""
    wb = openpyxl.load_workbook(path, data_only=True)
    ws = wb["Sheet1"]
    rows = list(ws.iter_rows(values_only=True))
    n = len(rows)

    out = []
    seen = set()

    def add(name, bank, branch, account, note, group):
        account, extra = _clean_account(account)
        if not account or not name:
            return
        key = account  # account numbers are unique
        if key in seen:
            return
        seen.add(key)
        out.append({
            "name": re.sub(r"\s+", " ", name).strip(),
            "bank": (bank or "").strip(),
            "branch": (branch or "").strip(),
            "account": account,
            "note": (note or extra or "").strip(),
            "group": group,
        })

    mode = "bank"
    bank, branch = "", ""
    last_name = ""
    party = ""
    i = 0
    while i < n:
        idx, b, c, d = rows[i][0], rows[i][1], rows[i][2], rows[i][3]
        b_txt = b.strip() if isinstance(b, str) else ""
        has_acct = c is not None and str(c).strip() != ""

        # ---- section headers -------------------------------------------
        if b_txt and not has_acct and (idx is None or isinstance(idx, str)):
            if NUMBERED_SECTION_RE.match(b_txt):
                mode = "bank"
                bank, branch = _split_bank_branch(b_txt)
                bank = re.sub(r"^\s*\d+\s*\.\s*", "", bank).strip()
                last_name = ""
                i += 1
                continue
            if b_txt.startswith("*"):
                if "insurance" in b_txt.lower():
                    mode = "insurance"
                else:
                    mode = "other"
                    party = b_txt.lstrip("* ").strip()
                i += 1
                continue

        # ---- numbered bank sections ------------------------------------
        if mode == "bank":
            if has_acct:
                name = b_txt or last_name
                if b_txt:
                    last_name = b_txt
                add(name, bank, branch, c, d if isinstance(d, str) else "", "Company")
            i += 1
            continue

        # ---- insurance block -------------------------------------------
        if mode == "insurance":
            if isinstance(idx, int) and b_txt and has_acct:
                bnk, brn = "", ""
                if i + 1 < n:
                    nxt = rows[i + 1]
                    if nxt[0] is None and isinstance(nxt[1], str) and nxt[1].strip() and not nxt[2]:
                        bnk, brn = _split_bank_info(nxt[1])
                        i += 1
                add(b_txt, bnk, brn, c, "", "Insurance")
            i += 1
            continue

        # ---- everything else (Trimurti, Bhawani, logistics ... ) --------
        low = b_txt.lower()
        if has_acct:
            if "bank" in low:
                # bank line under the current party
                bnk, brn = _split_bank_info(b_txt)
                add(party, bnk, brn, c, "", "Other")
            else:
                # the party's own name carries the account; bank is on the next line.
                # A line like 'MODEL TOWN 1,DELHI' is just an address -> keep the party name.
                if "," not in b_txt or not party:
                    party = b_txt
                bnk, brn = "", ""
                if i + 1 < n:
                    nxt = rows[i + 1]
                    nb = nxt[1].strip() if isinstance(nxt[1], str) else ""
                    if nxt[0] is None and nb and not nxt[2] and "bank" in nb.lower():
                        bnk, brn = _split_bank_info(nb)
                        i += 1
                add(party, bnk, brn, c, "", "Other")
        elif b_txt:
            m = re.match(r"^(.*?)\s{2,}(\d{8,})\s*$", b_txt)  # 'NAME      1130100001227201'
            if m:
                party = m.group(1).strip()
                bnk, brn = "", ""
                if i + 1 < n:
                    nxt = rows[i + 1]
                    nb = nxt[1].strip() if isinstance(nxt[1], str) else ""
                    if nxt[0] is None and nb and not nxt[2] and "bank" in nb.lower():
                        bnk, brn = _split_bank_info(nb)
                        i += 1
                add(party, bnk, brn, m.group(2), "", "Other")
            elif any(w in low for w in NOISE_WORDS):
                pass
            elif "bank" in low or "branch" in low:
                pass  # stray bank/address line with no account
            else:
                party = b_txt
        i += 1

    return out


if __name__ == "__main__":
    import json
    data = load_bank_data()
    print(f"companies: {len(data['companies'])}  insurance: {len(data['insurance'])}")
    print(json.dumps(data["insurance"], indent=2))
    print("--- sample companies ---")
    for c in data["companies"][:15]:
        print(c)
