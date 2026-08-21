import hashlib
import json
import re
from typing import Any
from urllib.parse import urljoin

ABBREVIATIONS = {
    "street": "st",
    "avenue": "ave",
    "road": "rd",
    "boulevard": "blvd",
    "drive": "dr",
    "lane": "ln",
    "court": "ct",
    "circle": "cir",
    "highway": "hwy",
    "north": "n",
    "south": "s",
    "east": "e",
    "west": "w",
    "suite": "ste",
}

def clean_text(value: Any) -> str:
    if value is None:
        return ""
    return re.sub(r"\s+", " ", str(value)).strip()

def normalize_text(value: Any) -> str:
    s = clean_text(value).lower()
    s = s.replace("&", " and ")
    s = re.sub(r"[^a-z0-9\s]", " ", s)
    tokens = [ABBREVIATIONS.get(t, t) for t in s.split()]
    return " ".join(tokens)

def normalize_name(value: Any) -> str:
    s = normalize_text(value)
    # These generic words are weak matching evidence.
    drop = {
        "senior", "living", "healthcare", "health", "care",
        "center", "centre", "community", "communities",
        "rehabilitation", "rehab", "nursing"
    }
    tokens = [t for t in s.split() if t not in drop]
    return " ".join(tokens) or s

def normalize_zip(value: Any) -> str:
    s = clean_text(value)
    m = re.search(r"\b(\d{5})\b", s)
    return m.group(1) if m else s

def street_number(address: Any) -> str:
    m = re.match(r"\s*(\d+[A-Za-z]?)\b", clean_text(address))
    return m.group(1).lower() if m else ""

def stable_hash(*parts: Any) -> str:
    raw = json.dumps(parts, sort_keys=True, default=str, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()

def absolute_url(base: str, href: str) -> str:
    return urljoin(base.rstrip("/") + "/", href)
