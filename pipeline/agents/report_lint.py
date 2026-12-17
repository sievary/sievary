"""Lint a maintainer report against docs/report-template.md (G7)."""

import re
import sys

BUDGET = 250
SECTIONS = ["Reproducer", "Expected", "Why this is a bug", "Impact", "Cause", "Fix", "Related"]
HYPE = ["critical", "severe", "serious", "major", "alarming", "dangerous", "catastrophic", "significant flaw",
        "i believe", "clearly", "obviously", "simply", "robust", "comprehensive", "delve"]
FENCE = re.compile(r"```.*?```", re.S)
DETAILS = re.compile(r"<details>.*?</details>", re.S)
COMMENT = re.compile(r"<!--.*?-->", re.S)
DISCLOSURE = re.compile(r"<sub>.*?</sub>", re.S)


def prose(text: str) -> str:
    for pattern in (FENCE, DETAILS, COMMENT, DISCLOSURE):
        text = pattern.sub(" ", text)
    return text


def prose_words(text: str) -> int:
    return len(re.findall(r"[A-Za-z0-9][A-Za-z0-9'’\-./]*", prose(text)))


def first_code_block(text: str, after: str) -> str:
    idx = text.find(after)
    if idx < 0:
        return ""
    m = re.search(r"```[a-zA-Z]*\n(.*?)```", text[idx:], re.S)
    return m[1] if m else ""


def lint(text: str) -> list[dict]:
    out = []
    words = prose_words(text)
    out.append({"rule": "budget", "ok": words <= BUDGET, "detail": f"{words} prose words (limit {BUDGET})"})
    positions = [text.find(f"**{s}") for s in SECTIONS]
    missing = [s for s, p in zip(SECTIONS, positions) if p < 0]
    ordered = all(a < b for a, b in zip([p for p in positions if p >= 0], [p for p in positions if p >= 0][1:]))
    out.append({"rule": "sections", "ok": not missing and ordered, "detail": ("missing: " + ", ".join(missing)) if missing else ("ok" if ordered else "out of order")})
    code = first_code_block(text, "**Reproducer")
    lines = [ln for ln in code.splitlines() if ln.strip()]
    out.append({"rule": "reproducer_lines", "ok": 0 < len(lines) <= 20, "detail": f"{len(lines)} non-empty lines"})
    lower = prose(text).lower()
    found = [w for w in HYPE if re.search(rf"\b{re.escape(w)}\b", lower)]
    out.append({"rule": "no_hype", "ok": not found, "detail": ", ".join(found) or "ok"})
    fp = re.findall(r"\b(I|we|We|our|Our)\b", prose(text))
    out.append({"rule": "no_first_person_ai", "ok": not fp, "detail": ", ".join(sorted(set(fp))) or "ok"})
    out.append({"rule": "disclosure", "ok": bool(DISCLOSURE.search(text)) and "Found with" in text, "detail": "disclosure line present" if DISCLOSURE.search(text) else "missing <sub> disclosure"})
    return out


if __name__ == "__main__":
    report = open(sys.argv[1]).read()
    results = lint(report)
    for item in results:
        print(("ok  " if item["ok"] else "FAIL") + f"  {item['rule']}: {item['detail']}")
    raise SystemExit(0 if all(i["ok"] for i in results) else 1)
