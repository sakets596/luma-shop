"""Seed the catalog on a deployed server (e.g. PythonAnywhere).

Unlike import_products.py (which reads the original photos from a local Desktop
folder), this script rebuilds the product catalog from files already in the repo:
  - seed_data.json  — the product rows (name, price, category, image, …)
  - static/uploads/ — the committed product images referenced by that JSON

It replaces the existing product catalog but never touches customers, orders or
the admin account.

Run once after deploying / pulling:  python deploy_seed.py
"""
import os
import json
import sqlite3

from app import DB_PATH, UPLOAD_DIR, init_db

SEED_FILE = os.path.join(os.path.dirname(__file__), "seed_data.json")


def main():
    init_db()  # ensures tables exist + subcategory column migration

    with open(SEED_FILE, encoding="utf-8") as f:
        products = json.load(f)

    db = sqlite3.connect(DB_PATH)
    db.row_factory = sqlite3.Row

    # Warn about any image files that didn't make it into the deployment.
    missing = [p["image"] for p in products
               if not os.path.exists(os.path.join(UPLOAD_DIR, p["image"]))]
    if missing:
        print("WARNING: these image files are missing from static/uploads/:")
        for m in missing:
            print("  -", m)
        print("Make sure the images were committed and pulled. Continuing anyway.\n")

    # Replace the catalog (products only — customers/orders/admin are untouched).
    existing = db.execute("SELECT COUNT(*) FROM product").fetchone()[0]
    db.execute("DELETE FROM product")
    print(f"Removed {existing} existing product(s).")

    from datetime import datetime, timedelta
    base = datetime.now()
    for i, p in enumerate(products):
        db.execute(
            """INSERT INTO product
               (name, description, price, category, subcategory, image, stock, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (p["name"], p["description"], p["price"], p["category"],
             p.get("subcategory"), p["image"], p["stock"],
             (base - timedelta(seconds=i)).isoformat()),
        )
        label = p["category"] + (f" / {p['subcategory']}" if p.get("subcategory") else "")
        print(f"  + {p['name']}  ({label})")

    db.commit()
    db.close()
    print(f"\nSeeded {len(products)} products. Reload the web app to see them.")


if __name__ == "__main__":
    main()
