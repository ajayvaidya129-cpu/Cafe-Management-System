from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3, os
from functools import wraps
from datetime import datetime

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-this-secret-key")
DB = os.path.join(os.path.dirname(__file__), "cafe.db")

def db():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def init_db():
    with db() as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS users(
            id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL, phone TEXT, password TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'customer');
        CREATE TABLE IF NOT EXISTS menu(
            id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
            category TEXT NOT NULL, description TEXT, price REAL NOT NULL,
            image TEXT, available INTEGER NOT NULL DEFAULT 1);
        CREATE TABLE IF NOT EXISTS bookings(
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL,
            booking_date TEXT NOT NULL, booking_time TEXT NOT NULL,
            guests INTEGER NOT NULL, table_no INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'Pending', created_at TEXT NOT NULL,
            FOREIGN KEY(user_id) REFERENCES users(id));
        CREATE TABLE IF NOT EXISTS orders(
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL,
            items TEXT NOT NULL, subtotal REAL NOT NULL, gst REAL NOT NULL,
            total REAL NOT NULL, payment_method TEXT NOT NULL,
            payment_status TEXT NOT NULL DEFAULT 'Pending',
            status TEXT NOT NULL DEFAULT 'Received', created_at TEXT NOT NULL,
            FOREIGN KEY(user_id) REFERENCES users(id));
        """)
        count = con.execute("SELECT COUNT(*) FROM menu").fetchone()[0]
        if count == 0:
            sample = [
                ("Cappuccino","Coffee","Espresso with steamed milk",140,""),
                ("Cold Coffee","Coffee","Chilled creamy coffee",160,""),
                ("Veg Burger","Snacks","Crispy vegetable patty burger",130,""),
                ("Margherita Pizza","Pizza","Classic cheese pizza",220,""),
                ("French Fries","Snacks","Golden crispy fries",100,""),
                ("Paneer Sandwich","Snacks","Grilled paneer sandwich",150,""),
                ("Chocolate Brownie","Dessert","Warm chocolate brownie",120,""),
                ("Masala Tea","Beverages","Indian spiced tea",40,"")
            ]
            con.executemany("INSERT INTO menu(name,category,description,price,image) VALUES(?,?,?,?,?)", sample)
        admin = con.execute("SELECT id FROM users WHERE email=?", ("admin@cafe.com",)).fetchone()
        if not admin:
            con.execute("INSERT INTO users(name,email,phone,password,role) VALUES(?,?,?,?,?)",
                        ("Cafe Admin","admin@cafe.com","",generate_password_hash("Admin@123"),"admin"))

def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            flash("Please login to continue.", "warning")
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper

def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if session.get("role") != "admin":
            flash("Admin access required.", "warning")
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper

@app.context_processor
def common():
    return {"cart_count": sum(session.get("cart", {}).values()), "current_user": session.get("name")}

@app.route("/")
def home():
    with db() as con:
        items = con.execute("SELECT * FROM menu WHERE available=1 ORDER BY id DESC LIMIT 6").fetchall()
    return render_template("index.html", items=items)

@app.route("/menu")
def menu():
    category = request.args.get("category", "")
    with db() as con:
        if category:
            items = con.execute("SELECT * FROM menu WHERE available=1 AND category=? ORDER BY name", (category,)).fetchall()
        else:
            items = con.execute("SELECT * FROM menu WHERE available=1 ORDER BY category,name").fetchall()
        categories = [r["category"] for r in con.execute("SELECT DISTINCT category FROM menu WHERE available=1 ORDER BY category")]
    return render_template("menu.html", items=items, categories=categories, selected=category)

@app.post("/cart/add/<int:item_id>")
def add_cart(item_id):
    with db() as con:
        item = con.execute("SELECT id FROM menu WHERE id=? AND available=1", (item_id,)).fetchone()
    if not item:
        flash("This item is currently unavailable.", "warning")
    else:
        cart = session.get("cart", {})
        key = str(item_id)
        cart[key] = cart.get(key, 0) + 1
        session["cart"] = cart
        flash("Added to your cart.", "success")
    return redirect(request.referrer or url_for("menu"))

@app.route("/cart")
def cart():
    cart = session.get("cart", {})
    rows, subtotal = [], 0
    with db() as con:
        for item_id, qty in cart.items():
            item = con.execute("SELECT * FROM menu WHERE id=? AND available=1", (item_id,)).fetchone()
            if item:
                line = item["price"] * qty
                subtotal += line
                rows.append({"item": item, "qty": qty, "line": line})
    gst = round(subtotal * 0.05, 2)
    return render_template("cart.html", rows=rows, subtotal=subtotal, gst=gst, total=round(subtotal+gst,2))

@app.post("/cart/update")
def update_cart():
    cart = session.get("cart", {})
    for key in list(cart):
        try:
            qty = int(request.form.get(key, 0))
            if qty <= 0: cart.pop(key, None)
            else: cart[key] = min(qty, 20)
        except ValueError:
            pass
    session["cart"] = cart
    return redirect(url_for("cart"))

@app.post("/checkout")
@login_required
def checkout():
    cart = session.get("cart", {})
    if not cart:
        flash("Your cart is empty.", "warning")
        return redirect(url_for("menu"))
    rows, subtotal, labels = [], 0, []
    with db() as con:
        for item_id, qty in cart.items():
            item = con.execute("SELECT * FROM menu WHERE id=? AND available=1", (item_id,)).fetchone()
            if item:
                subtotal += item["price"] * qty
                labels.append(f'{item["name"]} x {qty}')
        if not labels:
            flash("No available items in your cart.", "warning")
            return redirect(url_for("cart"))
        gst = round(subtotal * .05, 2)
        total = round(subtotal + gst, 2)
        method = request.form.get("payment_method", "Pay at Cafe")
        con.execute("""INSERT INTO orders(user_id,items,subtotal,gst,total,payment_method,created_at)
                       VALUES(?,?,?,?,?,?,?)""",
                    (session["user_id"], ", ".join(labels), subtotal, gst, total, method, datetime.now().isoformat(timespec="minutes")))
    session["cart"] = {}
    flash("Order placed successfully!", "success")
    return redirect(url_for("my_orders"))

@app.route("/register", methods=["GET","POST"])
def register():
    if request.method == "POST":
        name, email = request.form.get("name","").strip(), request.form.get("email","").strip().lower()
        phone, password = request.form.get("phone","").strip(), request.form.get("password","")
        if not name or not email or len(password) < 6:
            flash("Enter your name, valid email and password (at least 6 characters).", "danger")
        else:
            try:
                with db() as con:
                    con.execute("INSERT INTO users(name,email,phone,password) VALUES(?,?,?,?)",
                                (name,email,phone,generate_password_hash(password)))
                flash("Account created. Please login.", "success")
                return redirect(url_for("login"))
            except sqlite3.IntegrityError:
                flash("That email is already registered.", "danger")
    return render_template("auth.html", mode="register")

@app.route("/login", methods=["GET","POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email","").strip().lower()
        password = request.form.get("password","")
        with db() as con:
            user = con.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        if user and check_password_hash(user["password"], password):
            session.update(user_id=user["id"], name=user["name"], role=user["role"])
            flash("Welcome back!", "success")
            return redirect(url_for("admin") if user["role"] == "admin" else url_for("home"))
        flash("Incorrect email or password.", "danger")
    return render_template("auth.html", mode="login")

@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for("home"))

@app.route("/book", methods=["GET","POST"])
@login_required
def book():
    if request.method == "POST":
        date, time = request.form.get("booking_date",""), request.form.get("booking_time","")
        guests = request.form.get("guests","")
        table = request.form.get("table_no","")
        try:
            guests, table = int(guests), int(table)
            chosen = datetime.strptime(date + " " + time, "%Y-%m-%d %H:%M")
            if chosen <= datetime.now() or guests < 1 or guests > 12 or table < 1 or table > 20:
                raise ValueError()
            with db() as con:
                clash = con.execute("""SELECT id FROM bookings WHERE table_no=? AND booking_date=?
                    AND booking_time=? AND status!='Cancelled'""", (table,date,time)).fetchone()
                if clash:
                    flash("That table is already booked for this time. Please select another.", "danger")
                else:
                    con.execute("""INSERT INTO bookings(user_id,booking_date,booking_time,guests,table_no,status,created_at)
                        VALUES(?,?,?,?,?,'Pending',?)""",
                        (session["user_id"],date,time,guests,table,datetime.now().isoformat(timespec="minutes")))
                    flash("Table booking request submitted!", "success")
                    return redirect(url_for("my_bookings"))
        except (ValueError, TypeError):
            flash("Please enter a future date/time and valid booking details.", "danger")
    return render_template("booking.html")

@app.route("/my-bookings")
@login_required
def my_bookings():
    with db() as con:
        rows = con.execute("SELECT * FROM bookings WHERE user_id=? ORDER BY booking_date DESC,booking_time DESC",
                           (session["user_id"],)).fetchall()
    return render_template("my_bookings.html", rows=rows)

@app.post("/booking/cancel/<int:booking_id>")
@login_required
def cancel_booking(booking_id):
    with db() as con:
        con.execute("UPDATE bookings SET status='Cancelled' WHERE id=? AND user_id=? AND status='Pending'",
                    (booking_id,session["user_id"]))
    flash("If the booking was pending, it has been cancelled.", "success")
    return redirect(url_for("my_bookings"))

@app.route("/my-orders")
@login_required
def my_orders():
    with db() as con:
        rows = con.execute("SELECT * FROM orders WHERE user_id=? ORDER BY id DESC",(session["user_id"],)).fetchall()
    return render_template("my_orders.html", rows=rows)

@app.route("/contact", methods=["GET","POST"])
def contact():
    if request.method == "POST":
        flash("Thanks for contacting us! We will get back to you.", "success")
    return render_template("contact.html")

@app.route("/admin")
@admin_required
def admin():
    with db() as con:
        stats = {
            "customers": con.execute("SELECT COUNT(*) FROM users WHERE role='customer'").fetchone()[0],
            "orders": con.execute("SELECT COUNT(*) FROM orders").fetchone()[0],
            "revenue": con.execute("SELECT COALESCE(SUM(total),0) FROM orders").fetchone()[0],
            "bookings": con.execute("SELECT COUNT(*) FROM bookings").fetchone()[0]
        }
        bookings = con.execute("""SELECT b.*,u.name,u.phone FROM bookings b JOIN users u ON u.id=b.user_id
                                  ORDER BY b.id DESC LIMIT 12""").fetchall()
        orders = con.execute("""SELECT o.*,u.name FROM orders o JOIN users u ON u.id=o.user_id
                                ORDER BY o.id DESC LIMIT 12""").fetchall()
        items = con.execute("SELECT * FROM menu ORDER BY id DESC").fetchall()
    return render_template("admin.html", stats=stats, bookings=bookings, orders=orders, items=items)

@app.post("/admin/menu/add")
@admin_required
def add_menu():
    try:
        with db() as con:
            con.execute("INSERT INTO menu(name,category,description,price,image) VALUES(?,?,?,?,?)",
                        (request.form["name"],request.form["category"],request.form.get("description",""),
                         float(request.form["price"]),request.form.get("image","")))
        flash("Menu item added.", "success")
    except (ValueError, KeyError):
        flash("Please enter valid menu details.", "danger")
    return redirect(url_for("admin"))

@app.post("/admin/menu/toggle/<int:item_id>")
@admin_required
def toggle_menu(item_id):
    with db() as con:
        con.execute("UPDATE menu SET available=CASE available WHEN 1 THEN 0 ELSE 1 END WHERE id=?",(item_id,))
    return redirect(url_for("admin"))

@app.post("/admin/booking/status/<int:booking_id>")
@admin_required
def booking_status(booking_id):
    status = request.form.get("status")
    if status in ("Confirmed","Cancelled"):
        with db() as con:
            con.execute("UPDATE bookings SET status=? WHERE id=?",(status,booking_id))
    return redirect(url_for("admin"))

@app.post("/admin/order/status/<int:order_id>")
@admin_required
def order_status(order_id):
    status = request.form.get("status")
    if status in ("Preparing","Ready","Completed","Cancelled"):
        with db() as con:
            con.execute("UPDATE orders SET status=? WHERE id=?",(status,order_id))
    return redirect(url_for("admin"))

@app.route("/admin/reports")
@admin_required
def reports():
    with db() as con:
        daily = con.execute("""SELECT substr(created_at,1,10) day,COUNT(*) orders,SUM(total) revenue
                               FROM orders GROUP BY day ORDER BY day DESC LIMIT 14""").fetchall()
    return render_template("reports.html", daily=daily)

init_db()
if __name__ == "__main__":
    app.run(debug=True)
