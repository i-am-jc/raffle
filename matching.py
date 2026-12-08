"""Similarity matching to catch duplicate or mistyped names."""
import unicodedata
from difflib import SequenceMatcher

THRESHOLD = 0.8


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    return " ".join("".join(c if c.isalnum() else " " for c in text.lower()).split())


def similarity(first_a: str, last_a: str, first_b: str, last_b: str) -> float:
    """Best ratio of 'first last' against 'first last' and the swapped 'last first'."""
    a = normalize(f"{first_a} {last_a}")
    forward = normalize(f"{first_b} {last_b}")
    swapped = normalize(f"{last_b} {first_b}")
    return max(
        SequenceMatcher(None, a, forward).ratio(),
        SequenceMatcher(None, a, swapped).ratio(),
    )


def find_similar(first: str, last: str, others, threshold: float = THRESHOLD) -> list[dict]:
    """`others` is an iterable of rows/dicts with id, first_name, last_name.

    Returns matches at or above `threshold`, best first.
    """
    matches = []
    for o in others:
        score = similarity(first, last, o["first_name"], o["last_name"])
        if score >= threshold:
            matches.append({
                "id": o["id"],
                "name": f"{o['first_name']} {o['last_name']}",
                "score": round(score * 100),
            })
    return sorted(matches, key=lambda m: -m["score"])
