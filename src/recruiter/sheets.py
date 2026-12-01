import json
import os
import urllib.request
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()
HEADERS = ["profile_id", "name", "score", "status", "invited_at", "connected_at", "messaged_at",
           "followed_up_at", "replied_at", "reply_class", "needs_human"]


def rows_for_role(store, role_id):
    rows = [HEADERS]
    for c in store.all_candidates(role_id):
        rows.append([c[h] if c[h] is not None else "" for h in HEADERS])
    return rows


def _push_webhook(store, role_ids, url, secret):
    for rid in role_ids:
        payload = json.dumps({"secret": secret, "tab": rid,
                              "rows": rows_for_role(store, rid)}).encode("utf-8")
        req = urllib.request.Request(url, data=payload,
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=60) as r:
            out = r.read().decode("utf-8", "ignore").strip()
        if out != "ok":
            raise RuntimeError(f"web app replied: {out[:80]}")
    return f"Synced {len(role_ids)} role(s) to Google Sheets (Apps Script)."


def _push_service_account(store, role_ids, sheet_id, creds):
    import gspread
    sh = gspread.service_account(filename=creds).open_by_key(sheet_id)
    for rid in role_ids:
        try:
            ws = sh.worksheet(rid)
        except gspread.WorksheetNotFound:
            ws = sh.add_worksheet(title=rid, rows=200, cols=len(HEADERS))
        ws.clear()
        ws.update(values=rows_for_role(store, rid), range_name="A1")
    return f"Synced {len(role_ids)} role(s) to Google Sheets."


def push_to_sheet(store, role_ids, sheet_id=None, creds="credentials.json") -> str:
    """One tab per role. Safe to call anytime: returns a message instead of failing."""
    url, secret = os.getenv("GOOGLE_SCRIPT_URL"), os.getenv("GOOGLE_SCRIPT_SECRET")
    sheet_id = sheet_id or os.getenv("GOOGLE_SHEET_ID")
    try:
        if url and secret:
            return _push_webhook(store, role_ids, url, secret)
        if sheet_id and Path(creds).exists():
            return _push_service_account(store, role_ids, sheet_id, creds)
        return "Google Sheets sync skipped (configure GOOGLE_SCRIPT_URL or credentials.json)."
    except Exception as e:
        return f"Google Sheets sync failed: {str(e)[:150]}"