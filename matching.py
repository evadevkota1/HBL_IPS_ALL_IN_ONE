import re
from difflib import SequenceMatcher


def _norm(s):
    s = s.upper()
    s = re.sub(r"[^A-Z0-9 ]", " ", s)
    s = re.sub(r"\b(PVT|PRIVATE|LTD|LIMITED|LTD\.|CO|COMPANY|INC|P|L)\b", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def score(a, b):
    return SequenceMatcher(None, _norm(a), _norm(b)).ratio()


def best_matches(query, candidates, key, n=3):
    """candidates: list of dicts; key: field name to compare against query."""
    if not query:
        return []
    scored = [(score(query, c[key]), c) for c in candidates]
    scored.sort(key=lambda t: t[0], reverse=True)
    return scored[:n]


def best_insurer_match(query, insurance_list):
    return best_matches(query, insurance_list, "insurer", n=3)


def best_company_match(query, companies, prefer_bank_substring="himalayan"):
    matches = best_matches(query, companies, "name", n=8)
    # prefer HBL matches (this tool fills HBL's own NCHL-IPS form) but keep others as fallback
    matches.sort(key=lambda t: (prefer_bank_substring not in t[1]["bank"].lower(), -t[0]))
    return matches[:3]


def best_company_match_in_block(block_text, companies, prefer_bank_substring="himalayan"):
    """The 'insured' field of a marine policy is often a multi-line block (financing
    bank, address, actual company, address). Instead of matching the whole block as one
    string, score each candidate by how much of its name shows up anywhere in the block."""
    block_words = set(_norm(block_text).split())
    scored = []
    for c in companies:
        cand_words = _norm(c["name"]).split()
        if not cand_words:
            continue
        overlap = sum(1 for w in cand_words if w in block_words)
        frac = overlap / len(cand_words)
        # small tie-breaker bonus from overall sequence similarity
        bonus = score(block_text, c["name"]) * 0.1
        scored.append((frac + bonus, c))
    scored.sort(key=lambda t: t[0], reverse=True)
    top = scored[:8]
    top.sort(key=lambda t: (prefer_bank_substring not in t[1]["bank"].lower(), -t[0]))
    return top[:3]
