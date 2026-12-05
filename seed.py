"""Populate the store with demo products and generated placeholder images.

Run once after setup:  python seed.py
"""
import os
import sqlite3
import secrets
from datetime import datetime, timedelta

from PIL import Image, ImageDraw, ImageFont

from app import DB_PATH, UPLOAD_DIR, init_db

PALETTE = [
    ("#2d3748", "#4a5568"), ("#742a2a", "#9b2c2c"), ("#1a365d", "#2c5282"),
    ("#44337a", "#553c9a"), ("#22543d", "#2f855a"), ("#7b341e", "#9c4221"),
    ("#1a202c", "#2d3748"), ("#3c366b", "#5a4fcf"),
]

DEMO = [
    ("Essential Cotton Tee", "Men", 28.0, 40,
     "A everyday staple cut from mid-weight organic cotton.\nRelaxed fit, ribbed crew neck, pre-shrunk for a reliable wear after wear."),
    ("Linen Overshirt", "Men", 72.0, 15,
     "Breathable European linen in a boxy overshirt silhouette.\nWear it open as a light layer or buttoned as a shirt. Natural creasing is part of the charm."),
    ("Wide-Leg Trouser", "Women", 89.0, 22,
     "High-rise, wide-leg trousers with a fluid drape.\nPleated front, side pockets, and a hidden hook-and-bar closure for a clean line."),
    ("Merino Knit Sweater", "Women", 118.0, 8,
     "Fine-gauge merino wool that's soft against the skin and naturally temperature-regulating.\nA timeless crew neck you'll reach for all season."),
    ("Everyday Denim Jacket", "Men", 95.0, 12,
     "Rigid 12oz selvedge denim that breaks in beautifully over time.\nClassic trucker cut with antique copper hardware."),
    ("Pleated Midi Skirt", "Women", 76.0, 18,
     "Knife-pleated midi skirt with movement in every step.\nElasticated comfort waistband and a satin-touch finish."),
    ("Kids' Striped Jumper", "Kids", 34.0, 25,
     "A cozy cotton-blend jumper in playful stripes.\nSoft, durable, and machine-washable for real life."),
    ("Canvas Tote Bag", "Accessories", 42.0, 0,
     "Heavyweight 16oz canvas tote with reinforced handles.\nRoomy enough for the weekly market run or a day at work."),
    ("Wool Beanie", "Accessories", 24.0, 30,
     "A chunky ribbed beanie in soft lambswool.\nFolded cuff and a snug, warm fit for cold mornings."),
    ("Oversized Hoodie", "Men", 64.0, 20,
     "Brushed-back fleece in a generous, cocooning fit.\nDropped shoulders, kangaroo pocket, and a double-layer hood."),
    ("Silk Slip Dress", "Women", 142.0, 6,
     "Bias-cut mulberry silk that skims the body.\nAdjustable straps and a cowl neckline — dress it up or down."),
    ("Kids' Denim Dungarees", "Kids", 46.0, 14,
     "Adjustable-strap dungarees in soft-washed denim.\nBuilt to withstand playgrounds, with room to grow."),
]


def make_placeholder(name, c1, c2):
    """Create a simple gradient placeholder image with the product name."""
    w, h = 900, 1200
    top = tuple(int(c1[i:i+2], 16) for i in (1, 3, 5))
    bot = tuple(int(c2[i:i+2], 16) for i in (1, 3, 5))
    img = Image.new("RGB", (w, h))
    draw = ImageDraw.Draw(img)
    for y in range(h):
        t = y / h
        row = tuple(int(top[j] + (bot[j] - top[j]) * t) for j in range(3))
        draw.line([(0, y), (w, y)], fill=row)

    try:
        font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Georgia.ttf", 52)
        small = ImageFont.truetype("/System/Library/Fonts/Supplemental/Georgia.ttf", 30)
    except Exception:
        font = ImageFont.load_default()
        small = ImageFont.load_default()

    draw.text((w/2, h/2 - 20), name, font=font, fill=(255, 255, 255, 230), anchor="mm")
    draw.text((w/2, h/2 + 40), "LUMA", font=small, fill=(255, 255, 255, 160), anchor="mm")

    fname = f"{secrets.token_hex(12)}.jpg"
    img.save(os.path.join(UPLOAD_DIR, fname), quality=85)
    return fname


def main():
    init_db()
    db = sqlite3.connect(DB_PATH)
    existing = db.execute("SELECT COUNT(*) FROM product").fetchone()[0]
    if existing:
        print(f"Database already has {existing} products — skipping seed.")
        print("Delete shop.db and the uploads folder to re-seed from scratch.")
        db.close()
        return

    base = datetime.now()
    for i, (name, cat, price, stock, desc) in enumerate(DEMO):
        c1, c2 = PALETTE[i % len(PALETTE)]
        image = make_placeholder(name, c1, c2)
        db.execute(
            """INSERT INTO product (name, description, price, category, image, stock, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (name, desc, price, cat, image, stock,
             (base - timedelta(minutes=i)).isoformat()),
        )
        print(f"  + {name}  (${price:.2f}, {cat})")
    db.commit()
    db.close()
    print(f"\nSeeded {len(DEMO)} demo products. Run the app with: python app.py")


if __name__ == "__main__":
    main()
