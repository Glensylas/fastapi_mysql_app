# app/golfscape/router.py
#
# Endpoints:
#   POST /golfscape/sync/{date}   – trigger a manual pull for a date
#   POST /golfscape/sync/today    – pull today's tee sheet
#   GET  /golfscape/sync/log      – view recent sync history
#   GET  /golfscape/ping          – check Golfscape API is reachable
#   GET  /golfscape/availability/{date} – view local slots with availability

from datetime import date, datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Path, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session, selectinload

from app.auth import get_db, get_current_user
from app import models
from app.golfscape import client, sync as golfscape_sync

router = APIRouter(prefix="/golfscape", tags=["golfscape"])


# ---------------------------------------------------------------------------
# Response schemas (kept local to avoid polluting app/schemas.py)
# ---------------------------------------------------------------------------

class SyncResult(BaseModel):
    date: str
    slots_synced: int
    bookings_synced: int
    slots_blocked: int
    errors: List[str]


class SyncLogOut(BaseModel):
    id: int
    sync_date: date
    status: str
    detail: Optional[str]
    synced_at: datetime

    model_config = {"from_attributes": True}


class SlotAvailability(BaseModel):
    id: int
    tee_time: datetime
    hole: Optional[str]
    capacity: int
    booked_players: int
    available_players: int
    status: str  # open | blocked


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.get("/ping")
def ping_golfscape():
    """Check whether the Golfscape API is reachable."""
    reachable = client.ping()
    return {"golfscape_reachable": reachable}


@router.post("/sync/today", response_model=SyncResult)
def sync_today(
    db: Session = Depends(get_db),
    _=Depends(get_current_user),
):
    """Pull today's tee sheet from Golfscape and sync to local DB."""
    result = golfscape_sync.sync_date(db, date.today())
    return result


@router.post("/sync/{for_date}", response_model=SyncResult)
def sync_date(
    for_date: date = Path(..., description="Date to sync (YYYY-MM-DD)"),
    db: Session = Depends(get_db),
    _=Depends(get_current_user),
):
    """Pull a specific date's tee sheet from Golfscape."""
    result = golfscape_sync.sync_date(db, for_date)
    return result


@router.get("/sync/log", response_model=List[SyncLogOut])
def sync_log(
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    _=Depends(get_current_user),
):
    """Return the most recent Golfscape sync history."""
    rows = (
        db.query(models.GolfscapeSyncLog)
        .order_by(models.GolfscapeSyncLog.synced_at.desc())
        .limit(limit)
        .all()
    )
    return rows


@router.get("/availability/{for_date}", response_model=List[SlotAvailability])
def availability(
    for_date: date = Path(..., description="Date to check (YYYY-MM-DD)"),
    db: Session = Depends(get_db),
):
    """
    Return all tee time slots for a date with live availability counts.
    No auth required so front-end can display the tee sheet to visitors.
    """
    start = datetime(for_date.year, for_date.month, for_date.day, 0, 0, 0)
    end   = datetime(for_date.year, for_date.month, for_date.day, 23, 59, 59)

    tee_times = (
        db.query(models.TeeTime)
        .options(selectinload(models.TeeTime.bookings))
        .filter(models.TeeTime.tee_time >= start, models.TeeTime.tee_time <= end)
        .order_by(models.TeeTime.tee_time)
        .all()
    )

    results = []
    for tt in tee_times:
        active_bookings = [
            b for b in (tt.bookings or [])
            if b.status in (
                models.BookingStatus.booked,
                models.BookingStatus.checked_in,
            )
        ]
        booked_players    = sum(b.party_size or 1 for b in active_bookings)
        available_players = max(0, tt.capacity - booked_players)

        results.append(SlotAvailability(
            id                = tt.id,
            tee_time          = tt.tee_time,
            hole              = tt.hole,
            capacity          = tt.capacity,
            booked_players    = booked_players,
            available_players = available_players,
            status            = "blocked" if available_players == 0 else tt.status,
        ))

    return results
