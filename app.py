import os
import json
import smtplib
import stripe
from datetime import datetime
from email.mime.text import MIMEText
from flask import Flask, request, jsonify
from flask import send_from_directory
from flask_cors import CORS
from werkzeug.utils import secure_filename
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)
CORS(app)

# =========================
# CONFIG (SECURE)
# =========================
STRIPE_SECRET_KEY = os.getenv("STRIPE_SECRET_KEY")
STRIPE_WEBHOOK_SECRET = os.getenv("STRIPE_WEBHOOK_SECRET")

GMAIL_USER = os.getenv("EMAIL_USER")
GMAIL_APP_PASSWORD = os.getenv("EMAIL_PASS")

OWNER_EMAIL = os.getenv("OWNER_EMAIL", GMAIL_USER)

FRONTEND_BASE_URL = os.getenv("FRONTEND_BASE_URL", "http://127.0.0.1:5500")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PRODUCTS_FILE = os.path.join(BASE_DIR, "json", "JS", "products.json")
ORDERS_FILE = os.path.join(BASE_DIR, "json", "JS", "orders.json")

# Stripe setup
stripe.api_key = STRIPE_SECRET_KEY

# =========================
# WARNINGS
# =========================
if not STRIPE_SECRET_KEY:
    print("WARNING: STRIPE_SECRET_KEY is missing")

if not STRIPE_WEBHOOK_SECRET:
    print("WARNING: STRIPE_WEBHOOK_SECRET is missing")

if not GMAIL_USER or not GMAIL_APP_PASSWORD:
    print("WARNING: Gmail settings are missing")


# =========================
# HELPERS
# =========================
def generate_order_number():
    now = datetime.now()
    return "ORD-" + now.strftime("%Y%m%d-%H%M%S")


def read_orders():
    if not os.path.exists(ORDERS_FILE):
        return []

    try:
        with open(ORDERS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, list) else []
    except Exception as e:
        print("Could not read orders.json:", e)
        return []


def save_order(order_data):
    orders = read_orders()
    orders.append(order_data)

    with open(ORDERS_FILE, "w", encoding="utf-8") as f:
        json.dump(orders, f, ensure_ascii=False, indent=2)


def load_products():
    if not os.path.exists(PRODUCTS_FILE):
        return []

    try:
        with open(PRODUCTS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, list) else []
    except Exception as e:
        print("Could not read products.json:", e)
        return []


def save_products(products):
    with open(PRODUCTS_FILE, "w", encoding="utf-8") as f:
        json.dump(products, f, ensure_ascii=False, indent=2)


def get_product_by_id(product_id):
    products = load_products()
    for product in products:
        if int(product.get("id", 0)) == int(product_id):
            return product
    return None


def get_item_quantity(item):
    return int(
        item.get("qty")
        or item.get("quantity")
        or item.get("amount")
        or 1
    )


def reduce_stock(cart_items):
    if not cart_items:
        print("No cart items found for stock reduction.")
        return

    products = load_products()

    for item in cart_items:
        item_id = int(item.get("id", 0))
        qty = get_item_quantity(item)

        for product in products:
            if int(product.get("id", 0)) == item_id:
                current_stock = int(product.get("stock", 0))
                product["stock"] = max(0, current_stock - qty)
                print(
                    f"Reduced stock for product ID {item_id}: "
                    f"{current_stock} -> {product['stock']}"
                )
                break

    save_products(products)


def send_email(to_email, subject, body):
    if not GMAIL_USER or not GMAIL_APP_PASSWORD:
        print("Email not sent: Gmail settings missing")
        return False

    if not to_email:
        print("Email not sent: missing recipient")
        return False

    try:
        msg = MIMEText(body, "plain", "utf-8")
        msg["Subject"] = subject
        msg["From"] = GMAIL_USER
        msg["To"] = to_email

        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
            server.login(GMAIL_USER, GMAIL_APP_PASSWORD)
            server.sendmail(GMAIL_USER, to_email, msg.as_string())

        print(f"Email sent to {to_email}")
        return True

    except Exception as e:
        print(f"Email sending failed to {to_email}: {e}")
        return False
    

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PRODUCTS_FILE = os.path.join(BASE_DIR, "json", "JS", "products.json")
ORDERS_FILE = os.path.join(BASE_DIR, "json", "JS", "orders.json")


def build_shipping_address(session, customer_name):
    shipping_details = session.get("shipping_details") or {}
    customer_details = session.get("customer_details") or {}

    shipping_address = shipping_details.get("address") or {}
    customer_address = customer_details.get("address") or {}

    address = shipping_address if shipping_address else customer_address

    shipping_name = (
        shipping_details.get("name")
        or customer_details.get("name")
        or customer_name
        or ""
    )

    shipping_address_data = {
        "name": shipping_name,
        "line1": address.get("line1", ""),
        "line2": address.get("line2", ""),
        "postal_code": address.get("postal_code", ""),
        "city": address.get("city", ""),
        "state": address.get("state", ""),
        "country": address.get("country", "")
    }

    formatted_shipping_address = ", ".join(
        part for part in [
            shipping_address_data["name"],
            shipping_address_data["line1"],
            shipping_address_data["line2"],
            shipping_address_data["postal_code"],
            shipping_address_data["city"],
            shipping_address_data["state"],
            shipping_address_data["country"],
        ] if part
    )

    return shipping_address_data, formatted_shipping_address


# =========================
# ROUTES
# =========================
@app.route("/health", methods=["GET"])
def health():
    return jsonify({"ok": True})


@app.route("/products", methods=["GET"])
def get_products():
    try:
        return jsonify(load_products())
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/orders", methods=["GET"])
def get_orders():
    orders = read_orders()
    return jsonify(orders)


@app.route("/order/<session_id>", methods=["GET"])
def get_order_by_session(session_id):
    orders = read_orders()

    for order in reversed(orders):
        if order.get("session_id") == session_id:
            return jsonify(order)

    return jsonify({"error": "Order not found"}), 404

@app.route("/create-checkout", methods=["POST"])
def create_checkout():
    try:
        data = request.get_json()

        if not data or not isinstance(data, dict):
            return jsonify({"error": "Invalid request body."}), 400

        cart = data.get("cart", [])

        if not cart or not isinstance(cart, list):
            return jsonify({"error": "Cart is empty or invalid."}), 400

        # Läs produkter från products.json
        with open(PRODUCTS_FILE, "r", encoding="utf-8") as f:
            products = json.load(f)

        # Gör en lookup-tabell: product_id -> product
        products_map = {str(product["id"]): product for product in products}

        # Kort ordernummer för Stripe metadata
        order_number = f"ORD-{datetime.now().strftime('%Y%m%d-%H%M%S')}"

        line_items = []

        for item in cart:
            product_id = str(item.get("id"))
            qty = int(item.get("quantity", 0))

            if not product_id or product_id not in products_map:
                return jsonify({"error": f"Product not found: {product_id}"}), 400

            if qty <= 0:
                return jsonify({"error": f"Invalid quantity for product ID: {product_id}"}), 400

            product = products_map[product_id]

            real_name = product.get("name", "Product")
            real_price = float(product.get("price", 0))
            real_stock = int(product.get("stock", 0))

            # Stock-skydd i backend
            if qty > real_stock:
                return jsonify({
                    "error": f"You cannot order more than available stock for {real_name}."
                }), 400

            line_items.append({
                "price_data": {
                    "currency": "eur",
                    "product_data": {
                        "name": real_name
                    },
                    "unit_amount": int(round(real_price * 100)),
                },
                "quantity": qty,
            })

        session = stripe.checkout.Session.create(
            payment_method_types=["card"],
            mode="payment",
            line_items=line_items,
            success_url="http://127.0.0.1:5500/HTML/success.html?session_id={CHECKOUT_SESSION_ID}",
            cancel_url="http://127.0.0.1:5500/HTML/cart.html",
            billing_address_collection="required",
            shipping_address_collection={
                "allowed_countries": [
                    "SE", "NO", "DK", "FI", "IS",
                    "DE", "FR", "NL", "BE", "LU", "AT", "CH", "LI",
                    "ES", "IT", "PT", "IE", "GB",
                    "PL", "CZ", "SK", "SI", "HR", "HU",
                    "EE", "LV", "LT",
                    "RO", "BG", "GR", "CY", "MT",
                    "AL", "BA", "ME", "MK", "RS", "XK",
                    "MD", "UA"
                ]
            },
            metadata={
                "order_number": order_number,
                "source": "webshop"
            },
            client_reference_id=order_number
        )

        print("CHECKOUT SESSION CREATED:", session.id, flush=True)
        return jsonify({"url": session.url})

    except stripe.error.AuthenticationError as e:
        print("Stripe authentication error:", str(e))
        return jsonify({
            "error": "Stripe authentication failed. Check your STRIPE_SECRET_KEY."
        }), 500

    except Exception as e:
        print("Create checkout error:", str(e))
        return jsonify({"error": "Could not create checkout session."}), 500


@app.route("/products", methods=["POST"])
def create_product():
    try:
        data = request.get_json()

        if not data:
            return jsonify({"error": "Missing product data"}), 400

        name = (data.get("name") or "").strip()
        price = data.get("price")
        stock = data.get("stock", 0)
        description = (data.get("description") or "").strip()
        images = data.get("images", [])

        if not name:
            return jsonify({"error": "Product name is required"}), 400

        if price is None:
            return jsonify({"error": "Product price is required"}), 400

        if not isinstance(images, list):
            return jsonify({"error": "Images must be a list"}), 400

        products = load_products()

        new_id = 1
        if products:
            new_id = max(int(p.get("id", 0)) for p in products) + 1

        new_product = {
            "id": new_id,
            "name": name,
            "price": float(price),
            "stock": int(stock),
            "description": description,
            "images": images
        }

        products.append(new_product)
        save_products(products)

        return jsonify({
            "message": "Product created successfully",
            "product": new_product
        }), 201

    except Exception as e:
        print("Create product error:", e)
        return jsonify({"error": "Could not create product"}), 500


@app.route("/products/<int:product_id>", methods=["PUT"])
def update_product(product_id):
    try:
        data = request.get_json()

        if not data:
            return jsonify({"error": "Missing product data"}), 400

        products = load_products()
        product_found = None

        for product in products:
            if int(product.get("id", 0)) == product_id:
                product_found = product
                break

        if not product_found:
            return jsonify({"error": "Product not found"}), 404

        if "name" in data:
            product_found["name"] = (data.get("name") or "").strip()

        if "price" in data:
            product_found["price"] = float(data.get("price") or 0)

        if "stock" in data:
            product_found["stock"] = int(data.get("stock") or 0)

        if "description" in data:
            product_found["description"] = (data.get("description") or "").strip()

        if "images" in data:
            images = data.get("images", [])
            if not isinstance(images, list):
                return jsonify({"error": "Images must be a list"}), 400
            product_found["images"] = images

        save_products(products)

        return jsonify({
            "message": "Product updated successfully",
            "product": product_found
        }), 200

    except Exception as e:
        print("Update product error:", e)
        return jsonify({"error": "Could not update product"}), 500


@app.route("/products/<int:product_id>", methods=["DELETE"])
def delete_product(product_id):
    try:
        products = load_products()
        original_count = len(products)

        products = [p for p in products if int(p.get("id", 0)) != product_id]

        if len(products) == original_count:
            return jsonify({"error": "Product not found"}), 404

        save_products(products)

        return jsonify({"message": "Product deleted successfully"}), 200

    except Exception as e:
        print("Delete product error:", e)
        return jsonify({"error": "Could not delete product"}), 500


@app.route("/webhook", methods=["POST"])
def webhook():
    payload = request.data
    sig_header = request.headers.get("Stripe-Signature", "")

    try:
        event = stripe.Webhook.construct_event(
            payload,
            sig_header,
            STRIPE_WEBHOOK_SECRET
        )
    except Exception as e:
        print("Webhook error:", e)
        return "error", 400

    if event["type"] == "checkout.session.completed":
        session = event["data"]["object"]
        now = datetime.now()
        order_number = generate_order_number()

        customer_name = (
            session.get("customer_details", {}).get("name")
            or session.get("shipping_details", {}).get("name")
            or "Unknown customer"
        )

        customer_email = (
            session.get("customer_details", {}).get("email")
            or session.get("customer_email")
            or ""
        )

        shipping_address_data, formatted_shipping_address = build_shipping_address(
            session, customer_name
        )

        cart_json = session.get("metadata", {}).get("cart", "[]")

        try:
            cart_items = json.loads(cart_json)
        except Exception as e:
            print("Could not parse cart metadata:", e)
            cart_items = []

        reduce_stock(cart_items)

        items = []
        total_amount = 0.0

        try:
            line_items = stripe.checkout.Session.list_line_items(session["id"], limit=100)

            for item in line_items.data:
                qty = item.get("quantity", 1) or 1
                amount_total = (item.get("amount_total") or 0) / 100
                product_name = item.get("description") or "Product"
                unit_price = amount_total / qty if qty > 0 else 0

                items.append({
                    "name": product_name,
                    "qty": qty,
                    "price": round(unit_price, 2)
                })

                total_amount += amount_total

        except Exception as e:
            print("Could not fetch line items:", e)

        total_amount = round(total_amount, 2)

        if total_amount == 0 and session.get("amount_total"):
            total_amount = round((session.get("amount_total") or 0) / 100, 2)

        order_data = {
            "order_number": order_number,
            "session_id": session.get("id"),
            "customer_name": customer_name,
            "customer_email": customer_email,
            "items": items,
            "total": total_amount,
            "status": "Paid",
            "date": now.isoformat(),
            "shipping_address": shipping_address_data,
            "shipping_address_text": formatted_shipping_address
        }

        print("\n========== NEW PAID ORDER ==========")
        print(f"Order: {order_number}")
        print(f"Customer: {customer_name}")
        print(f"Email: {customer_email or 'No email'}")
        print(f"Shipping address: {formatted_shipping_address or 'No address'}")
        print(f"Total: €{total_amount:.2f}")
        for item in items:
            print(f"- {item['name']} x{item['qty']}")
        print("====================================\n")

        save_order(order_data)

        try:
            products_text = "\n".join(
                [f"- {item['name']} x{item['qty']} (€{item['price']:.2f} each)" for item in items]
            ) if items else "No items found"

            admin_message = f"""New paid order received

Order number: {order_number}
Session ID: {session.get("id")}
Customer: {customer_name}
Customer email: {customer_email or 'No email'}

Shipping address:
{formatted_shipping_address or 'No address'}

Products:
{products_text}

Total: €{total_amount:.2f}
Status: Paid
Date: {now.isoformat()}
"""

            send_email(
                to_email=OWNER_EMAIL,
                subject=f"New Order {order_number}",
                body=admin_message
            )
        except Exception as e:
            print("Admin email error:", e)

        if customer_email:
            try:
                products_text = "\n".join(
                    [f"- {item['name']} x{item['qty']}" for item in items]
                ) if items else "Your order items will be confirmed shortly."

                customer_message = f"""Thank you for your order!

Order number: {order_number}

We have received your payment successfully.

Order summary:
{products_text}

Shipping address:
{formatted_shipping_address or 'No shipping address provided'}

Total: €{total_amount:.2f}

You will receive an email receipt with what you ordered and estimated delivery time.

Thank you for shopping with Jafari Handmade.
"""

                send_email(
                    to_email=customer_email,
                    subject=f"Your Order Confirmation - {order_number}",
                    body=customer_message
                )
            except Exception as e:
                print("Customer email error:", e)
        else:
            print("Customer email skipped: no customer email found.")

    return jsonify({"received": True}), 200
# =========================
# IMAGE UPLOAD (ADMIN)
# =========================

from werkzeug.utils import secure_filename
import uuid

IMAGES_FOLDER = os.path.join(os.path.dirname(__file__), "images")
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp"}

# skapa images-mappen automatiskt om den inte finns
os.makedirs(IMAGES_FOLDER, exist_ok=True)

def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


@app.route("/upload-image", methods=["POST"])
def upload_image():
    # 1. Kolla att fil skickats
    if "image" not in request.files:
        return jsonify({"error": "No file part named 'image'"}), 400

    file = request.files["image"]

    # 2. Kolla att fil valts
    if file.filename == "":
        return jsonify({"error": "No file selected"}), 400

    # 3. Kolla filtyp
    if not allowed_file(file.filename):
        return jsonify({"error": "Invalid file type"}), 400

    # 4. Gör säkert filnamn
    filename = secure_filename(file.filename)

    # 5. skapa unikt namn (så inget skrivs över)
    ext = filename.rsplit(".", 1)[1].lower()
    unique_name = f"{uuid.uuid4().hex}.{ext}"

    save_path = os.path.join(IMAGES_FOLDER, unique_name)

    # 6. Spara filen
    file.save(save_path)

    # 7. returnera sökväg till frontend
    return jsonify({
        "image_path": f"images/{unique_name}"
    }), 200
from flask import send_from_directory

@app.route("/images/<path:filename>")
def serve_image(filename):
    return send_from_directory("images", filename)



if __name__ == "__main__":
    app.run(port=4242, debug=True)