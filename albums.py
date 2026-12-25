import json
import os
from datetime import datetime, timezone

DB_FILE = "albums_db.json"

def _today_str() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")

def load_db() -> dict:
    if not os.path.exists(DB_FILE):
        return {}
    try:
        with open(DB_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return {}

def save_db(data: dict) -> None:
    with open(DB_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)

def _get_account(db: dict, user_id: str, account: str) -> dict:
    acct_key = account.strip() or "Main"
    user_bucket = db.setdefault(str(user_id), {})
    acct = user_bucket.setdefault(acct_key, {
        "dupes": {},
        "missing": [],
        "sends_used": 0,
        "sends_date": _today_str(),
        "history": []
    })
    # Reset daily sends on a new UTC day
    if acct.get("sends_date") != _today_str():
        acct["sends_used"] = 0
        acct["sends_date"] = _today_str()
    return acct

def update_from_scan(user_id: str, account: str, dupes: dict, missing: list[str]) -> dict:
    db = load_db()
    acct = _get_account(db, str(user_id), account)
    acct["dupes"] = {k.strip(): int(v) for k, v in dupes.items() if int(v) > 0}
    acct["missing"] = [m.strip() for m in missing if m.strip()]
    save_db(db)
    return acct

def log_trade(user_id: str, account: str, gave: str, got: str, with_who: str = "stranger") -> dict:
    db = load_db()
    acct = _get_account(db, str(user_id), account)

    gave_key = gave.strip()
    got_key = got.strip()

    # Subtract 1 from dupes (match case-insensitively)
    matched_dupe = next((k for k in list(acct["dupes"].keys()) if k.lower() == gave_key.lower()), None)
    if matched_dupe:
        acct["dupes"][matched_dupe] -= 1
        if acct["dupes"][matched_dupe] <= 0:
            del acct["dupes"][matched_dupe]

    # Remove from missing (match case-insensitively)
    acct["missing"] = [m for m in acct["missing"] if m.lower() != got_key.lower()]

    # Bump daily sends
    acct["sends_used"] = min(5, acct.get("sends_used", 0) + 1)

    # Save to trade history
    acct.setdefault("history", []).append({
        "date": _today_str(),
        "gave": gave_key,
        "got": got_key,
        "with": with_who.strip() or "stranger"
    })
    acct["history"] = acct["history"][-50:]  # keep last 50

    save_db(db)
    return acct

def get_account_summary(user_id: str, account: str) -> dict:
    db = load_db()
    return _get_account(db, str(user_id), account)

def find_dupes(sticker_query: str) -> list[dict]:
    db = load_db()
    query = sticker_query.strip().lower()
    matches = []

    for user_id, accounts in db.items():
        for acct_name, acct_data in accounts.items():
            # Make sure sends reset check is accurate for display
            sends_used = acct_data.get("sends_used", 0)
            if acct_data.get("sends_date") != _today_str():
                sends_used = 0

            for sticker, count in acct_data.get("dupes", {}).items():
                if query in sticker.lower() and count > 0:
                    matches.append({
                        "user_id": user_id,
                        "account": acct_name,
                        "sticker": sticker,
                        "count": count,
                        "sends_left": 5 - sends_used,
                    })
    return matches
