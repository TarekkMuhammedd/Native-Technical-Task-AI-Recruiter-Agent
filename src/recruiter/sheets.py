import os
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


def push_to_sheet(store, role_ids, sheet_id=None, creds="credentials.json") -> str:
    """One tab per role. Safe to call anytime: returns a message instead of failing."""
    sheet_id = sheet_id or os.getenv("GOOGLE_SHEET_ID")
    if not sheet_id or not Path(creds).exists():
        return "Google Sheets sync skipped (set GOOGLE_SHEET_ID in .env and add credentials.json)."
    try:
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
    except Exception as e:
        return f"Google Sheets sync failed: {str(e)[:150]}"