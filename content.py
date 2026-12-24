"""Edit local content through JSON records.

Examples
  python content.py list services
  python content.py show services 1
  python content.py update services 1 changes.json
  python content.py add posts new-post.json
  python content.py delete posts 12
"""
import argparse
import json
import sqlite3
from contextlib import closing
from pathlib import Path
from seed import ROOT, seed

TABLES = ("site_settings", "home_about", "company_profile", "navigation_items", "hero_slides", "services", "projects", "stats",
          "testimonials", "team", "posts", "inquiries", "partners")
SINGLETONS = {"site_settings", "home_about", "company_profile"}


def main():
    parser = argparse.ArgumentParser(description="Edit the local Eastwood content database.")
    parser.add_argument("action", choices=["list", "show", "add", "update", "delete"])
    parser.add_argument("table", choices=TABLES)
    parser.add_argument("id", nargs="?")
    parser.add_argument("file", type=Path, nargs="?")
    args = parser.parse_args()
    if args.action != "add" and args.id is not None:
        try:
            args.id = int(args.id)
        except ValueError:
            parser.error("Record ID must be a number.")
    seed()
    with closing(sqlite3.connect(ROOT / "eastwood.db")) as db, db:
        db.row_factory = sqlite3.Row
        columns = {r["name"] for r in db.execute(f"PRAGMA table_info({args.table})")}
        if args.action == "list":
            print(json.dumps([dict(r) for r in db.execute(f"SELECT * FROM {args.table} ORDER BY id")], indent=2))
        elif args.action == "show":
            row = db.execute(f"SELECT * FROM {args.table} WHERE id=?", (args.id,)).fetchone()
            if not row:
                parser.error("Record not found")
            print(json.dumps(dict(row), indent=2))
        elif args.action == "delete":
            if args.id is None or args.table in SINGLETONS:
                parser.error("Provide a record ID. Singleton settings cannot be deleted.")
            db.execute(f"DELETE FROM {args.table} WHERE id=?", (args.id,))
        else:
            file = args.file
            if args.action == "add" and args.id:
                file = Path(args.id)
            if not file or (args.action == "update" and args.id is None):
                parser.error("Provide a JSON file and, for updates, a record ID.")
            data = json.loads(file.read_text(encoding="utf-8"))
            if not isinstance(data, dict) or not data or not set(data) <= columns - {"id", "created_at", "updated_at"}:
                parser.error("JSON must contain valid editable column names.")
            values = [json.dumps(v) if isinstance(v, (list, dict)) else v for v in data.values()]
            if args.action == "add":
                if args.table in SINGLETONS:
                    parser.error("Update the existing settings record.")
                names = ",".join(data)
                marks = ",".join("?" for _ in data)
                db.execute(f"INSERT INTO {args.table} ({names}) VALUES ({marks})", values)
            else:
                assignments = ",".join(f"{key}=?" for key in data)
                db.execute(f"UPDATE {args.table} SET {assignments},updated_at=CURRENT_TIMESTAMP WHERE id=?", [*values, args.id])
            print("Saved.")


if __name__ == "__main__":
    main()
