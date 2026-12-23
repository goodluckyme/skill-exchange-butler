"""Scan skill text for hardcoded secrets and private paths before exchange."""
import re

PATTERNS = [
    ("api-key-like", re.compile(r"\b(sk|pk|api|key|token)[-_][A-Za-z0-9]{16,}\b", re.I)),
    ("bearer", re.compile(r"Bearer\s+[A-Za-z0-9._-]{16,}")),
    ("private-path", re.compile(r"(/home/[^/\s]+|C:\\\\Users\\\\[^\\\s]+)")),
    ("password-assignment", re.compile(r"(password|passwd|secret)\s*[:=]\s*\S+", re.I)),
]


def scan(text: str) -> list[dict]:
    findings = []
    for name, pat in PATTERNS:
        for m in pat.finditer(text):
            findings.append({"kind": name, "match": m.group(0)[:8] + "…"})
    return findings


def is_clean(text: str) -> bool:
    return not scan(text)
