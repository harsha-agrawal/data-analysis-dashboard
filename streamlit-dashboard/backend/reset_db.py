import os
import sys

# Set PYTHONPATH
sys.path.append(os.getcwd())

from backend.app.db import engine, SessionLocal
from backend.app.models import Base, User
from backend.app.auth import pwd_context

def reset_and_init():
    # Drop and recreate all tables
    print("Recreating tables...")
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    
    db = SessionLocal()
    try:
        print("Creating users...")
        # Admin
        admin = User(
            username="admin",
            email="admin@lumen.io",
            full_name="Global Admin",
            hashed_password=pwd_context.hash("admin123"),
            role="Admin",
            permissions=["*"]
        )
        db.add(admin)

        # Analyst (Mumbai restricted)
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

        # Viewer (Financials restricted)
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
        print("Database initialized successfully with RBAC roles.")
    except Exception as e:
        print(f"Error: {e}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    reset_and_init()
