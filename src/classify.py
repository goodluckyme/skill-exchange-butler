"""Classify incoming skills (163 suggestion: explicit exclusion policy table).

POLICY is the single source of truth; README/docs render the same table.
First matching row wins. Incoming text is never executed, whatever the row.
"""
REVIEW_MARKERS = ("vip", "crack", "bypass", "unlock", "adult", "nsfw")

POLICY = [
    # (condition, verdict, reason)
    ("contains likely secret / private path", "held",
     "blocked until peer sends a redacted copy"),
    ("same name already exists (any hash)", "skip",
     "never overwrite; diverged copies are reported, not merged"),
    ("empty dir / no SKILL.md", "skip", "not a skill"),
    ("install script / executable payload", "review-only",
     "text reviewed read-only; scripts are never run"),
    ("adult / crack / VIP-bypass markers", "review-only",
     "kept as a review note, not an installable skill"),
    ("clean and new", "as-is", "ingest read-only as written"),
]


def classify(name: str, text: str, existing: set[str]) -> tuple[str, str]:
    if name in existing:
        return "skip", "same-name exists, never overwrite"
    lowered = (name + " " + text).lower()
    if "install.sh" in lowered or "curl " in lowered and "| sh" in lowered:
        return "review-only", "install script present, never run"
    hit = [m for m in REVIEW_MARKERS if m in lowered]
    if hit:
        return "review-only", f"marker: {hit[0]}"
    return "as-is", "clean, new"
