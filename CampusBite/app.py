
from datetime import datetime, date, timedelta
import random

from flask import (Flask,
    render_template,
    request,
    redirect,
    url_for,
    flash,
    jsonify,
    session,
)
from flask_login import (
    LoginManager,
    UserMixin,
    login_user,
    login_required,
    logout_user,
    current_user,
)
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash


app = Flask(__name__)
app.config["SECRET_KEY"] = "change-this-secret-key-before-deployment"
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///campubite.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db = SQLAlchemy(app)

login_manager = LoginManager(app)
login_manager.login_view = "login"


# ---------------- MODELS ----------------

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)
    is_admin = db.Column(db.Boolean, default=False)

    orders = db.relationship("Order", backref="student", lazy=True)


class MenuItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    price = db.Column(db.Float, nullable=False)
    category = db.Column(db.String(50), default="Snacks")
    image = db.Column(db.String(200), default="🍽️")
    available = db.Column(db.Boolean, default=True)


class Order(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    token = db.Column(db.Integer, nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    status = db.Column(db.String(20), default="Preparing")
    total = db.Column(db.Float, nullable=False)
    eta_minutes = db.Column(db.Integer, default=10)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    items = db.relationship("OrderItem", backref="order", lazy=True)


class OrderItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey("order.id"), nullable=False)
    item_name = db.Column(db.String(100), nullable=False)
    price = db.Column(db.Float, nullable=False)
    qty = db.Column(db.Integer, nullable=False)


# ---------------- LOGIN ----------------

@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


# ---------------- SEED DATA ----------------

def seed_data():
    if User.query.first():
        return

    admin = User(
        name="Canteen Admin",
        email="admin@campusbite.com",
        password_hash=generate_password_hash("admin123"),
        is_admin=True,
    )

    student1 = User(
        name="Aarav Sharma",
        email="aarav@student.com",
        password_hash=generate_password_hash("student123"),
    )
    student2 = User(
        name="Priya Patel",
        email="priya@student.com",
        password_hash=generate_password_hash("student123"),
    )
    student3 = User(
        name="Rohan Kumar",
        email="rohan@student.com",
        password_hash=generate_password_hash("student123"),
    )

    db.session.add_all([admin, student1, student2, student3])

    menu_items = [
        MenuItem(name="Samosa", price=15, category="Snacks", image="🥟"),
        MenuItem(name="Masala Dosa", price=40, category="South Indian", image="🥞"),
        MenuItem(name="Veg Burger", price=50, category="Fast Food", image="🍔"),
        MenuItem(name="Paneer Wrap", price=60, category="Fast Food", image="🌯"),
        MenuItem(name="Cold Coffee", price=35, category="Beverages", image="🥤"),
        MenuItem(name="Masala Chai", price=10, category="Beverages", image="☕"),
        MenuItem(name="Veg Fried Rice", price=55, category="Main Course", image="🍚"),
        MenuItem(name="Chole Bhature", price=45, category="Main Course", image="🍛"),
        MenuItem(name="French Fries", price=30, category="Snacks", image="🍟"),
        MenuItem(name="Chocolate Brownie", price=40, category="Dessert", image="🍫"),
    ]

    db.session.add_all(menu_items)
    db.session.commit()

    students = [student1, student2, student3, student1, student2]

    for index, student in enumerate(students):
        order = Order(
            token=100 + index,
            user_id=student.id,
            status="Picked",
            total=0,
            eta_minutes=8,
            created_at=datetime.utcnow() - timedelta(hours=index),
        )
        db.session.add(order)
        db.session.commit()

        selected_items = random.sample(menu_items[:6], 2)
        total = 0

        for item in selected_items:
            quantity = random.randint(1, 2)
            order_item = OrderItem(
                order_id=order.id,
                item_name=item.name,
                price=item.price,
                qty=quantity,
            )
            db.session.add(order_item)
            total += item.price * quantity

        order.total = total
        db.session.commit()


with app.app_context():
    db.create_all()
    seed_data()


# ---------------- HELPERS ----------------

def next_token():
    last_order = Order.query.order_by(Order.token.desc()).first()
    return last_order.token + 1 if last_order else 1


def session_cart():
    return session.get("cart", {})


@app.context_processor
def inject_cart():
    cart = session_cart()
    return {"cart_count": sum(cart.values())}


# ---------------- STUDENT ROUTES ----------------

@app.route("/")
def index():
    return render_template("index.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form["name"].strip()
        email = request.form["email"].strip().lower()
        password = request.form["password"]

        if User.query.filter_by(email=email).first():
            flash("Email already registered!", "danger")
            return redirect(url_for("register"))

        user = User(
            name=name,
            email=email,
            password_hash=generate_password_hash(password),
        )
        db.session.add(user)
        db.session.commit()

        flash("Registration successful! Please log in.", "success")
        return redirect(url_for("login"))

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form["email"].strip().lower()
        password = request.form["password"]
        user = User.query.filter_by(email=email).first()

        if user and check_password_hash(user.password_hash, password):
            login_user(user)
            flash(f"Welcome back, {user.name}!", "success")

            if user.is_admin:
                return redirect(url_for("admin_dashboard"))
            return redirect(url_for("menu"))

        flash("Invalid email or password!", "danger")

    return render_template("login.html")


@app.route("/logout")
@login_required
def logout():
    logout_user()
    flash("Logged out.", "info")
    return redirect(url_for("index"))


@app.route("/menu")
@login_required
def menu():
    items = MenuItem.query.filter_by(available=True).all()
    return render_template("menu.html", items=items)


@app.route("/add_to_cart/<int:item_id>", methods=["POST"])
@login_required
def add_to_cart(item_id):
    item = db.get_or_404(MenuItem, item_id)

    if not item.available:
        flash("This item is currently unavailable.", "warning")
        return redirect(url_for("menu"))

    cart = session.get("cart", {})
    key = str(item_id)
    cart[key] = cart.get(key, 0) + 1
    session["cart"] = cart

    flash(f"{item.name} added to cart.", "success")
    return redirect(url_for("menu"))


@app.route("/cart")
@login_required
def cart():
    cart_data = session.get("cart", {})
    items = []
    total = 0

    for item_id, quantity in cart_data.items():
        menu_item = db.session.get(MenuItem, int(item_id))
        if menu_item:
            subtotal = menu_item.price * quantity
            items.append({
                "item": menu_item,
                "qty": quantity,
                "subtotal": subtotal,
            })
            total += subtotal

    return render_template("cart.html", items=items, total=total)


@app.route("/remove_from_cart/<int:item_id>", methods=["POST", "GET"])
@login_required
def remove_from_cart(item_id):
    cart_data = session.get("cart", {})
    cart_data.pop(str(item_id), None)
    session["cart"] = cart_data
    return redirect(url_for("cart"))


@app.route("/place_order", methods=["POST"])
@login_required
def place_order():
    cart_data = session.get("cart", {})

    if not cart_data:
        flash("Your cart is empty!", "warning")
        return redirect(url_for("menu"))

    total = 0
    order_items = []

    for item_id, quantity in cart_data.items():
        menu_item = db.session.get(MenuItem, int(item_id))
        if menu_item and menu_item.available:
            total += menu_item.price * quantity
            order_items.append((menu_item.name, menu_item.price, quantity))

    if not order_items:
        flash("No available items in your cart.", "warning")
        session["cart"] = {}
        return redirect(url_for("menu"))

    eta = 5 + len(order_items) * 2
    order = Order(
        token=next_token(),
        user_id=current_user.id,
        total=total,
        eta_minutes=eta,
        status="Preparing",
    )
    db.session.add(order)
    db.session.commit()

    for name, price, quantity in order_items:
        db.session.add(
            OrderItem(
                order_id=order.id,
                item_name=name,
                price=price,
                qty=quantity,
            )
        )

    db.session.commit()
    session["cart"] = {}

    flash(f"Order placed! Token #{order.token}", "success")
    return redirect(url_for("order_status", order_id=order.id))


@app.route("/order/<int:order_id>")
@login_required
def order_status(order_id):
    order = db.get_or_404(Order, order_id)

    if order.user_id != current_user.id and not current_user.is_admin:
        flash("Access denied.", "danger")
        return redirect(url_for("menu"))

    return render_template("order_status.html", order=order)


@app.route("/api/order_status/<int:order_id>")
@login_required
def api_order_status(order_id):
    order = db.get_or_404(Order, order_id)

    if order.user_id != current_user.id and not current_user.is_admin:
        return jsonify({"error": "Access denied"}), 403

    return jsonify({
        "status": order.status,
        "eta": order.eta_minutes,
        "token": order.token,
    })


@app.route("/history")
@login_required
def order_history():
    orders = (
        Order.query
        .filter_by(user_id=current_user.id)
        .order_by(Order.created_at.desc())
        .all()
    )
    return render_template("order_history.html", orders=orders)


# ---------------- ADMIN ROUTES ----------------

@app.route("/admin")
@login_required
def admin_dashboard():
    if not current_user.is_admin:
        flash("Admin access required.", "danger")
        return redirect(url_for("menu"))

    today = date.today()
    todays_orders = Order.query.filter(
        db.func.date(Order.created_at) == today.isoformat()
    ).all()

    total_orders = len(todays_orders)
    revenue = sum(order.total for order in todays_orders)
    pending = Order.query.filter_by(status="Preparing").count()
    ready = Order.query.filter_by(status="Ready").count()

    labels = [f"{hour}:00" for hour in range(8, 22)]
    counts = {hour: 0 for hour in range(8, 22)}

    for order in todays_orders:
        hour = order.created_at.hour
        if hour in counts:
            counts[hour] += 1

    chart_data = [counts[hour] for hour in range(8, 22)]
    recent_orders = (
        Order.query
        .order_by(Order.created_at.desc())
        .limit(5)
        .all()
    )

    return render_template(
        "admin/dashboard.html",
        total_orders=total_orders,
        revenue=revenue,
        pending=pending,
        ready=ready,
        labels=labels,
        chart_data=chart_data,
        recent_orders=recent_orders,
    )


@app.route("/admin/orders")
@login_required
def admin_orders():
    if not current_user.is_admin:
        flash("Admin access required.", "danger")
        return redirect(url_for("menu"))

    orders = Order.query.order_by(Order.created_at.desc()).all()
    return render_template("admin/orders.html", orders=orders)


@app.route("/admin/update_status/<int:order_id>/<status>", methods=["POST", "GET"])
@login_required
def update_status(order_id, status):
    if not current_user.is_admin:
        flash("Admin access required.", "danger")
        return redirect(url_for("menu"))

    order = db.get_or_404(Order, order_id)

    if status in ["Preparing", "Ready", "Picked"]:
        order.status = status
        db.session.commit()
        flash(f"Order #{order.token} updated to {status}.", "success")

    return redirect(request.referrer or url_for("admin_orders"))


@app.route("/admin/menu", methods=["GET", "POST"])
@login_required
def admin_menu():
    if not current_user.is_admin:
        flash("Admin access required.", "danger")
        return redirect(url_for("menu"))

    if request.method == "POST":
        name = request.form["name"].strip()
        price = float(request.form["price"])
        category = request.form["category"].strip()
        image = request.form.get("image", "🍽️").strip()

        if price < 0:
            flash("Price cannot be negative.", "danger")
            return redirect(url_for("admin_menu"))

        item = MenuItem(
            name=name,
            price=price,
            category=category,
            image=image or "🍽️",
        )
        db.session.add(item)
        db.session.commit()

        flash("Menu item added.", "success")
        return redirect(url_for("admin_menu"))

    items = MenuItem.query.order_by(MenuItem.name).all()
    return render_template("admin/menu_manage.html", items=items)


@app.route("/admin/menu/delete/<int:item_id>", methods=["POST", "GET"])
@login_required
def admin_delete_item(item_id):
    if not current_user.is_admin:
        flash("Admin access required.", "danger")
        return redirect(url_for("menu"))

    item = db.get_or_404(MenuItem, item_id)
    db.session.delete(item)
    db.session.commit()

    flash("Menu item deleted.", "info")
    return redirect(url_for("admin_menu"))


@app.route("/admin/menu/toggle/<int:item_id>", methods=["POST", "GET"])
@login_required
def admin_toggle_item(item_id):
    if not current_user.is_admin:
        flash("Admin access required.", "danger")
        return redirect(url_for("menu"))

    item = db.get_or_404(MenuItem, item_id)
    item.available = not item.available
    db.session.commit()

    message = "Item is now available." if item.available else "Item is now unavailable."
    flash(message, "success")
    return redirect(url_for("admin_menu"))


if __name__ == "__main__":
    app.run(debug=True)