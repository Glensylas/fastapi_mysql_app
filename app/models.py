# app/models.py
from sqlalchemy import Column, Integer, String, DateTime, Date, ForeignKey, Enum, Float, Text
from sqlalchemy.orm import relationship
from datetime import datetime
import enum
from app.database import Base

class UserRole(str, enum.Enum):
    admin = "admin"
    club_staff = "club_staff"
    player = "player"

class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(120), nullable=False)
    email = Column(String(200), unique=True, index=True, nullable=False)
    password = Column(String(255), nullable=False)
    role = Column(Enum(UserRole), default=UserRole.player)
    handicap_number = Column(String(50), nullable=True)
    greenlink_id = Column(String(50), unique=True, nullable=True)
    birth_date = Column(DateTime, nullable=True)
    handicap_sa_id = Column(String(50), nullable=True)
    home_course = Column(String(100), nullable=True)


class Member(Base):
    __tablename__ = "members"
    id = Column(Integer, primary_key=True, index=True)
    member_number = Column(String(50), unique=True, nullable=True)
    first_name = Column(String(120), nullable=False)
    last_name = Column(String(120), nullable=False)
    email = Column(String(200), unique=True, nullable=True)
    phone = Column(String(50), nullable=True)
    handicap_number = Column(String(50), nullable=True)
    home_club = Column(String(120), nullable=True)
    active = Column(Integer, default=1)

    bookings = relationship("Booking", back_populates="member")

class TeeTime(Base):
    __tablename__ = "tee_times"
    id = Column(Integer, primary_key=True, index=True)
    tee_time = Column(DateTime, nullable=False, index=True)
    hole = Column(String(10), nullable=True)
    capacity = Column(Integer, default=4)
    status = Column(String(20), default="open")  # open/blocked
    created_at = Column(DateTime, default=datetime.utcnow)

    bookings = relationship("Booking", back_populates="tee_time", cascade="all, delete-orphan")

class BookingStatus(str, enum.Enum):
    booked = "booked"
    checked_in = "checked_in"
    completed = "completed"
    cancelled = "cancelled"
    no_show = "no_show"


class BookingSource(str, enum.Enum):
    proshop = "proshop"
    member = "member"
    external = "external"

class Booking(Base):
    __tablename__ = "bookings"
    id = Column(Integer, primary_key=True, index=True)
    tee_time_id = Column(Integer, ForeignKey("tee_times.id"))
    member_id = Column(Integer, ForeignKey("members.id"), nullable=True)
    created_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    player_name = Column(String(200), nullable=False)
    player_email = Column(String(200), nullable=True)
    club_card = Column(String(100), nullable=True)
    handicap_number = Column(String(50), nullable=True)
    greenlink_id = Column(String(50), nullable=True)
    source = Column(Enum(BookingSource), default=BookingSource.proshop)
    external_provider = Column(String(50), nullable=True)
    external_booking_id = Column(String(100), nullable=True)
    party_size = Column(Integer, default=1)
    fee_category_id = Column(Integer, ForeignKey("fee_categories.id"), nullable=True)
    price = Column(Float, default=350.0)  # Default green fee
    status = Column(Enum(BookingStatus), default=BookingStatus.booked)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    tee_time = relationship("TeeTime", back_populates="bookings")
    member = relationship("Member", back_populates="bookings")
    round = relationship("Round", uselist=False, back_populates="booking")

class Round(Base):
    __tablename__ = "rounds"
    id = Column(Integer, primary_key=True, index=True)
    booking_id = Column(Integer, ForeignKey("bookings.id"), unique=True)
    scores_json = Column(Text, nullable=True)  # store JSON string of holes/scores
    handicap_sa_round_id = Column(String(100), nullable=True)  # ID from Handicap SA
    handicap_synced = Column(Integer, default=0)
    closed = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)

    booking = relationship("Booking", back_populates="round")

class LedgerEntry(Base):
    __tablename__ = "ledger_entries"
    id = Column(Integer, primary_key=True, index=True)
    booking_id = Column(Integer, ForeignKey("bookings.id"), nullable=True)
    description = Column(String(255))
    amount = Column(Float, default=0.0)
    pastel_synced = Column(Integer, default=0)
    pastel_transaction_id = Column(String(100), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class DayClose(Base):
    __tablename__ = "day_closures"
    id = Column(Integer, primary_key=True, index=True)
    close_date = Column(Date, unique=True, index=True, nullable=False)
    status = Column(String(20), default="closed")  # closed/reopened
    closed_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    closed_at = Column(DateTime, default=datetime.utcnow)
    reopened_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    reopened_at = Column(DateTime, nullable=True)
    export_method = Column(String(50), default="cashbook")
    export_batch_id = Column(String(50), nullable=True)
    export_filename = Column(String(255), nullable=True)
    auto_push = Column(Integer, default=0)


class GolfscapeSyncLog(Base):
    """Tracks every Golfscape pull so you can audit sync history."""
    __tablename__ = "golfscape_sync_log"
    id         = Column(Integer, primary_key=True, index=True)
    sync_date  = Column(Date, nullable=False, index=True)
    status     = Column(String(20), default="ok")   # ok | error
    detail     = Column(Text, nullable=True)
    synced_at  = Column(DateTime, default=datetime.utcnow)


class AccountingSetting(Base):
    __tablename__ = "accounting_settings"
    id = Column(Integer, primary_key=True, index=True)
    green_fees_gl = Column(String(50), default="1000-000")
    cashbook_contra_gl = Column(String(50), default="8400/000")
    vat_rate = Column(Float, default=0.15)
    tax_type = Column(Integer, default=1)  # 0=no tax, 1=tax
    cashbook_name = Column(String(120), default="Main Bank")
    updated_at = Column(DateTime, default=datetime.utcnow)
