"""Pattern-based extraction for the Investigate module.

This is HEURISTIC text matching. It finds candidates, it does not verify facts.
Every result must be checked against the source document before it is relied on.
"""
import re
from datetime import date

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
URL_RE = re.compile(r"https?://[^\s<>\"']+")
IPV4_RE = re.compile(
    r"\b(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)\b"
)
ISO_DATE_RE = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")

SNIPPET_MAX = 160


def _unique_sorted(values: list[str]) -> list[str]:
    return sorted(set(values))


def extract_entities(text: str) -> dict[str, list[str]]:
    """Return unique emails, URLs and IPv4 addresses found in the text."""
    return {
        "emails": _unique_sorted(EMAIL_RE.findall(text)),
        "urls": _unique_sorted(URL_RE.findall(text)),
        "ip_addresses": _unique_sorted(IPV4_RE.findall(text)),
    }


def extract_timeline(text: str) -> list[dict[str, str]]:
    """Find ISO dates (YYYY-MM-DD) that are real calendar dates, sorted oldest first.

    Each entry carries the line the date appeared on, trimmed, so the reader has context.
    Invalid dates such as 2026-02-30 are skipped.
    """
    found: list[tuple[str, str]] = []
    for line in text.splitlines():
        for match in ISO_DATE_RE.finditer(line):
            year, month, day = (int(p) for p in match.groups())
            try:
                date(year, month, day)
            except ValueError:
                continue
            snippet = line.strip()
            if len(snippet) > SNIPPET_MAX:
                snippet = snippet[: SNIPPET_MAX - 1] + "…"
            found.append((match.group(0), snippet))
    found.sort(key=lambda item: item[0])
    return [{"date": d, "snippet": s} for d, s in found]
