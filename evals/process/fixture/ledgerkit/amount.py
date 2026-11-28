"""Parse and format money amounts written by people."""


def parse_amount(text: str) -> int:
    """Return the amount in yen. Accepts "1,200", "1200円", " 300 "."""
    cleaned = text.strip().replace(",", "").rstrip("円")
    return int(cleaned)


def format_amount(value: int) -> str:
    return f"{value:,}円"
