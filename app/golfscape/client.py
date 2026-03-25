# app/golfscape/client.py
#
# HTTP client for the Golfscape tee sheet API.
#
# Configuration (set in your .env):
#   GOLFSCAPE_BASE_URL   – base URL provided by Golfscape (e.g. https://api.golfscape.co.za/v1)
#   GOLFSCAPE_API_KEY    – your club's API key / access token
#   GOLFSCAPE_CLUB_ID    – your club identifier on Golfscape
#
# TODO: once you receive your API credentials from Golfscape, verify the
#       endpoint paths below against their documentation / Postman collection.

import os
import requests
from datetime import date, datetime
from typing import Any, Dict, List, Optional


BASE_URL   = os.getenv("GOLFSCAPE_BASE_URL", "https://api.golfscape.co.za/v1")
API_KEY    = os.getenv("GOLFSCAPE_API_KEY", "")
CLUB_ID    = os.getenv("GOLFSCAPE_CLUB_ID", "")
TIMEOUT    = 15  # seconds


def _headers() -> Dict[str, str]:
    return {
        "Authorization": f"Bearer {API_KEY}",
        "X-Club-Id": CLUB_ID,
        "Accept": "application/json",
    }


# ---------------------------------------------------------------------------
# Raw API calls
# ---------------------------------------------------------------------------

def fetch_tee_times(for_date: date) -> List[Dict[str, Any]]:
    """
    Pull all tee times from Golfscape for a given date.

    Expected response shape (adapt once you have the real docs):
    [
      {
        "id": "gs-abc123",
        "tee_time": "2026-03-20T07:00:00+02:00",
        "hole": "1",
        "capacity": 4,
        "available_slots": 2,
        "status": "open"   # open | booked | blocked
      },
      ...
    ]
    """
    url = f"{BASE_URL}/clubs/{CLUB_ID}/tee-times"
    params = {"date": for_date.isoformat()}
    resp = requests.get(url, headers=_headers(), params=params, timeout=TIMEOUT)
    resp.raise_for_status()
    return resp.json()


def fetch_bookings_for_slot(golfscape_slot_id: str) -> List[Dict[str, Any]]:
    """
    Pull all bookings attached to a specific Golfscape tee-time slot.

    Expected response shape:
    [
      {
        "id": "gs-bkg-xyz",
        "player_name": "John Doe",
        "player_email": "john@example.com",
        "party_size": 2,
        "status": "confirmed"   # confirmed | cancelled | pending
      },
      ...
    ]
    """
    url = f"{BASE_URL}/clubs/{CLUB_ID}/tee-times/{golfscape_slot_id}/bookings"
    resp = requests.get(url, headers=_headers(), timeout=TIMEOUT)
    resp.raise_for_status()
    return resp.json()


def fetch_bookings_for_date(for_date: date) -> List[Dict[str, Any]]:
    """
    Convenience: fetch all bookings across all slots for a date.
    Uses the /bookings endpoint filtered by date when available.
    """
    url = f"{BASE_URL}/clubs/{CLUB_ID}/bookings"
    params = {"date": for_date.isoformat()}
    resp = requests.get(url, headers=_headers(), params=params, timeout=TIMEOUT)
    resp.raise_for_status()
    return resp.json()


def ping() -> bool:
    """Health-check: returns True if Golfscape API is reachable."""
    try:
        url = f"{BASE_URL}/ping"
        resp = requests.get(url, headers=_headers(), timeout=5)
        return resp.status_code < 400
    except Exception:
        return False
