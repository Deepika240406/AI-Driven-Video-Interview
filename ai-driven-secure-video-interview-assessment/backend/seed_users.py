"""Create / reset login accounts in the CURRENT database (recruitment_ai).

Safe to run any time:
  - if the email already exists -> its password is RESET to the value below
  - if it does not exist        -> the account is CREATED

Usage (from the backend folder, venv activated, uvicorn can be running):
    python seed_users.py

Edit the ACCOUNTS list if you want different emails/passwords.
"""
from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models.user import User, UserRole

# (email, password, full name, role)
ACCOUNTS = [
    # ---- your real accounts (also migrated from ai_interview) ----
    ("padmadeepika123@gmail.com", "Padma@123", "Padma Deepika", UserRole.RECRUITER),
    ("padmadeepika111@gmail.com", "Padma@123", "Padma Deepika 111", UserRole.RECRUITER),
    ("padmadeepika2006@gmail.com", "Padma@123", "Padma Deepika 2006", UserRole.CANDIDATE),
    ("padmadeepika2404@gmail.com", "Padma@123", "Padma Deepika 2404", UserRole.CANDIDATE),
    # ---- demo accounts for the review presentation ----
    ("demo-recruiter@test.com", "Demo@123", "Demo Recruiter", UserRole.RECRUITER),
    ("demo-candidate@test.com", "Demo@123", "Demo Candidate", UserRole.CANDIDATE),
    ("Recruiter1@gmail.com", "Recruiter@123", "Recruiter One", UserRole.RECRUITER),
    ("Candidate1@gmail.com", "Candidate@123", "Candidate One", UserRole.CANDIDATE),
    ("Admin1@gmail.com", "Admin@123", "System Admin", UserRole.ADMIN),
]


def main() -> None:
    db = SessionLocal()
    created = updated = 0
    try:
        for email, password, full_name, role in ACCOUNTS:
            user = db.query(User).filter(User.email == email).first()
            if user:
                user.hashed_password = hash_password(password)
                user.role = role
                user.is_active = True
                user.is_email_verified = True
                updated += 1
                print(f"updated : {email:35s} | {role.value:9s} | password -> {password}")
            else:
                db.add(
                    User(
                        email=email,
                        full_name=full_name,
                        hashed_password=hash_password(password),
                        role=role,
                        is_active=True,
                        is_email_verified=True,
                    )
                )
                created += 1
                print(f"created : {email:35s} | {role.value:9s} | password -> {password}")
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()

    print(f"\nDONE  created={created}  updated={updated}")
    print("Login with any of the emails above and its password.")


if __name__ == "__main__":
    main()
