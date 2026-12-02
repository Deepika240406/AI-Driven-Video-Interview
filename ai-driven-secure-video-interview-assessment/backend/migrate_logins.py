"""
Copy your login accounts from the OLD database (ai_interview) into the
CURRENT database (recruitment_ai), so your old emails + old passwords work.
Usage (backend folder, venv on):  python migrate_logins.py
"""
from sqlalchemy import create_engine, text
from app.db.session import SessionLocal
from app.models.user import User, UserRole
from app.core.security import hash_password

OLD_URL = "postgresql+psycopg2://postgres:postgres@127.0.0.1:5432/ai_interview"
DEFAULT_PASSWORD = "Padma@123"  # used only when no password can be copied

ROLE_MAP = {
    "recruiter": UserRole.RECRUITER, "candidate": UserRole.CANDIDATE, "admin": UserRole.ADMIN,
    "RECRUITER": UserRole.RECRUITER, "CANDIDATE": UserRole.CANDIDATE, "ADMIN": UserRole.ADMIN,
}

def main() -> None:
    old = create_engine(OLD_URL, pool_pre_ping=True)
    with old.connect() as c:
        cols = [r[0] for r in c.execute(text(
            "select column_name from information_schema.columns "
            "where table_name = 'users' order by ordinal_position")).fetchall()]
        print("old 'users' columns :", cols)

        pwd_col = next((x for x in ("hashed_password", "password_hash", "password") if x in cols), None)
        name_col = next((x for x in ("full_name", "name") if x in cols), None)
        print("password column     :", pwd_col)
        print("name column         :", name_col)
        if pwd_col is None:
            print(f"!! no password column -> all accounts get password '{DEFAULT_PASSWORD}'")

        select_cols = ["email", "role"]
        select_cols += [name_col] if name_col else []
        select_cols += [pwd_col] if pwd_col else []
        rows = c.execute(text(f"select {', '.join(select_cols)} from users")).fetchall()
        print("accounts in old DB  :", len(rows))
        old_users = [dict(zip(select_cols, r)) for r in rows]

    db = SessionLocal()
    created = updated = 0
    try:
        for d in old_users:
            email = str(d.get("email") or "").strip()
            if not email:
                continue
            role = ROLE_MAP.get(str(d.get("role", "")), UserRole.CANDIDATE)
            name = (d.get(name_col) if name_col else None) or email.split("@")[0]

            raw_pwd = d.get(pwd_col) if pwd_col else None
            if pwd_col == "password" and raw_pwd:
                pwd_hash = hash_password(str(raw_pwd))       # plaintext -> hash it
            else:
                pwd_hash = raw_pwd                            # bcrypt hash -> copy as-is

            user = db.query(User).filter(User.email == email).first()
            if user:
                if pwd_hash:
                    user.hashed_password = pwd_hash
                user.role = role
                user.is_active = True
                user.is_email_verified = True
                updated += 1
                print("updated :", email, "|", role.value)
            else:
                db.add(User(email=email, full_name=name,
                            hashed_password=pwd_hash or hash_password(DEFAULT_PASSWORD),
                            role=role, is_active=True, is_email_verified=True))
                created += 1
                print("created :", email, "|", role.value)
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()

    print(f"\nDONE  created={created}  updated={updated}")
    print("-> Log in with your ORIGINAL July passwords." if pwd_col and pwd_col != "password"
          else f"-> Log in with password: {DEFAULT_PASSWORD}")

if __name__ == "__main__":
    main()