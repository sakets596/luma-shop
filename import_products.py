"""Import the real Tiwari product photos, replacing any demo/seed products.

Reads images from SOURCE_DIR, downscales and stores them under static/uploads,
and inserts a product row per image with category/subcategory/price/stock.

Run:  python import_products.py
"""
import os
import sqlite3
import secrets
from datetime import datetime, timedelta

from PIL import Image

from app import DB_PATH, UPLOAD_DIR, MAX_IMAGE_SIZE, init_db

SOURCE_DIR = "/Users/saketsaurabh/Desktop/tiwari_project"

# filename, name, category, subcategory, price (INR), stock, description
PRODUCTS = [
    # ---------------- Saaree ----------------
    ("08ad46be-84f2-40bf-b863-50cc5e35d82d.jpeg", "Royal Blue Leheriya Saree", "Saaree", "Party/festive wear", 2499, 8,
     "Royal blue leheriya georgette saree with intricate gold floral embroidery along the pallu and border. Comes with a matching blouse piece. Perfect for weddings and festive evenings."),
    ("1298f812-3929-4c4a-aa01-31c605981cb5.jpeg", "Purple Bandhani Embroidered Saree", "Saaree", "Party/festive wear", 1999, 10,
     "Deep purple bandhani saree with elegant gold thread embroidery. Lightweight georgette drape that flatters every silhouette. Blouse piece included."),
    ("12f96b06-6437-4846-8a55-e3d490943053.jpeg", "Emerald Green Bandhani Saree", "Saaree", "Elegant", 1899, 7,
     "Rich emerald green bandhani saree with a cream floral embroidered border. A graceful choice for pujas, family functions and daytime celebrations."),
    ("5165e8f5-319e-428b-a540-6076a3dee125.jpeg", "Crimson Embellished Festive Saree", "Saaree", "Party/festive wear", 2799, 5,
     "Crimson red saree with all-over sequin and gota embellishment and a scalloped border. A show-stopping drape for receptions and sangeet nights."),
    ("66c1e3d6-17ee-4f50-b3ee-8dcf3ded2f1b.jpeg", "Blue Bandhani Gota Saree", "Saaree", "Elegant", 1599, 12,
     "Classic blue bandhani saree finished with a shimmering gota-patti border. Soft georgette that is easy to carry all day."),
    ("6b9ee44f-2711-45b1-bdb9-aba2e7981d53.jpeg", "Purple Bandhani Georgette Saree", "Saaree", "Daily wear", 1199, 15,
     "Everyday purple bandhani saree in flowy georgette with a neat gota border and motif buttis. Light, comfortable and fuss-free."),
    ("74d9772c-f0fa-4f25-ae2e-890955d990b3.jpeg", "Royal Blue Bandhani Saree", "Saaree", "Daily wear", 1199, 15,
     "Vibrant royal blue bandhani saree with a gota border and a single embellished motif. A reliable everyday festive staple."),
    ("79470239-5bee-4937-8955-89af590205a1.jpeg", "Red Bandhani Floral Saree", "Saaree", "Party/festive wear", 2599, 6,
     "Red bandhani saree layered with multi-colour floral embroidery along the pallu and hem. Pairs beautifully with gold jewellery."),
    ("89d2f999-693a-465b-8c45-cb8dfe007948.jpeg", "Rust Orange Embroidered Saree", "Saaree", "Party/festive wear", 2899, 5,
     "Rust orange saree with dense cream thread embroidery and a scalloped border. A warm, regal look for festive gatherings."),
    ("b5e468c5-7052-4f00-b85c-7e2754993d53.jpeg", "Purple Bandhani Gota Saree", "Saaree", "Elegant", 1799, 9,
     "Elegant purple bandhani saree with a wide gota-patti border and mirror motifs. Festive yet comfortable for long celebrations."),
    # ---------------- Suits ----------------
    ("02d01a1c-d2e1-4506-8498-10f8da60b24d.jpeg", "Green Bandhani Suit Set (Unstitched)", "Suits", "Elegant", 1499, 8,
     "Unstitched green bandhani suit set with gota-patti embroidery and a contrasting red dupatta. Includes top, bottom and dupatta fabric."),
    ("4e80de08-32e0-411f-976b-c5c2467517f0.jpeg", "Lemon Floral Printed Suit", "Suits", "Daily wear", 1399, 12,
     "Soft lemon-yellow georgette suit with hand-painted floral print and delicate neckline embroidery. Comes with kurta, pant and dupatta."),
    ("b9d83875-0c42-41ea-baf7-4c4f35fc485d.jpeg", "Pastel Yellow Organza Suit", "Suits", "Daily wear", 1599, 10,
     "Pastel yellow organza suit with painterly floral motifs and a sheer dupatta. Breezy and graceful for daytime occasions."),
    # ---------------- Lehenga ----------------
    ("2145dcc4-fa85-4187-af56-f06ce34b5b07.jpeg", "Bottle Green Bandhani Lehenga", "Lehenga", None, 3499, 5,
     "Bottle green bandhani lehenga with gold embroidery and a contrasting red bandhani dupatta. A festive favourite for garba and weddings."),
    ("a2a4be3a-ff95-463d-ac48-736cce8f91d6.jpeg", "Emerald Green Festive Lehenga", "Lehenga", None, 3299, 6,
     "Emerald green lehenga with mirror and floral embroidery, paired with a sheer red bandhani dupatta. Twirl-worthy and comfortable."),
    ("372e47f9-c3a4-4d8b-ae01-41f9933ecd0a.jpeg", "Pink & Orange Bridal Lehenga", "Lehenga", None, 5999, 3,
     "Opulent pink and orange bridal lehenga with heavy zari, figurative motifs and an elephant border. A grand choice for the bride or close family."),
    ("3db50410-bdeb-48bc-8d00-fcc4d4559664.jpeg", "Red & Ivory Rajwadi Lehenga", "Lehenga", None, 5499, 3,
     "Red and ivory Rajwadi lehenga with traditional procession motifs, gota-patti work and a richly woven red dupatta. Bridal heirloom craftsmanship."),
    ("8f5d8854-d517-42c0-8c02-40691942c186.jpeg", "Ivory & Red Heritage Lehenga", "Lehenga", None, 5999, 2,
     "Ivory and red heritage lehenga with woven figures, elephants and gold zari, styled with a red embroidered dupatta. Statement bridal wear."),
    ("924a8221-1757-4dc2-9ec3-c0d39b4e1545.jpeg", "Ivory Red Rajwadi Lehenga", "Lehenga", None, 5299, 3,
     "Ivory and red Rajwadi lehenga with an intricate procession weave and a draped red dupatta. Timeless festive grandeur."),
    ("c72a3aa1-086e-4cc9-935d-b496474199f5.jpeg", "Rose Pink Bridal Lehenga", "Lehenga", None, 5799, 3,
     "Rose pink bridal lehenga with peacock and figurative zari motifs and a banarasi-style dupatta. Romantic and regal."),
    ("de750079-f17b-4ff5-a2a7-312e1737211c.jpeg", "Pink Rajwadi Bridal Lehenga", "Lehenga", None, 4999, 4,
     "Pink Rajwadi bridal lehenga with dancing-figure motifs, gota work and a bandhani-weave dupatta. A festive showpiece."),
    ("ffa64f26-82eb-4bf3-9732-82f51cbae4f8.jpeg", "Orange & Pink Bridal Lehenga", "Lehenga", None, 4799, 4,
     "Vibrant orange and pink bridal lehenga with elephant and procession borders, heavy zari and a pink bandhani dupatta."),
    # ---------------- Jewellery ----------------
    ("25a63579-d6fb-4827-abdc-ea6a5e37b6da.jpeg", "Gold-Plated Long Chain Necklace", "Jewellery", None, 899, 20,
     "Delicate gold-plated long chain with beaded detailing. A versatile layering piece that complements sarees and suits alike."),
]


def store_image(src_path):
    """Downscale and save a source image into UPLOAD_DIR; return the new filename."""
    fname = f"{secrets.token_hex(12)}.jpg"
    dest = os.path.join(UPLOAD_DIR, fname)
    img = Image.open(src_path)
    img = img.convert("RGB")
    img.thumbnail(MAX_IMAGE_SIZE)
    img.save(dest, quality=88)
    return fname


def main():
    init_db()
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    db = sqlite3.connect(DB_PATH)
    db.row_factory = sqlite3.Row

    # Remove any existing products and their image files (demo/seed data).
    old = db.execute("SELECT image FROM product").fetchall()
    for row in old:
        p = os.path.join(UPLOAD_DIR, row["image"])
        if os.path.exists(p):
            os.remove(p)
    db.execute("DELETE FROM product")
    db.commit()
    print(f"Cleared {len(old)} existing product(s).")

    base = datetime.now()
    added = 0
    for i, (fname, name, cat, sub, price, stock, desc) in enumerate(PRODUCTS):
        src = os.path.join(SOURCE_DIR, fname)
        if not os.path.exists(src):
            print(f"  ! missing source image, skipping: {fname}")
            continue
        image = store_image(src)
        db.execute(
            """INSERT INTO product
               (name, description, price, category, subcategory, image, stock, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (name, desc, float(price), cat, sub, image, stock,
             (base - timedelta(seconds=i)).isoformat()),
        )
        added += 1
        label = f"{cat}" + (f" / {sub}" if sub else "")
        print(f"  + {name}  (₹{price}, {label}, stock {stock})")

    db.commit()
    db.close()
    print(f"\nImported {added} products.")


if __name__ == "__main__":
    main()
