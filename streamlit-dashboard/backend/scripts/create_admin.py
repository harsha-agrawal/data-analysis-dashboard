from backend.app.db import engine, SessionLocal
from backend.app import models
from passlib.context import CryptContext
from backend.app.crud import get_user_by_username, create_user

def main():
    pwd = CryptContext(schemes=["bcrypt"])
    models.Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        if not get_user_by_username(db, "admin"):
            create_user(db, "admin", pwd.hash("demo"), email="admin@lumen.io", full_name="Admin", role="Admin")
            print("Admin user created: username=admin password=demo")
        else:
            print("Admin user already exists")
    finally:
        db.close()

if __name__ == '__main__':
    main()
