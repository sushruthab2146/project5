# InspireBoard

InspireBoard is a simple Pinterest-inspired web application built with Python Flask and SQLite.
Users can share images, save ideas to personal boards, browse products from sellers, and place
orders — all in one place.

## Features

- **User registration & login** — customers and sellers, with hashed passwords and sessions.
- **Home page** — masonry wall of uploaded ideas plus a marketplace of products.
- **Image upload** — any logged-in user can share an idea with title, description and category.
- **Search** — search ideas and products by name, description or category.
- **Save to boards** — save any pin into a personal board (or create a new board on the spot).
- **Product listing** — sellers can list products with image, price, description and stock.
- **Shopping cart** — add, update and remove products; stock is validated.
- **Place order** — checkout creates an order snapshot and reduces product stock.
- **My profile** — manage profile, boards, uploaded pins, listed products and order history.

## Tech stack

| Layer     | Technology              |
| --------- | ----------------------- |
| Frontend  | HTML, CSS, JavaScript   |
| Backend   | Python Flask            |
| Database  | SQLite                  |
| Editor    | VS Code                 |
| Browser   | Google Chrome           |

No React, MongoDB or AI services are required.

## Getting started

1. Install Python 3.9+.
2. Install dependencies (Flask):

   ```powershell
   python -m pip install -r requirements.txt
   ```

3. Create the database and optional demo data:

   ```powershell
   python seed.py
   ```

   If you prefer an empty database, skip this step — the app creates the tables on first run.

4. Start the app:

   ```powershell
   python app.py
   ```

5. Open <http://127.0.0.1:5001> in your browser.

   Port 5001 is the default to avoid clashing with other Flask projects. To use a
   different port, set it before starting: `$env:PORT=5002; python app.py`

## Demo accounts (after running `seed.py`)

| Role          | Email                     | Password    |
| ------------- | ------------------------- | ----------- |
| Customer      | demo@inspireboard.com     | password123 |
| Seller        | seller@inspireboard.com   | password123 |
| Creator       | nina@inspireboard.com     | password123 |

You can also register your own account and choose the "Seller" role to list products.

## Project structure

```
project 5/
├── app.py                 # Flask application, routes, database helpers
├── seed.py                # Creates demo users, pins, products and boards
├── requirements.txt
├── inspireboard.db        # SQLite database (created automatically)
├── static/
│   ├── css/style.css
│   ├── js/main.js
│   └── uploads/           # Uploaded images and seeded placeholder art
└── templates/
    ├── base.html
    ├── index.html
    ├── register.html
    ├── login.html
    ├── upload.html
    ├── pin_detail.html
    ├── search.html
    ├── boards.html
    ├── board_detail.html
    ├── product_new.html
    ├── product_detail.html
    ├── cart.html
    ├── orders.html
    ├── profile.html
    ├── 404.html
    └── 403.html
```

## Main routes

| Route                          | Purpose                                  |
| ------------------------------ | ---------------------------------------- |
| `/`                            | Home: ideas and products                 |
| `/register`, `/login`, `/logout` | Authentication                         |
| `/upload`                      | Upload a pin                             |
| `/pin/<id>`                    | Pin detail and save to board             |
| `/search?q=`                   | Search ideas and products                |
| `/boards`                      | Manage boards                            |
| `/products/new`                | Sellers: list a product                  |
| `/product/<id>`                | Product detail and add to cart           |
| `/cart`                        | Shopping cart                            |
| `/checkout`                    | Place order                              |
| `/orders`                      | Order history                            |
| `/profile`                     | Profile and content management           |

## Notes

- All product prices are displayed in Indian Rupees (₹ / INR).
- The development server uses debug mode. For production set a strong `SECRET_KEY`
  environment variable and disable debug.
- Uploaded files are limited to PNG, JPG, JPEG, GIF and WEBP (max 8 MB) to keep the
  prototype safe; seeded demo images use SVG placeholders.
- Passwords are stored using Werkzeug's password hashing, and all database access uses
  parameterized SQL queries.
