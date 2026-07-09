from __future__ import annotations
from sqlalchemy import Column, Integer, String, Date, Float, ForeignKey, DateTime, Boolean, JSON
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship
import datetime

Base = declarative_base()


class Sale(Base):
    __tablename__ = "sales"
    id = Column(Integer, primary_key=True, index=True)
    date = Column(String, index=True)
    month = Column(String, index=True)
    region = Column(String, index=True)
    product = Column(String, index=True)
    category = Column(String)
    units = Column(Integer)
    revenue = Column(Integer)
    cost = Column(Integer)
    profit = Column(Integer)
    customer_segment = Column(String, index=True)
    source_file = Column(String, nullable=True)


class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True, index=True, nullable=False)
    email = Column(String, unique=True, index=True, nullable=True)
    full_name = Column(String, nullable=True)
    hashed_password = Column(String, nullable=False)
    role = Column(String, default="Viewer")  # 'Admin', 'Analyst', 'Viewer'
    permissions = Column(JSON, nullable=True)  # List of strings e.g. ["view_financials", "export_data"]
    region_restriction = Column(String, nullable=True)  # e.g. "North America"


class PasswordReset(Base):
    __tablename__ = "password_resets"
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, ForeignKey("users.username"), nullable=False)
    token = Column(String, unique=True, index=True, nullable=False)
    expires_at = Column(DateTime, nullable=False)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    user = relationship("User", primaryjoin="User.username==PasswordReset.username", backref="resets")


class ScheduledTask(Base):
    __tablename__ = "scheduled_tasks"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, index=True)
    task_type = Column(String)  # 'daily_report', 'weekly_summary', 'sales_alert'
    schedule_cron = Column(String)  # e.g., '0 9 * * *' for 9 AM daily
    email_recipient = Column(String)
    filters = Column(JSON, nullable=True)
    threshold = Column(Float, nullable=True)
    is_active = Column(Boolean, default=True)
    last_run = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
