"""Rewrite backend/.env so it has exactly ONE DATABASE_URL -> recruitment_ai.
Handles UTF-8 / UTF-16 / ANSI files and removes every duplicate line.

Usage:  cd backend  ->  python fix_env.py
"""
from pathlib import Path

ENV = Path(__file__).resolve().parent / ".env"
TARGET = "DATABASE_URL=postgresql+psycopg2://postgres:postgres@127.0.0.1:5432/recruitment_ai"

raw = ENV.read_bytes()
if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
    text = raw.decode("utf-16")
elif raw[:2] == b"\xef\xbb\xbf":
    text = raw.decode("utf-8-sig")
else:
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        text = raw.decode("cp1252", errors="ignore")

print("BEFORE - DATABASE_URL lines:")
for line in text.replace("\r\n", "\n").split("\n"):
    if "DATABASE_URL" in line:
        print("   ", line)

lines = text.replace("\r\n", "\n").split("\n")
keep = [l for l in lines if not l.strip().upper().startswith("DATABASE_URL")]
while keep and not keep[0].strip():
    keep.pop(0)
while keep and not keep[-1].strip():
    keep.pop()
keep.append(TARGET)

ENV.write_text("\n".join(keep) + "\n", encoding="utf-8")

print("AFTER  - DATABASE_URL lines:")
for line in ENV.read_text(encoding="utf-8").splitlines():
    if "DATABASE_URL" in line:
        print("   ", line)
print("DONE. Restart uvicorn now (CTRL+C, then run it again).")
