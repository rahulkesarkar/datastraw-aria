from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import Boolean, DateTime, Float, Integer, JSON, LargeBinary, String, Text, create_engine, select
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

from .config import CONFIG


class Base(DeclarativeBase):
    pass


class Order(Base):
    __tablename__ = "orders"

    order_id: Mapped[str] = mapped_column(String(20), primary_key=True)
    customer: Mapped[str] = mapped_column(String(120), nullable=False)
    phone_last4: Mapped[str] = mapped_column(String(4), nullable=False)
    item: Mapped[str] = mapped_column(String(180), nullable=False)
    amount_inr: Mapped[float] = mapped_column(Float, nullable=False)
    payment_type: Mapped[str] = mapped_column(String(30), nullable=False)
    status: Mapped[str] = mapped_column(String(40), nullable=False)
    courier: Mapped[str | None] = mapped_column(String(60), nullable=True)
    tracking_id: Mapped[str | None] = mapped_column(String(60), nullable=True)
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    delivered_days_ago: Mapped[int | None] = mapped_column(Integer, nullable=True)


class CallRecord(Base):
    __tablename__ = "calls"

    call_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    customer_intent: Mapped[str] = mapped_column(String(50), nullable=False, default="UNKNOWN")
    order_id: Mapped[str | None] = mapped_column(String(20), nullable=True)
    customer_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    resolution_status: Mapped[str] = mapped_column(String(30), nullable=False, default="IN_PROGRESS")
    tools_used: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    handed_off_to_human: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    language: Mapped[str] = mapped_column(String(20), nullable=False, default="Auto-detect")
    customer_sentiment: Mapped[str] = mapped_column(String(20), nullable=False, default="NEUTRAL")
    voice_settings: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    call_summary: Mapped[str] = mapped_column(Text, nullable=False, default="Call in progress.")
    transcript: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    response_times: Mapped[list[int]] = mapped_column(JSON, nullable=False, default=list)
    handoff_details: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)


class ManagerSettings(Base):
    __tablename__ = "manager_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    speed: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    tone: Mapped[str] = mapped_column(String(30), nullable=False, default="Friendly")
    voice: Mapped[str] = mapped_column(String(40), nullable=False, default="Aoede")
    language: Mapped[str] = mapped_column(String(30), nullable=False, default="Auto-detect")
    reply_length: Mapped[str] = mapped_column(String(20), nullable=False, default="Short")
    custom_instructions: Mapped[str] = mapped_column(Text, nullable=False, default="")


class VoicePreview(Base):
    __tablename__ = "voice_previews"

    voice: Mapped[str] = mapped_column(String(40), primary_key=True)
    audio_wav: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


connect_args = {"check_same_thread": False} if CONFIG.database_url.startswith("sqlite") else {}
engine = create_engine(CONFIG.database_url, connect_args=connect_args, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


ORIGINAL_ORDERS: tuple[dict[str, Any], ...] = (
    {
        "order_id": "ORD-101", "customer": "Priya Sharma", "phone_last4": "4321",
        "item": "Vitamin C Serum (30ml)", "amount_inr": 699, "payment_type": "Prepaid",
        "status": "Out for Delivery", "courier": "BlueDart", "tracking_id": "BD-982103",
        "notes": "Expected by 6 PM today.", "delivered_days_ago": None,
    },
    {
        "order_id": "ORD-102", "customer": "Rahul Verma", "phone_last4": "8890",
        "item": "Hydrating Sunscreen SPF 50", "amount_inr": 499, "payment_type": "Prepaid",
        "status": "Delivered", "courier": "Delhivery", "tracking_id": "DL-441029",
        "notes": "Delivered 14 days ago.", "delivered_days_ago": 14,
    },
    {
        "order_id": "ORD-103", "customer": "Ananya Patel", "phone_last4": "1177",
        "item": "Green Tea Face Wash + Toner", "amount_inr": 850, "payment_type": "COD",
        "status": "Processing", "courier": None, "tracking_id": None,
        "notes": "Ordered 3 hours ago.", "delivered_days_ago": None,
    },
    {
        "order_id": "ORD-104", "customer": "Karan Mehta", "phone_last4": "5602",
        "item": "Night Repair Cream", "amount_inr": 1250, "payment_type": "Prepaid",
        "status": "Delivered", "courier": "BlueDart", "tracking_id": "BD-982377",
        "notes": "Delivered 3 days ago.", "delivered_days_ago": 3,
    },
    {
        "order_id": "ORD-105", "customer": "Sneha Iyer", "phone_last4": "7345",
        "item": "Skincare Gift Box", "amount_inr": 2799, "payment_type": "Prepaid",
        "status": "Shipped", "courier": "Delhivery", "tracking_id": "DL-441506",
        "notes": "Expected in 2 days.", "delivered_days_ago": None,
    },
    {
        "order_id": "ORD-106", "customer": "Imran Khan", "phone_last4": "2468",
        "item": "Rose Toner (glass bottle)", "amount_inr": 450, "payment_type": "COD",
        "status": "Delivered", "courier": "BlueDart", "tracking_id": "BD-982410",
        "notes": "Delivered yesterday.", "delivered_days_ago": 1,
    },
)


def init_db() -> None:
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        if db.scalar(select(Order.order_id).limit(1)) is None:
            db.add_all(Order(**row) for row in ORIGINAL_ORDERS)
        if db.get(ManagerSettings, 1) is None:
            db.add(ManagerSettings(id=1))
        db.commit()


def reset_demo_orders(db) -> None:
    db.query(Order).delete()
    db.add_all(Order(**row) for row in ORIGINAL_ORDERS)
    db.commit()


def utc_now() -> datetime:
    return datetime.now(timezone.utc)
