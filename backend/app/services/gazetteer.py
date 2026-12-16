"""Canonical commodity / market names with Kannada and English aliases.

Used by query understanding (entity extraction) and by ingestion (to add the
Kannada names into the embedded text so Kannada questions match English records).
Extend these dictionaries as more crops and APMC yards are onboarded.
"""

# canonical English name -> (Kannada name, extra aliases)
COMMODITIES: dict[str, tuple[str, list[str]]] = {
    "Tomato": ("ಟೊಮೆಟೊ", ["ಟೊಮ್ಯಾಟೊ", "tomatoes"]),
    "Onion": ("ಈರುಳ್ಳಿ", ["ಉಳ್ಳಾಗಡ್ಡಿ", "onions"]),
    "Potato": ("ಆಲೂಗಡ್ಡೆ", ["potatoes"]),
    "Arecanut": ("ಅಡಿಕೆ", ["areca", "areca nut", "betel nut", "arecanut(betelnut/supari)"]),
    "Paddy": ("ಭತ್ತ", ["rice paddy", "paddy(dhan)(common)"]),
    "Ragi": ("ರಾಗಿ", ["finger millet"]),
    "Maize": ("ಮೆಕ್ಕೆಜೋಳ", ["corn", "ಮೆಕ್ಕೆ ಜೋಳ"]),
    "Jowar": ("ಜೋಳ", ["sorghum", "jowar(sorghum)"]),
    "Cotton": ("ಹತ್ತಿ", []),
    "Coconut": ("ತೆಂಗಿನಕಾಯಿ", ["ತೆಂಗು", "copra"]),
    "Dry Chillies": ("ಒಣ ಮೆಣಸಿನಕಾಯಿ", ["ಮೆಣಸಿನಕಾಯಿ", "chilli", "chillies", "red chilli"]),
    "Groundnut": ("ಶೇಂಗಾ", ["ನೆಲಗಡಲೆ", "peanut", "ಕಡಲೆಕಾಯಿ"]),
    "Tur": ("ತೊಗರಿ", ["arhar", "pigeon pea", "tur(arhar)", "toor"]),
    "Bengal Gram": ("ಕಡಲೆ", ["chana", "gram", "chickpea", "bengal gram(gram)(whole)"]),
    "Sunflower": ("ಸೂರ್ಯಕಾಂತಿ", []),
    "Banana": ("ಬಾಳೆಹಣ್ಣು", ["ಬಾಳೆ"]),
    "Ginger": ("ಶುಂಠಿ", ["ginger(green)"]),
    "Cabbage": ("ಎಲೆಕೋಸು", ["ಕ್ಯಾಬೇಜ್"]),
    "Brinjal": ("ಬದನೆಕಾಯಿ", ["ಬದನೆ", "eggplant"]),
}

# canonical English market -> (Kannada name, district, extra aliases)
MARKETS: dict[str, tuple[str, str, list[str]]] = {
    "Davangere": ("ದಾವಣಗೆರೆ", "Davangere", ["davanagere", "davanagare"]),
    "Bengaluru": ("ಬೆಂಗಳೂರು", "Bengaluru Urban", ["bangalore", "yeshwanthpur"]),
    "Hubballi": ("ಹುಬ್ಬಳ್ಳಿ", "Dharwad", ["hubli", "hubli (amaragol)"]),
    "Shivamogga": ("ಶಿವಮೊಗ್ಗ", "Shivamogga", ["shimoga"]),
    "Mysuru": ("ಮೈಸೂರು", "Mysuru", ["mysore"]),
    "Belagavi": ("ಬೆಳಗಾವಿ", "Belagavi", ["belgaum"]),
    "Hassan": ("ಹಾಸನ", "Hassan", []),
    "Tumakuru": ("ತುಮಕೂರು", "Tumakuru", ["tumkur"]),
    "Chitradurga": ("ಚಿತ್ರದುರ್ಗ", "Chitradurga", []),
    "Haveri": ("ಹಾವೇರಿ", "Haveri", []),
    "Ballari": ("ಬಳ್ಳಾರಿ", "Ballari", ["bellary"]),
    "Raichur": ("ರಾಯಚೂರು", "Raichur", []),
    "Kalaburagi": ("ಕಲಬುರಗಿ", "Kalaburagi", ["gulbarga"]),
    "Vijayapura": ("ವಿಜಯಪುರ", "Vijayapura", ["bijapur"]),
    "Mangaluru": ("ಮಂಗಳೂರು", "Dakshina Kannada", ["mangalore"]),
    "Mandya": ("ಮಂಡ್ಯ", "Mandya", []),
    "Kolar": ("ಕೋಲಾರ", "Kolar", []),
    "Chikkamagaluru": ("ಚಿಕ್ಕಮಗಳೂರು", "Chikkamagaluru", ["chikmagalur"]),
}

# Intent keywords (Kannada stems work as substrings because Kannada is agglutinative)
INTENT_KEYWORDS: dict[str, list[str]] = {
    "auction": ["ಹರಾಜು", "auction", "timing", "ಸಮಯ", "ಯಾವಾಗ", "when does", "opens"],
    "arrival": ["ಆವಕ", "ಆವಕದ", "ಬಂದಿದೆ", "arrival", "arrivals", "quantity", "supply"],
    "scheme": [
        "ಯೋಜನೆ", "ಸಬ್ಸಿಡಿ", "ಸಹಾಯಧನ", "ಸಾಲ", "ವಿಮೆ", "ಪಿಂಚಣಿ", "ಅರ್ಹತೆ", "ಅರ್ಜಿ", "ಪ್ರಯೋಜನ", "ದಾಖಲೆ", "ವಿದ್ಯಾರ್ಥಿ ವೇತನ",
        "scheme", "subsidy", "loan", "insurance", "pension", "eligib", "how to apply", "apply for",
        "benefit", "documents required", "scholarship", "government help", "yojana", "yojane",
    ],
    "notice": ["ಸೂಚನೆ", "ಪ್ರಕಟಣೆ", "notice", "circular", "announcement"],
    "cultivation": [
        "cultivation", "grow", "growing", "sowing", "planting", "seed", "spacing",
        "ಬೆಳೆಸ", "ಬೆಳೆ", "ಬಿತ್ತನೆ", "ನೆಡು", "ಬೆಳೆ ಸಲಹೆ",
    ],
    "fertilizer": [
        "fertilizer", "fertilisers", "manure", "nutrient", "npk", "urea",
        "ಗೊಬ್ಬರ", "ರಸಗೊಬ್ಬರ", "ಸೇವನ", "ಯೂರಿಯಾ",
    ],
    "pest": [
        "pest", "disease", "insect", "fungus", "blight", "aphid", "borer",
        "ಕೀಟ", "ರೋಗ", "ಹುಳು", "ಬೊರರ್", "ಅಫಿಡ್",
    ],
    "price": ["ಬೆಲೆ", "ದರ", "ರೇಟ್", "price", "rate", "cost", "worth", "how much", "ಎಷ್ಟು"],
}

ASPECT_KEYWORDS: dict[str, list[str]] = {
    "eligibility": ["eligib", "who can", "who is", "qualif", "ಅರ್ಹ", "ಯಾರು"],
    "apply": ["apply", "application", "register", "enrol", "how to get", "how do i", "ಅರ್ಜಿ", "ಹೇಗೆ", "ನೋಂದ"],
    "documents": ["document", "papers", "ದಾಖಲೆ"],
    "benefits": ["benefit", "amount", "how much", "subsidy", "get under", "ಪ್ರಯೋಜನ", "ಸೌಲಭ್ಯ", "ಸಹಾಯಧನ", "ಎಷ್ಟು ಸಿಗ"],
}

DATE_KEYWORDS: dict[int, list[str]] = {
    0: ["ಇಂದು", "ಇವತ್ತು", "today", "now", "current"],
    -1: ["ನಿನ್ನೆ", "yesterday"],
    1: ["ನಾಳೆ", "tomorrow"],
}


def commodity_kn(name: str | None) -> str | None:
    return COMMODITIES[name][0] if name in COMMODITIES else None


def market_kn(name: str | None) -> str | None:
    return MARKETS[name][0] if name in MARKETS else None


def canonical_commodity(raw: str | None) -> str | None:
    """Map free text from an external feed to a canonical commodity name."""
    if not raw:
        return None
    low = raw.strip().lower()
    for canon, (kn, aliases) in COMMODITIES.items():
        if low == canon.lower() or low == kn or low in [a.lower() for a in aliases]:
            return canon
    for canon, (_, aliases) in COMMODITIES.items():
        if canon.lower() in low or any(a.lower() in low for a in aliases if a.isascii()):
            return canon
    return raw.strip().title()


def canonical_market(raw: str | None) -> str | None:
    if not raw:
        return None
    low = raw.strip().lower()
    for canon, (kn, _district, aliases) in MARKETS.items():
        if low == canon.lower() or low == kn or low in [a.lower() for a in aliases]:
            return canon
    return raw.strip().title()
