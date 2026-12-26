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

def update_from_scan(user_id, account, dupes, missing, sets=None):
    db = load_db()
    acct = _get_account(db, str(user_id), account)
    acct["dupes"] = dupes
    acct["missing"] = missing
    if sets is not None:
        acct["sets"] = sets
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

def toggle_preferred(user_id: str, account: str, sticker: str) -> bool:
    """Adds/removes a sticker from the account's preferred list. Returns True if now preferred."""
    db = load_db()
    acct = _get_account(db, str(user_id), account)
    prefs = acct.setdefault("preferred", [])
    if sticker in prefs:
        prefs.remove(sticker)
        is_pref = False
    else:
        prefs.append(sticker)
        is_pref = True
    save_db(db)
    return is_pref


def combine_accounts(user_id: str, account_names: list[str], need_mode: str = "any") -> dict:
    """
    Merges multiple accounts into a single anonymous HAVE/NEED snapshot.
    need_mode: "any" (missing on at least one account) or "all" (missing on every selected account).
    """
    db = load_db()
    uid = str(user_id)

    merged_dupes: dict[str, int] = {}
    missing_sets: list[set[str]] = []
    preferred: set[str] = set()
    final_for_set: set[str] = set()

    for name in account_names:
        acct = _get_account(db, uid, name)
        # Sum dupes across accounts
        for sticker, count in acct.get("dupes", {}).items():
            merged_dupes[sticker] = merged_dupes.get(sticker, 0) + int(count)

        # Track missing per account
        missing_sets.append(set(acct.get("missing", [])))

        # Track preferred stickers
        preferred.update(acct.get("preferred", []))

        # Detect "final sticker needed to complete set" (exactly 1 missing in set)
        for set_data in acct.get("sets", {}).values():
            stickers = set_data.get("stickers", {})
            missing_in_set = [s for s, c in stickers.items() if int(c) == 0]
            if len(missing_in_set) == 1:
                final_for_set.add(missing_in_set[0])

    if not missing_sets:
        merged_missing = []
    elif need_mode == "all":
        merged_missing = sorted(set.intersection(*missing_sets))
    else:
        merged_missing = sorted(set.union(*missing_sets))

    return {
        "dupes": merged_dupes,
        "missing": merged_missing,
        "preferred": sorted(preferred),
        "final_for_set": sorted(final_for_set),
    }


