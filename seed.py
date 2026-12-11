import os
import sqlite3

from werkzeug.security import generate_password_hash

from app import DB_PATH, UPLOAD_DIR, init_db

PINS = [
    ("Mountain Escape", "Travel", "A quiet weekend in the mountains, crisp air and endless views.", "#312e81", "#2563eb", "\U0001F3D4\uFE0F"),
    ("Autumn Latte", "Food", "Warm spices, steamed milk and the perfect autumn afternoon.", "#7c2d12", "#f59e0b", "\u2615"),
    ("Abstract Bloom", "Art", "Bold shapes and soft colours for a playful gallery wall.", "#9d174d", "#7c3aed", "\U0001F3A8"),
    ("Minimal Interior", "Home", "Clean lines, natural textures and lots of light.", "#134e4a", "#14b8a6", "\U0001F6CB\uFE0F"),
    ("Street Style", "Fashion", "Everyday layers with a monochrome twist.", "#111827", "#4b5563", "\U0001F457"),
    ("Coastal Calm", "Nature", "Sea breeze, soft waves and a pastel sky.", "#075985", "#38bdf8", "\U0001F30A"),
    ("Cozy Reading Nook", "Home", "A chair by the window, a stack of books and a warm drink.", "#78350f", "#d97706", "\U0001F4DA"),
    ("City Lights", "Travel", "Purple evenings and glowing streets downtown.", "#1e1b4b", "#7c3aed", "\U0001F303"),
]

PRODUCTS = [
    ("Handmade Ceramic Vase", "Home", "Wheel-thrown stoneware vase with a matte glaze. Each piece is unique.", 1299.00, 12, "#7c3aed", "#c4b5fd"),
    ("Canvas Tote Bag", "Fashion", "Sturdy cotton canvas tote, perfect for markets and everyday errands.", 899.00, 30, "#b45309", "#fbbf24"),
    ("Botanical Art Print", "Art", "A3 giclee print of an original botanical illustration on textured paper.", 1499.00, 15, "#166534", "#86efac"),
    ("Handmade Stoneware Mug", "Home", "Comfortable 350ml mug, dishwasher safe, glazed in soft cream.", 599.00, 40, "#0f766e", "#5eead4"),
    ("Linen Cushion Cover", "Home", "Natural linen cushion cover with a hidden zip. Insert not included.", 1199.00, 20, "#9a3412", "#fdba74"),
    ("Walnut Desk Lamp", "Home", "Warm LED desk lamp with a solid walnut base and adjustable head.", 2499.00, 8, "#422006", "#d6a55c"),
    ("Wanderlust Poster", "Travel", "Museum-quality travel poster printed on 200gsm matte paper.", 799.00, 25, "#0369a1", "#7dd3fc"),
    ("Organic Coffee Beans", "Food", "Single-origin medium roast, 500g bag, notes of cocoa and orange.", 549.00, 50, "#3f2d20", "#b07d52"),
]


def make_svg(filename, width, height, title, color_a, color_b, symbol):
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">
  <defs>
    <linearGradient id="g" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="{color_a}"/>
      <stop offset="100%" stop-color="{color_b}"/>
    </linearGradient>
  </defs>
  <rect width="{width}" height="{height}" fill="url(#g)"/>
  <circle cx="{int(width * 0.85)}" cy="{int(height * 0.14)}" r="{int(width * 0.28)}" fill="#ffffff" opacity="0.14"/>
  <circle cx="{int(width * 0.12)}" cy="{int(height * 0.85)}" r="{int(width * 0.34)}" fill="#ffffff" opacity="0.10"/>
  <text x="50%" y="{int(height * 0.46)}" text-anchor="middle" font-family="Segoe UI, Arial, sans-serif" font-size="{max(26, int(width * 0.075))}" font-weight="700" fill="#ffffff">{title}</text>
  <text x="50%" y="{int(height * 0.57)}" text-anchor="middle" font-family="Segoe UI Emoji, Segoe UI, sans-serif" font-size="{int(width * 0.16)}">{symbol}</text>
</svg>
"""
    with open(os.path.join(UPLOAD_DIR, filename), "w", encoding="utf-8") as handle:
        handle.write(svg)


def main():
    init_db()
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")

    existing = conn.execute("SELECT COUNT(*) AS total FROM users").fetchone()["total"]
    if existing:
        print("Database already contains data. Seed skipped.")
        conn.close()
        return

    password = generate_password_hash("password123")
    users = [
        ("Ava Customer", "demo@inspireboard.com", password, "customer"),
        ("Sam Seller", "seller@inspireboard.com", password, "seller"),
        ("Nina Creator", "nina@inspireboard.com", password, "customer"),
    ]
    conn.executemany(
        "INSERT INTO users (name, email, password_hash, role) VALUES (?, ?, ?, ?)",
        users,
    )

    demo_id = conn.execute(
        "SELECT id FROM users WHERE email = ?", ("demo@inspireboard.com",)
    ).fetchone()["id"]
    seller_id = conn.execute(
        "SELECT id FROM users WHERE email = ?", ("seller@inspireboard.com",)
    ).fetchone()["id"]
    nina_id = conn.execute(
        "SELECT id FROM users WHERE email = ?", ("nina@inspireboard.com",)
    ).fetchone()["id"]

    pin_ids = []
    authors = [demo_id, nina_id, demo_id, nina_id, demo_id, nina_id, demo_id, nina_id]
    for index, (title, category, description, color_a, color_b, symbol) in enumerate(PINS, start=1):
        filename = f"seed_pin_{index}.svg"
        make_svg(filename, 600, 800, title, color_a, color_b, symbol)
        cursor = conn.execute(
            "INSERT INTO pins (user_id, title, description, category, image) VALUES (?, ?, ?, ?, ?)",
            (authors[index - 1], title, description, category, filename),
        )
        pin_ids.append(cursor.lastrowid)

    for index, (title, category, description, price, stock, color_a, color_b) in enumerate(PRODUCTS, start=1):
        filename = f"seed_product_{index}.svg"
        make_svg(filename, 600, 600, title, color_a, color_b, "\U0001F6CD\uFE0F")
        conn.execute(
            """
            INSERT INTO products (seller_id, title, description, category, price, image, stock)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (seller_id, title, description, category, price, filename, stock),
        )

    conn.execute(
        "INSERT INTO boards (user_id, name) VALUES (?, ?)", (demo_id, "Dream Home")
    )
    home_board = conn.execute("SELECT last_insert_rowid() AS id").fetchone()["id"]
    conn.execute(
        "INSERT INTO boards (user_id, name) VALUES (?, ?)", (demo_id, "Travel Plans")
    )
    travel_board = conn.execute("SELECT last_insert_rowid() AS id").fetchone()["id"]

    for pin_index in (4, 6, 7):
        conn.execute(
            "INSERT INTO board_items (board_id, pin_id) VALUES (?, ?)",
            (home_board, pin_ids[pin_index - 1]),
        )
    for pin_index in (1, 8):
        conn.execute(
            "INSERT INTO board_items (board_id, pin_id) VALUES (?, ?)",
            (travel_board, pin_ids[pin_index - 1]),
        )

    conn.commit()
    conn.close()

    print("Seed complete.")
    print("  Customer: demo@inspireboard.com / password123")
    print("  Seller:   seller@inspireboard.com / password123")
    print("  Creator:  nina@inspireboard.com / password123")


if __name__ == "__main__":
    main()
