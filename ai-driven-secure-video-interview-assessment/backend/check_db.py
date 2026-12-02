"""One-command database diagnostic.
Shows every DATABASE_URL in play, which one the app actually uses,
which database it reaches, and which user accounts exist in it.

Usage:  cd backend  ->  python check_db.py
"""
from pathlib import Path

from sqlalchemy import create_engine, text

BASE = Path(__file__).resolve().parent
env_path = BASE / ".env"

print(f"[1] .env file present        : {env_path.exists()}  ->  {env_path}")

file_url = None
if env_path.exists():
    raw = env_path.read_bytes()
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        content = raw.decode("utf-16")
    else:
        content = raw.decode("utf-8-sig", errors="ignore")
    for line in content.replace("\r\n", "\n").split("\n"):
        if line.strip().upper().startswith("DATABASE_URL="):
            file_url = line.split("=", 1)[1].strip()
print(f"[2] LAST DATABASE_URL in .env: {file_url}")

import os  # noqa: E402

print(f"[3] DATABASE_URL in OS env   : {os.environ.get('DATABASE_URL')}")

from app.core.config import get_settings  # noqa: E402

s = get_settings()
print(f"[4] URL the app ACTUALLY uses: {s.database_url}")

winner = os.environ.get("DATABASE_URL") or file_url
if winner and winner != s.database_url:
    print("!! MISMATCH: the app is NOT using the value you think it is.")

eng = create_engine(s.database_url, pool_pre_ping=True)
try:
    with eng.connect() as c:
        print(f"[5] connected database       : {c.execute(text('select current_database()')).scalar()}")
        try:
            count = c.execute(text("select count(*) from users")).scalar()
            print(f"[6] users rows               : {count}")
            for r in c.execute(text("select email, role from users order by id limit 30")).fetchall():
                print("      -", r[0], "|", r[1])
        except Exception as e:
            print("[6] could not read users table (run: alembic upgrade head) ->", e)
except Exception as e:
    print("[5] CONNECTION FAILED ->", e)
