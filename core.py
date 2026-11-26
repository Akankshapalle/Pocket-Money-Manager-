"""Core logic for Pocket Money Manager (shared by terminal app and Streamlit UI)."""
import csv
import json
import os
from datetime import date, datetime

DATA_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pocket_money.json")
CATEGORIES = ["Allowance", "Gift", "Salary", "Food", "Travel", "Books",
              "Entertainment", "Shopping", "Bills", "Other"]
TYPES = ["Received", "Spent"]
MAX_AMOUNT = 1_000_000


def load_records(path=DATA_FILE):
    """Load records; create a clean file if missing or corrupted."""
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, list):
            raise ValueError("Bad schema")
        return [r for r in data if _valid_schema(r)]
    except (FileNotFoundError, json.JSONDecodeError, ValueError):
        save_records([], path)
        return []


def save_records(records, path=DATA_FILE):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(records, f, indent=2)


def _valid_schema(r):
    return isinstance(r, dict) and all(k in r for k in ("date", "type", "category", "amount"))


def validate_entry(entry_date, entry_type, category, amount, note=""):
    """Return (ok, error_message)."""
    try:
        datetime.strptime(str(entry_date), "%Y-%m-%d")
    except ValueError:
        return False, "Date must be YYYY-MM-DD."
    if entry_type not in TYPES:
        return False, "Type must be Received or Spent."
    if not category or not str(category).strip():
        return False, "Category cannot be blank."
    try:
        amount = float(amount)
    except (TypeError, ValueError):
        return False, "Amount must be a number."
    if amount <= 0:
        return False, "Amount must be greater than 0."
    if amount > MAX_AMOUNT:
        return False, f"Amount cannot exceed {MAX_AMOUNT:,}."
    if len(str(note)) > 100:
        return False, "Note must be 100 characters or fewer."
    return True, ""


def add_record(records, entry_date, entry_type, category, amount, note=""):
    ok, err = validate_entry(entry_date, entry_type, category, amount, note)
    if not ok:
        return False, err
    records.append({
        "date": str(entry_date), "type": entry_type,
        "category": str(category).strip().title(),
        "amount": round(float(amount), 2), "note": str(note).strip(),
    })
    return True, "Entry added."


def balance(records):
    received = sum(r["amount"] for r in records if r["type"] == "Received")
    spent = sum(r["amount"] for r in records if r["type"] == "Spent")
    return received, spent, received - spent


def search(records, keyword="", category="All", entry_type="All"):
    kw = keyword.lower().strip()
    out = []
    for r in records:
        if category != "All" and r["category"].lower() != category.lower():
            continue
        if entry_type != "All" and r["type"] != entry_type:
            continue
        if kw and kw not in f'{r["category"]} {r.get("note", "")}'.lower():
            continue
        out.append(r)
    return out


def summary(records):
    received, spent, bal = balance(records)
    spent_recs = [r for r in records if r["type"] == "Spent"]
    by_cat = {}
    for r in spent_recs:
        by_cat[r["category"]] = by_cat.get(r["category"], 0) + r["amount"]
    top = max(by_cat, key=by_cat.get) if by_cat else "-"
    return {
        "received": received, "spent": spent, "balance": bal,
        "entries": len(records),
        "avg_spent": spent / len(spent_recs) if spent_recs else 0,
        "top_category": top, "by_category": by_cat,
        "status": "Healthy" if bal >= 0 and (received == 0 or spent <= 0.8 * received)
                  else ("Warning: spending above 80% of income" if bal >= 0 else "Overspent"),
    }


def monthly_trend(records):
    months = {}
    for r in records:
        m = r["date"][:7]
        d = months.setdefault(m, {"Received": 0, "Spent": 0})
        d[r["type"]] += r["amount"]
    return dict(sorted(months.items()))


def import_csv(records, file_obj):
    """Bulk import a CSV with columns date,type,category,amount,note. Returns (added, errors)."""
    added, errors = 0, []
    text = file_obj.read()
    if isinstance(text, bytes):
        text = text.decode("utf-8")
    reader = csv.DictReader(text.splitlines())
    for i, row in enumerate(reader, start=2):
        ok, msg = add_record(records, row.get("date", ""), (row.get("type") or "").title(),
                             row.get("category", ""), row.get("amount", ""), row.get("note", ""))
        if ok:
            added += 1
        else:
            errors.append(f"Row {i}: {msg}")
    return added, errors


def export_csv_text(records):
    import io
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=["date", "type", "category", "amount", "note"])
    w.writeheader()
    for r in records:
        w.writerow({k: r.get(k, "") for k in w.fieldnames})
    return buf.getvalue()


def export_markdown(records):
    s = summary(records)
    lines = ["# Pocket Money Report", f"_Generated {date.today()}_", "",
             f"- Total received: {s['received']:.2f}", f"- Total spent: {s['spent']:.2f}",
             f"- Balance: {s['balance']:.2f}", f"- Status: {s['status']}", "",
             "| Date | Type | Category | Amount | Note |", "|---|---|---|---|---|"]
    for r in records:
        lines.append(f"| {r['date']} | {r['type']} | {r['category']} | {r['amount']:.2f} | {r.get('note', '')} |")
    return "\n".join(lines)
