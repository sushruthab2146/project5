import os
import sqlite3
import uuid
from functools import wraps

from flask import (
    Flask,
    abort,
    flash,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "inspireboard.db")
UPLOAD_DIR = os.path.join(BASE_DIR, "static", "uploads")
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp"}

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "inspireboard-dev-secret")
app.config["MAX_CONTENT_LENGTH"] = 8 * 1024 * 1024

os.makedirs(UPLOAD_DIR, exist_ok=True)

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'customer',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS pins (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    title TEXT NOT NULL,
    description TEXT,
    category TEXT,
    image TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS boards (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    name TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS board_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    board_id INTEGER NOT NULL,
    pin_id INTEGER NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (board_id, pin_id),
    FOREIGN KEY (board_id) REFERENCES boards (id) ON DELETE CASCADE,
    FOREIGN KEY (pin_id) REFERENCES pins (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS products (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    seller_id INTEGER NOT NULL,
    title TEXT NOT NULL,
    description TEXT,
    category TEXT,
    price REAL NOT NULL,
    image TEXT NOT NULL,
    stock INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (seller_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS cart_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    product_id INTEGER NOT NULL,
    quantity INTEGER NOT NULL DEFAULT 1,
    UNIQUE (user_id, product_id),
    FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE,
    FOREIGN KEY (product_id) REFERENCES products (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    total REAL NOT NULL,
    status TEXT NOT NULL DEFAULT 'Placed',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS order_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id INTEGER NOT NULL,
    product_id INTEGER,
    title TEXT NOT NULL,
    price REAL NOT NULL,
    quantity INTEGER NOT NULL,
    FOREIGN KEY (order_id) REFERENCES orders (id) ON DELETE CASCADE
);
"""


def init_db():
    conn = sqlite3.connect(DB_PATH)
    conn.executescript(SCHEMA)
    conn.commit()
    conn.close()


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(exception):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def current_user():
    user_id = session.get("user_id")
    if not user_id:
        return None
    return get_db().execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()


@app.context_processor
def inject_globals():
    user = current_user()
    cart_count = 0
    if user:
        row = get_db().execute(
            "SELECT COALESCE(SUM(quantity), 0) AS total FROM cart_items WHERE user_id = ?",
            (user["id"],),
        ).fetchone()
        cart_count = row["total"]
    return {"current_user": user, "cart_count": cart_count}


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("user_id"):
            flash("Please log in to continue.", "error")
            return redirect(url_for("login", next=request.path))
        return view(*args, **kwargs)

    return wrapped


def seller_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        user = current_user()
        if user is None:
            flash("Please log in to continue.", "error")
            return redirect(url_for("login", next=request.path))
        if user["role"] != "seller":
            flash("Only sellers can manage products.", "error")
            return redirect(url_for("index"))
        return view(*args, **kwargs)

    return wrapped


def is_valid_filename(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def save_image(file):
    if not file or not file.filename or not is_valid_filename(file.filename):
        return None
    extension = file.filename.rsplit(".", 1)[1].lower()
    name = f"{uuid.uuid4().hex}.{extension}"
    file.save(os.path.join(UPLOAD_DIR, name))
    return name


def delete_image(name):
    if not name:
        return
    path = os.path.join(UPLOAD_DIR, name)
    try:
        if os.path.isfile(path):
            os.remove(path)
    except OSError:
        pass


@app.route("/")
def index():
    db = get_db()
    pins = db.execute(
        """
        SELECT p.*, u.name AS author
        FROM pins p JOIN users u ON u.id = p.user_id
        ORDER BY p.id DESC LIMIT 60
        """
    ).fetchall()
    products = db.execute(
        """
        SELECT pr.*, u.name AS seller_name
        FROM products pr JOIN users u ON u.id = pr.seller_id
        ORDER BY pr.id DESC LIMIT 30
        """
    ).fetchall()
    categories = db.execute(
        """
        SELECT p.category, p.image,
            (SELECT COUNT(*) FROM pins x WHERE x.category = p.category) AS pin_count
        FROM pins p
        WHERE p.id = (SELECT MAX(x2.id) FROM pins x2 WHERE x2.category = p.category)
          AND p.category IS NOT NULL AND p.category <> ''
        ORDER BY p.category
        """
    ).fetchall()
    return render_template(
        "index.html", pins=pins, products=products, categories=categories
    )


@app.route("/register", methods=["GET", "POST"])
def register():
    if session.get("user_id"):
        return redirect(url_for("index"))

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        role = request.form.get("role", "customer")
        if role not in ("customer", "seller"):
            role = "customer"

        error = None
        if not name:
            error = "Please enter your name."
        elif not email or "@" not in email:
            error = "Please enter a valid email address."
        elif len(password) < 6:
            error = "Password must be at least 6 characters long."
        else:
            existing = get_db().execute(
                "SELECT id FROM users WHERE email = ?", (email,)
            ).fetchone()
            if existing:
                error = "An account with that email already exists."

        if error:
            flash(error, "error")
            return render_template("register.html", name=name, email=email, role=role)

        db = get_db()
        cursor = db.execute(
            "INSERT INTO users (name, email, password_hash, role) VALUES (?, ?, ?, ?)",
            (name, email, generate_password_hash(password), role),
        )
        db.commit()
        session.clear()
        session["user_id"] = cursor.lastrowid
        flash(f"Welcome to InspireBoard, {name}!", "success")
        return redirect(url_for("index"))

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if session.get("user_id"):
        return redirect(url_for("index"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = get_db().execute(
            "SELECT * FROM users WHERE email = ?", (email,)
        ).fetchone()

        if user is None or not check_password_hash(user["password_hash"], password):
            flash("Invalid email or password.", "error")
            return render_template("login.html", email=email)

        session.clear()
        session["user_id"] = user["id"]
        flash(f"Welcome back, {user['name']}!", "success")

        next_url = request.form.get("next") or request.args.get("next")
        if next_url and next_url.startswith("/"):
            return redirect(next_url)
        return redirect(url_for("index"))

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("index"))


@app.route("/upload", methods=["GET", "POST"])
@login_required
def upload():
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        category = request.form.get("category", "").strip()
        file = request.files.get("image")

        if not title or not file or not file.filename:
            flash("A title and an image are required.", "error")
        else:
            image = save_image(file)
            if image is None:
                flash("Please upload a valid image (PNG, JPG, JPEG, GIF or WEBP).", "error")
            else:
                db = get_db()
                db.execute(
                    "INSERT INTO pins (user_id, title, description, category, image) VALUES (?, ?, ?, ?, ?)",
                    (session["user_id"], title, description, category or "Other", image),
                )
                db.commit()
                flash("Your idea has been uploaded.", "success")
                return redirect(url_for("profile"))

    return render_template("upload.html")


@app.route("/pin/<int:pin_id>")
def pin_detail(pin_id):
    db = get_db()
    pin = db.execute(
        """
        SELECT p.*, u.name AS author
        FROM pins p JOIN users u ON u.id = p.user_id
        WHERE p.id = ?
        """,
        (pin_id,),
    ).fetchone()
    if pin is None:
        abort(404)

    boards = []
    saved_board_ids = set()
    if session.get("user_id"):
        boards = db.execute(
            "SELECT * FROM boards WHERE user_id = ? ORDER BY name", (session["user_id"],)
        ).fetchall()
        rows = db.execute(
            """
            SELECT b.id FROM boards b
            JOIN board_items bi ON bi.board_id = b.id
            WHERE b.user_id = ? AND bi.pin_id = ?
            """,
            (session["user_id"], pin_id),
        ).fetchall()
        saved_board_ids = {row["id"] for row in rows}

    return render_template(
        "pin_detail.html", pin=pin, boards=boards, saved_board_ids=saved_board_ids
    )


@app.route("/pin/<int:pin_id>/save", methods=["POST"])
@login_required
def pin_save(pin_id):
    db = get_db()
    pin = db.execute("SELECT id FROM pins WHERE id = ?", (pin_id,)).fetchone()
    if pin is None:
        abort(404)

    new_board = request.form.get("new_board", "").strip()
    board_id = request.form.get("board_id", type=int)

    if new_board:
        cursor = db.execute(
            "INSERT INTO boards (user_id, name) VALUES (?, ?)",
            (session["user_id"], new_board),
        )
        board_id = cursor.lastrowid

    if not board_id:
        flash("Choose a board or create one to save this pin.", "error")
        return redirect(url_for("pin_detail", pin_id=pin_id))

    board = db.execute(
        "SELECT * FROM boards WHERE id = ? AND user_id = ?",
        (board_id, session["user_id"]),
    ).fetchone()
    if board is None:
        flash("That board could not be found.", "error")
        return redirect(url_for("pin_detail", pin_id=pin_id))

    exists = db.execute(
        "SELECT id FROM board_items WHERE board_id = ? AND pin_id = ?",
        (board_id, pin_id),
    ).fetchone()
    if exists:
        flash("This pin is already saved to that board.", "info")
    else:
        db.execute(
            "INSERT INTO board_items (board_id, pin_id) VALUES (?, ?)",
            (board_id, pin_id),
        )
        flash(f'Saved to "{board["name"]}".', "success")
    db.commit()
    return redirect(url_for("pin_detail", pin_id=pin_id))


@app.route("/pin/<int:pin_id>/delete", methods=["POST"])
@login_required
def pin_delete(pin_id):
    db = get_db()
    pin = db.execute("SELECT * FROM pins WHERE id = ?", (pin_id,)).fetchone()
    if pin is None:
        abort(404)
    if pin["user_id"] != session["user_id"]:
        abort(403)

    db.execute("DELETE FROM pins WHERE id = ?", (pin_id,))
    db.commit()
    delete_image(pin["image"])
    flash("Pin deleted.", "success")
    return redirect(url_for("profile"))


@app.route("/boards", methods=["GET", "POST"])
@login_required
def boards():
    db = get_db()

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        if not name:
            flash("Please give the board a name.", "error")
        else:
            db.execute(
                "INSERT INTO boards (user_id, name) VALUES (?, ?)",
                (session["user_id"], name),
            )
            db.commit()
            flash(f'Board "{name}" created.', "success")
        return redirect(url_for("boards"))

    rows = db.execute(
        """
        SELECT b.id, b.name, b.created_at, COUNT(bi.id) AS pin_count,
            (SELECT p.image FROM board_items x
             JOIN pins p ON p.id = x.pin_id
             WHERE x.board_id = b.id ORDER BY x.id DESC LIMIT 1) AS cover
        FROM boards b
        LEFT JOIN board_items bi ON bi.board_id = b.id
        WHERE b.user_id = ?
        GROUP BY b.id
        ORDER BY b.created_at DESC, b.id DESC
        """,
        (session["user_id"],),
    ).fetchall()
    return render_template("boards.html", boards=rows)


@app.route("/board/<int:board_id>")
@login_required
def board_detail(board_id):
    db = get_db()
    board = db.execute(
        "SELECT * FROM boards WHERE id = ? AND user_id = ?",
        (board_id, session["user_id"]),
    ).fetchone()
    if board is None:
        abort(404)

    pins = db.execute(
        """
        SELECT p.*, u.name AS author
        FROM pins p
        JOIN board_items bi ON bi.pin_id = p.id
        JOIN users u ON u.id = p.user_id
        WHERE bi.board_id = ?
        ORDER BY bi.id DESC
        """,
        (board_id,),
    ).fetchall()
    return render_template("board_detail.html", board=board, pins=pins)


@app.route("/board/<int:board_id>/remove/<int:pin_id>", methods=["POST"])
@login_required
def board_remove(board_id, pin_id):
    db = get_db()
    board = db.execute(
        "SELECT * FROM boards WHERE id = ? AND user_id = ?",
        (board_id, session["user_id"]),
    ).fetchone()
    if board is None:
        abort(404)

    db.execute(
        "DELETE FROM board_items WHERE board_id = ? AND pin_id = ?", (board_id, pin_id)
    )
    db.commit()
    flash("Pin removed from board.", "success")
    return redirect(url_for("board_detail", board_id=board_id))


@app.route("/board/<int:board_id>/delete", methods=["POST"])
@login_required
def board_delete(board_id):
    db = get_db()
    board = db.execute(
        "SELECT * FROM boards WHERE id = ? AND user_id = ?",
        (board_id, session["user_id"]),
    ).fetchone()
    if board is None:
        abort(404)

    db.execute("DELETE FROM boards WHERE id = ?", (board_id,))
    db.commit()
    flash("Board deleted.", "success")
    return redirect(url_for("boards"))


@app.route("/search")
def search():
    q = request.args.get("q", "").strip()
    kind = request.args.get("type", "all")
    if kind not in ("all", "pins", "products"):
        kind = "all"

    pins = []
    products = []
    if q:
        db = get_db()
        like = f"%{q}%"
        if kind in ("all", "pins"):
            pins = db.execute(
                """
                SELECT p.*, u.name AS author
                FROM pins p JOIN users u ON u.id = p.user_id
                WHERE p.title LIKE ? OR p.description LIKE ? OR p.category LIKE ?
                ORDER BY p.id DESC
                """,
                (like, like, like),
            ).fetchall()
        if kind in ("all", "products"):
            products = db.execute(
                """
                SELECT pr.*, u.name AS seller_name
                FROM products pr JOIN users u ON u.id = pr.seller_id
                WHERE pr.title LIKE ? OR pr.description LIKE ? OR pr.category LIKE ?
                ORDER BY pr.id DESC
                """,
                (like, like, like),
            ).fetchall()

    return render_template(
        "search.html", q=q, kind=kind, pins=pins, products=products
    )


@app.route("/products/new", methods=["GET", "POST"])
@seller_required
def product_new():
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        category = request.form.get("category", "").strip()
        price_raw = request.form.get("price", "").strip()
        stock_raw = request.form.get("stock", "1").strip()
        file = request.files.get("image")

        error = None
        price = None
        stock = 1
        try:
            price = float(price_raw)
            if price <= 0:
                error = "Price must be greater than zero."
        except ValueError:
            error = "Please enter a valid price."
        try:
            stock = int(stock_raw)
            if stock < 0:
                error = error or "Stock cannot be negative."
        except ValueError:
            error = error or "Please enter a valid stock quantity."

        if not title:
            error = error or "A product title is required."
        if not file or not file.filename:
            error = error or "A product image is required."

        if error:
            flash(error, "error")
            return render_template(
                "product_new.html",
                title=title,
                description=description,
                category=category,
                price=price_raw,
                stock=stock_raw,
            )

        image = save_image(file)
        if image is None:
            flash("Please upload a valid image (PNG, JPG, JPEG, GIF or WEBP).", "error")
            return render_template(
                "product_new.html",
                title=title,
                description=description,
                category=category,
                price=price_raw,
                stock=stock_raw,
            )

        db = get_db()
        db.execute(
            """
            INSERT INTO products (seller_id, title, description, category, price, image, stock)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                session["user_id"],
                title,
                description,
                category or "Other",
                price,
                image,
                stock,
            ),
        )
        db.commit()
        flash("Product listed successfully.", "success")
        return redirect(url_for("profile"))

    return render_template("product_new.html")


@app.route("/product/<int:product_id>")
def product_detail(product_id):
    db = get_db()
    product = db.execute(
        """
        SELECT pr.*, u.name AS seller_name
        FROM products pr JOIN users u ON u.id = pr.seller_id
        WHERE pr.id = ?
        """,
        (product_id,),
    ).fetchone()
    if product is None:
        abort(404)
    return render_template("product_detail.html", product=product)


@app.route("/product/<int:product_id>/delete", methods=["POST"])
@seller_required
def product_delete(product_id):
    db = get_db()
    product = db.execute(
        "SELECT * FROM products WHERE id = ?", (product_id,)
    ).fetchone()
    if product is None:
        abort(404)
    if product["seller_id"] != session["user_id"]:
        abort(403)

    db.execute("DELETE FROM products WHERE id = ?", (product_id,))
    db.commit()
    delete_image(product["image"])
    flash("Product deleted.", "success")
    return redirect(url_for("profile"))


@app.route("/cart")
@login_required
def cart():
    db = get_db()
    items = db.execute(
        """
        SELECT ci.id AS item_id, ci.quantity, pr.id AS product_id,
               pr.title, pr.price, pr.image, pr.stock, u.name AS seller_name
        FROM cart_items ci
        JOIN products pr ON pr.id = ci.product_id
        JOIN users u ON u.id = pr.seller_id
        WHERE ci.user_id = ?
        ORDER BY ci.id DESC
        """,
        (session["user_id"],),
    ).fetchall()
    total = sum(item["price"] * item["quantity"] for item in items)
    return render_template("cart.html", items=items, total=total)


@app.route("/cart/add/<int:product_id>", methods=["POST"])
@login_required
def cart_add(product_id):
    db = get_db()
    product = db.execute(
        "SELECT * FROM products WHERE id = ?", (product_id,)
    ).fetchone()
    if product is None:
        abort(404)

    try:
        quantity = int(request.form.get("quantity", 1))
    except (TypeError, ValueError):
        quantity = 1
    quantity = max(1, quantity)

    if product["stock"] < 1:
        flash("This product is out of stock.", "error")
        return redirect(url_for("product_detail", product_id=product_id))

    existing = db.execute(
        "SELECT * FROM cart_items WHERE user_id = ? AND product_id = ?",
        (session["user_id"], product_id),
    ).fetchone()
    if existing:
        new_quantity = min(product["stock"], existing["quantity"] + quantity)
        db.execute(
            "UPDATE cart_items SET quantity = ? WHERE id = ?",
            (new_quantity, existing["id"]),
        )
    else:
        db.execute(
            "INSERT INTO cart_items (user_id, product_id, quantity) VALUES (?, ?, ?)",
            (session["user_id"], product_id, min(product["stock"], quantity)),
        )
    db.commit()
    flash("Added to your cart.", "success")
    return redirect(url_for("cart"))


@app.route("/cart/update/<int:item_id>", methods=["POST"])
@login_required
def cart_update(item_id):
    db = get_db()
    item = db.execute(
        """
        SELECT ci.*, pr.stock
        FROM cart_items ci JOIN products pr ON pr.id = ci.product_id
        WHERE ci.id = ? AND ci.user_id = ?
        """,
        (item_id, session["user_id"]),
    ).fetchone()
    if item is None:
        abort(404)

    try:
        quantity = int(request.form.get("quantity", 1))
    except (TypeError, ValueError):
        quantity = 1

    if quantity <= 0:
        db.execute("DELETE FROM cart_items WHERE id = ?", (item_id,))
    else:
        db.execute(
            "UPDATE cart_items SET quantity = ? WHERE id = ?",
            (min(quantity, item["stock"]), item_id),
        )
    db.commit()
    return redirect(url_for("cart"))


@app.route("/cart/remove/<int:item_id>", methods=["POST"])
@login_required
def cart_remove(item_id):
    db = get_db()
    item = db.execute(
        "SELECT id FROM cart_items WHERE id = ? AND user_id = ?",
        (item_id, session["user_id"]),
    ).fetchone()
    if item is None:
        abort(404)

    db.execute("DELETE FROM cart_items WHERE id = ?", (item_id,))
    db.commit()
    flash("Item removed from cart.", "info")
    return redirect(url_for("cart"))


@app.route("/checkout", methods=["POST"])
@login_required
def checkout():
    db = get_db()
    items = db.execute(
        """
        SELECT ci.quantity, pr.id AS product_id, pr.title, pr.price, pr.stock
        FROM cart_items ci JOIN products pr ON pr.id = ci.product_id
        WHERE ci.user_id = ?
        """,
        (session["user_id"],),
    ).fetchall()

    if not items:
        flash("Your cart is empty.", "error")
        return redirect(url_for("cart"))

    for item in items:
        if item["stock"] < item["quantity"]:
            flash(
                f'Not enough stock for "{item["title"]}". Please update your cart.',
                "error",
            )
            return redirect(url_for("cart"))

    total = sum(item["price"] * item["quantity"] for item in items)
    cursor = db.execute(
        "INSERT INTO orders (user_id, total) VALUES (?, ?)",
        (session["user_id"], total),
    )
    order_id = cursor.lastrowid
    for item in items:
        db.execute(
            """
            INSERT INTO order_items (order_id, product_id, title, price, quantity)
            VALUES (?, ?, ?, ?, ?)
            """,
            (order_id, item["product_id"], item["title"], item["price"], item["quantity"]),
        )
        db.execute(
            "UPDATE products SET stock = stock - ? WHERE id = ?",
            (item["quantity"], item["product_id"]),
        )
    db.execute("DELETE FROM cart_items WHERE user_id = ?", (session["user_id"],))
    db.commit()
    flash("Order placed successfully. Thank you for shopping!", "success")
    return redirect(url_for("orders"))


@app.route("/orders")
@login_required
def orders():
    db = get_db()
    order_rows = db.execute(
        "SELECT * FROM orders WHERE user_id = ? ORDER BY id DESC",
        (session["user_id"],),
    ).fetchall()
    order_list = []
    for order in order_rows:
        items = db.execute(
            "SELECT * FROM order_items WHERE order_id = ? ORDER BY id", (order["id"],)
        ).fetchall()
        order_list.append({"order": order, "lines": items})
    return render_template("orders.html", orders=order_list)


@app.route("/profile")
@login_required
def profile():
    db = get_db()
    user = current_user()
    pins = db.execute(
        "SELECT * FROM pins WHERE user_id = ? ORDER BY id DESC", (user["id"],)
    ).fetchall()
    products = db.execute(
        "SELECT * FROM products WHERE seller_id = ? ORDER BY id DESC", (user["id"],)
    ).fetchall()
    board_rows = db.execute(
        """
        SELECT b.id, b.name, COUNT(bi.id) AS pin_count,
            (SELECT p.image FROM board_items x
             JOIN pins p ON p.id = x.pin_id
             WHERE x.board_id = b.id ORDER BY x.id DESC LIMIT 1) AS cover
        FROM boards b
        LEFT JOIN board_items bi ON bi.board_id = b.id
        WHERE b.user_id = ?
        GROUP BY b.id
        ORDER BY b.id DESC
        """,
        (user["id"],),
    ).fetchall()
    order_count = db.execute(
        "SELECT COUNT(*) AS total FROM orders WHERE user_id = ?", (user["id"],)
    ).fetchone()["total"]
    return render_template(
        "profile.html",
        user=user,
        pins=pins,
        products=products,
        boards=board_rows,
        order_count=order_count,
    )


@app.errorhandler(404)
def not_found(error):
    return render_template("404.html"), 404


@app.errorhandler(403)
def forbidden(error):
    return render_template("403.html"), 403


if __name__ == "__main__":
    init_db()
    port = int(os.environ.get("PORT", "5001"))
    app.run(debug=True, port=port)
