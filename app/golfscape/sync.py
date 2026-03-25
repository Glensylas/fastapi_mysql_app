# app/golfscape/sync.py
#
# Core sync logic:
#   1. Pull tee times from Golfscape for a given date.
#   2. Upsert into local `tee_times` table.
#   3. Pull bookings and upsert into local `bookings` table
#      (source = "external", external_provider = "golfscape").
#   4. Mark any fully-booked slot as "blocked" so local staff can't
#      double-book it.
#   5. Write a row to `golfscape_sync_log` so you can see when the
#      last successful pull happened.

from datetime import date, datetime, timezone
from typing import Any, Dict, List, Tuple

from sqlalchemy.orm import Session

from app import models
from app.golfscape import client


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _parse_dt(value: str) -> datetime:
    """Parse ISO 8601 string to UTC-aware datetime."""
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is not None:
        dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


def _upsert_tee_time(db: Session, gs: Dict[str, Any]) -> models.TeeTime:
    """
    Find or create a local TeeTime row that matches this Golfscape slot.
    We key on (tee_time datetime, hole) to avoid duplicates.
    """
    tee_dt = _parse_dt(gs["tee_time"])
    hole    = gs.get("hole", "1")

    existing = (
        db.query(models.TeeTime)
        .filter(
            models.TeeTime.tee_time == tee_dt,
            models.TeeTime.hole == hole,
        )
        .first()
    )

    # Determine status: if Golfscape says fully booked / blocked → "blocked"
    gs_status = gs.get("status", "open")
    available = gs.get("available_slots", gs.get("capacity", 4))
    local_status = "blocked" if (gs_status in ("booked", "blocked") or available == 0) else "open"

    if existing:
        # Keep status in sync; don't downgrade a locally-blocked slot to open
        if local_status == "blocked":
            existing.status = "blocked"
        existing.capacity = gs.get("capacity", existing.capacity)
        db.flush()
        return existing

    tt = models.TeeTime(
        tee_time  = tee_dt,
        hole      = hole,
        capacity  = gs.get("capacity", 4),
        status    = local_status,
        created_at= datetime.utcnow(),
    )
    db.add(tt)
    db.flush()
    return tt


def _upsert_booking(db: Session, tee_time_id: int, bkg: Dict[str, Any]) -> None:
    """
    Insert a Golfscape booking into local bookings table if not already there.
    Keyed on external_booking_id to prevent duplicates.
    """
    gs_booking_id = str(bkg["id"])

    existing = (
        db.query(models.Booking)
        .filter(
            models.Booking.external_provider == "golfscape",
            models.Booking.external_booking_id == gs_booking_id,
        )
        .first()
    )

    if existing:
        # Keep status in sync (confirmed / cancelled)
        gs_status = bkg.get("status", "confirmed")
        if gs_status == "cancelled":
            existing.status = models.BookingStatus.cancelled
        db.flush()
        return

    gs_bkg_status = bkg.get("status", "confirmed")
    local_status  = (
        models.BookingStatus.cancelled
        if gs_bkg_status == "cancelled"
        else models.BookingStatus.booked
    )

    booking = models.Booking(
        tee_time_id        = tee_time_id,
        player_name        = bkg.get("player_name", "Golfscape Guest"),
        player_email       = bkg.get("player_email"),
        party_size         = bkg.get("party_size", 1),
        source             = models.BookingSource.external,
        external_provider  = "golfscape",
        external_booking_id= gs_booking_id,
        price              = bkg.get("price", 0.0),
        status             = local_status,
        created_at         = datetime.utcnow(),
    )
    db.add(booking)
    db.flush()


def _block_full_slots(db: Session, tee_time_ids: List[int]) -> None:
    """
    After upserting bookings, mark any slot that has no more capacity as blocked.
    """
    for tt_id in tee_time_ids:
        tt = db.query(models.TeeTime).filter(models.TeeTime.id == tt_id).first()
        if not tt:
            continue
        active_count = (
            db.query(models.Booking)
            .filter(
                models.Booking.tee_time_id == tt_id,
                models.Booking.status.in_([
                    models.BookingStatus.booked,
                    models.BookingStatus.checked_in,
                ]),
            )
            .count()
        )
        total_players = (
            db.query(models.Booking)
            .filter(
                models.Booking.tee_time_id == tt_id,
                models.Booking.status.in_([
                    models.BookingStatus.booked,
                    models.BookingStatus.checked_in,
                ]),
            )
            .with_entities(models.Booking.party_size)
            .all()
        )
        booked_players = sum(row[0] for row in total_players)
        if booked_players >= tt.capacity:
            tt.status = "blocked"


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

def sync_date(db: Session, for_date: date) -> Dict[str, Any]:
    """
    Pull Golfscape data for `for_date` and sync into local DB.
    Returns a summary dict.
    """
    result = {
        "date"           : for_date.isoformat(),
        "slots_synced"   : 0,
        "bookings_synced": 0,
        "slots_blocked"  : 0,
        "errors"         : [],
    }

    # --- 1. Pull tee times ---
    try:
        gs_slots = client.fetch_tee_times(for_date)
    except Exception as exc:
        result["errors"].append(f"fetch_tee_times: {exc}")
        _write_sync_log(db, for_date, "error", str(exc))
        db.commit()
        return result

    local_tt_ids: List[int] = []

    for gs_slot in gs_slots:
        try:
            tt = _upsert_tee_time(db, gs_slot)
            local_tt_ids.append(tt.id)
            result["slots_synced"] += 1
        except Exception as exc:
            result["errors"].append(f"upsert_tee_time({gs_slot.get('id')}): {exc}")

    # --- 2. Pull bookings for each slot ---
    for gs_slot in gs_slots:
        gs_slot_id = str(gs_slot.get("id", ""))
        if not gs_slot_id:
            continue

        # find the matching local TeeTime
        tee_dt = _parse_dt(gs_slot["tee_time"])
        hole   = gs_slot.get("hole", "1")
        local_tt = (
            db.query(models.TeeTime)
            .filter(
                models.TeeTime.tee_time == tee_dt,
                models.TeeTime.hole == hole,
            )
            .first()
        )
        if not local_tt:
            continue

        try:
            gs_bookings = client.fetch_bookings_for_slot(gs_slot_id)
        except Exception as exc:
            result["errors"].append(f"fetch_bookings({gs_slot_id}): {exc}")
            continue

        for bkg in gs_bookings:
            try:
                _upsert_booking(db, local_tt.id, bkg)
                result["bookings_synced"] += 1
            except Exception as exc:
                result["errors"].append(f"upsert_booking({bkg.get('id')}): {exc}")

    # --- 3. Block full slots ---
    before_block = sum(
        1 for tt_id in local_tt_ids
        if db.query(models.TeeTime).filter(
            models.TeeTime.id == tt_id,
            models.TeeTime.status == "blocked",
        ).first()
    )
    _block_full_slots(db, local_tt_ids)
    after_block = sum(
        1 for tt_id in local_tt_ids
        if db.query(models.TeeTime).filter(
            models.TeeTime.id == tt_id,
            models.TeeTime.status == "blocked",
        ).first()
    )
    result["slots_blocked"] = after_block - before_block

    # --- 4. Write sync log ---
    status = "error" if result["errors"] else "ok"
    _write_sync_log(db, for_date, status, "; ".join(result["errors"][:3]))

    db.commit()
    return result


def _write_sync_log(db: Session, for_date: date, status: str, detail: str = "") -> None:
    log = models.GolfscapeSyncLog(
        sync_date  = for_date,
        status     = status,
        detail     = detail[:500] if detail else None,
        synced_at  = datetime.utcnow(),
    )
    db.add(log)
    db.flush()
