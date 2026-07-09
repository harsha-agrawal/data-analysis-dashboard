from backend.app.db import SessionLocal
from backend.app.models import User
from backend.app.auth import pwd_context
import json

def init_users():
    db = SessionLocal()
    try:
        # Create Admin
        if not db.query(User).filter(User.username == "admin").first():
            admin = User(
                username="admin",
                email="admin@lumen.io",
                full_name="Global Admin",
                hashed_password=pwd_context.hash("admin123"),
                role="Admin",
                permissions=["*"]
            )
            db.add(admin)

        # Create Analyst (Mumbai restricted)
        if not db.query(User).filter(User.username == "analyst_mumbai").first():
            analyst = User(
                username="analyst_mumbai",
                email="analyst@lumen.io",
                full_name="Mumbai Analyst",
                hashed_password=pwd_context.hash("analyst123"),
                role="Analyst",
                permissions=["view_dashboard", "export_data", "train_models", "view_financials"],
                region_restriction="Mumbai, Maharashtra"
            )
            db.add(analyst)

        # Create Viewer (Financials restricted)
        if not db.query(User).filter(User.username == "viewer").first():
            viewer = User(
                username="viewer",
                email="viewer@lumen.io",
                full_name="Standard Viewer",
                hashed_password=pwd_context.hash("viewer123"),
                role="Viewer",
                permissions=["view_dashboard"]
            )
            db.add(viewer)

        db.commit()
        print("Users initialized successfully.")
    except Exception as e:
        print(f"Error: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    init_users()
