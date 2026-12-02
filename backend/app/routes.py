import os
import uuid
from datetime import datetime
from decimal import Decimal
from flask import Blueprint, current_app, request, jsonify, send_from_directory
from flask_jwt_extended import (
    create_access_token,
    get_jwt_identity,
    jwt_required,
    verify_jwt_in_request,
)
from sqlalchemy import case, func, or_
from werkzeug.exceptions import RequestEntityTooLarge
from extensions import db
from app.models import (
    Branch, User, Category, Product, Inventory, Sale, SaleItem, Expense, Customer,
    Supplier, Purchase, PurchaseItem, Employee, UtilityBill, TaxRecord, OnlineOrder,
    OnlineOrderItem, OrderDelivery, StockMovement,
)


api = Blueprint("api", __name__, url_prefix="/api")
MAX_PROFILE_PHOTO_SIZE = 5 * 1024 * 1024
STAFF_ROLES = {"admin", "manager", "seller", "hr"}
EMPLOYEE_ENDPOINTS = {"employees", "create_employee", "update_employee", "archive_employee"}
ACCOUNT_ENDPOINTS = {"register", "staff_users", "update_staff_user"}
PUBLIC_ENDPOINTS = {
    "api.health", "api.login", "api.shop_products",
    "api.create_online_order", "api.track_online_order",
}


def normalized_role(role):
    return {
        "owner": "admin",
        "cashier": "seller",
        "inventory": "manager",
        "accountant": "manager",
    }.get(role, role)


@api.before_request
def enforce_role_access():
    if not request.endpoint or request.method == "OPTIONS" or request.endpoint in PUBLIC_ENDPOINTS:
        return None

    verify_jwt_in_request()
    try:
        user_id = int(get_jwt_identity())
    except (TypeError, ValueError):
        return jsonify({"message": "Invalid staff session"}), 401
    user = db.session.get(User, user_id)
    if not user or not user.is_active:
        return jsonify({"message": "Staff account is inactive"}), 401

    role = normalized_role(user.role)
    endpoint = request.endpoint.rsplit(".", 1)[-1]
    if role == "admin" or endpoint == "current_user":
        return None
    if role == "manager":
        if endpoint in EMPLOYEE_ENDPOINTS | ACCOUNT_ENDPOINTS or endpoint == "create_sale":
            return jsonify({"message": "Your role does not have permission to access this feature"}), 403
        return None
    if role == "seller":
        if (endpoint == "products" and request.method == "GET") or (
            endpoint == "create_sale" and request.method == "POST"
        ):
            return None
    if role == "hr" and (
        endpoint in EMPLOYEE_ENDPOINTS
        or endpoint in {"upload_profile_image", "get_profile_image"}
    ):
        return None
    return jsonify({"message": "Your role does not have permission to access this feature"}), 403


def image_extension(content):
    if content.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if content.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if content[:6] in (b"GIF87a", b"GIF89a"):
        return ".gif"
    if content.startswith(b"RIFF") and content[8:12] == b"WEBP":
        return ".webp"
    return None


def valid_photo_filename(filename):
    if not filename:
        return True
    stem, extension = os.path.splitext(filename)
    return (
        len(stem) == 32
        and all(character in "0123456789abcdef" for character in stem.lower())
        and extension.lower() in (".png", ".jpg", ".gif", ".webp")
    )


@api.post("/uploads/images")
@jwt_required()
def upload_profile_image():
    image = request.files.get("image")
    if not image or not image.filename:
        return jsonify({"message": "Choose an image to upload"}), 400
    content = image.stream.read(MAX_PROFILE_PHOTO_SIZE + 1)
    if not content:
        return jsonify({"message": "The selected image is empty"}), 400
    if len(content) > MAX_PROFILE_PHOTO_SIZE:
        return jsonify({"message": "Profile photos must be 5 MB or smaller"}), 413
    extension = image_extension(content)
    if not extension:
        return jsonify({"message": "Use a PNG, JPG, GIF, or WEBP image"}), 400
    filename = f"{uuid.uuid4().hex}{extension}"
    upload_directory = os.path.join(current_app.instance_path, "uploads")
    os.makedirs(upload_directory, exist_ok=True)
    with open(os.path.join(upload_directory, filename), "wb") as saved_image:
        saved_image.write(content)
    return jsonify({"photoFilename": filename}), 201


@api.get("/uploads/images/<filename>")
@jwt_required()
def get_profile_image(filename):
    if not filename or os.path.basename(filename) != filename:
        return jsonify({"message": "Image not found"}), 404
    return send_from_directory(
        os.path.join(current_app.instance_path, "uploads"),
        filename,
        max_age=3600,
    )


def decimal(value):
    return float(value or 0)


def current_branch():
    return Branch.query.filter_by(is_active=True).first()


@api.get("/health")
def health():
    return jsonify({"status": "ok", "service": "Mini Mart API"})


@api.app_errorhandler(RequestEntityTooLarge)
def request_too_large(_error):
    return jsonify({"message": "Upload is too large. Profile photos must be 5 MB or smaller"}), 413


@api.post("/auth/login")
def login():
    data = request.get_json() or {}
    user = User.query.filter_by(username=data.get("username", "")).first()
    if not user or not user.is_active or not user.check_password(data.get("password", "")):
        return jsonify({"message": "Invalid username or password"}), 401
    role = normalized_role(user.role)
    token = create_access_token(identity=str(user.id), additional_claims={"role": role})
    return jsonify({"access_token": token, "role": role, "username": user.username})


@api.get("/auth/me")
@jwt_required()
def current_user():
    user = db.session.get(User, int(get_jwt_identity()))
    if not user or not user.is_active:
        return jsonify({"message": "Staff account is inactive"}), 401
    return jsonify({
        "id": user.id,
        "username": user.username,
        "role": normalized_role(user.role),
    })


@api.post("/auth/register")
@jwt_required()
def register():
    data = request.get_json() or {}
    actor = db.session.get(User, int(get_jwt_identity()))
    if not actor or actor.role not in ("owner", "admin"):
        return jsonify({"message": "Only an owner or admin can create staff accounts"}), 403
    if not isinstance(data, dict):
        return jsonify({"message": "A username, password, and role are required"}), 400
    username = data.get("username")
    password = data.get("password")
    if (
        not isinstance(username, str) or not username.strip()
        or not isinstance(password, str) or len(password) < 8
    ):
        return jsonify({"message": "Username and a password of at least 8 characters are required"}), 400
    username = username.strip()
    if User.query.filter_by(username=username).first():
        return jsonify({"message": "Username already exists"}), 409
    role = data.get("role", "seller")
    if role not in STAFF_ROLES:
        return jsonify({"message": "Invalid staff role"}), 400
    user = User(username=username, role=role, branch_id=actor.branch_id)
    user.set_password(password)
    db.session.add(user)
    db.session.commit()
    return jsonify({"id": user.id, "role": role, "message": "User created"}), 201


@api.get("/auth/users")
@jwt_required()
def staff_users():
    return jsonify([{
        "id": user.id,
        "username": user.username,
        "role": normalized_role(user.role),
        "isActive": user.is_active,
    } for user in User.query.order_by(User.username).all()])


@api.patch("/auth/users/<int:user_id>")
@jwt_required()
def update_staff_user(user_id):
    actor = db.session.get(User, int(get_jwt_identity()))
    user = db.session.get(User, user_id)
    if not user:
        return jsonify({"message": "Staff account not found"}), 404
    data = request.get_json() or {}
    if not isinstance(data, dict) or not data or not set(data).issubset({"role", "isActive"}):
        return jsonify({"message": "Choose a role or active status to update"}), 400

    next_role_value = data.get("role", user.role)
    if not isinstance(next_role_value, str):
        return jsonify({"message": "Invalid staff role"}), 400
    next_role = normalized_role(next_role_value)
    if next_role not in STAFF_ROLES:
        return jsonify({"message": "Invalid staff role"}), 400
    if "isActive" in data and not isinstance(data["isActive"], bool):
        return jsonify({"message": "Active status must be true or false"}), 400
    if actor and actor.id == user.id and next_role != "admin":
        return jsonify({"message": "You cannot change your own role"}), 400
    if actor and actor.id == user.id and data.get("isActive") is False:
        return jsonify({"message": "You cannot deactivate your own account"}), 400

    is_admin = normalized_role(user.role) == "admin"
    loses_admin_access = next_role != "admin" or data.get("isActive") is False
    if is_admin and loses_admin_access:
        active_admins = User.query.filter(
            User.is_active.is_(True),
            User.role.in_(("owner", "admin")),
        ).count()
        if active_admins <= 1:
            return jsonify({"message": "Keep at least one active admin account"}), 409

    user.role = next_role
    if "isActive" in data:
        user.is_active = data["isActive"]
    db.session.commit()
    return jsonify({
        "id": user.id,
        "role": normalized_role(user.role),
        "isActive": user.is_active,
    })


@api.get("/dashboard")
@jwt_required()
def dashboard():
    branch = current_branch()
    if not branch:
        return jsonify({"message": "No active branch configured"}), 400
    today = datetime.utcnow().date()
    sales_today_usd = func.sum(case(
        (Sale.currency_code == "KHR", Sale.total_amount / Sale.exchange_rate),
        else_=Sale.total_amount,
    ))
    sales_today = db.session.query(func.coalesce(sales_today_usd, 0)).filter(
        Sale.branch_id == branch.id, func.date(Sale.created_at) == today
    ).scalar()
    demo_sales_today = db.session.query(func.coalesce(func.sum(OnlineOrder.paid_amount), 0)).filter(
        OnlineOrder.branch_id == branch.id,
        OnlineOrder.payment_status == "demo_paid",
        OnlineOrder.status == "delivered",
        func.date(OnlineOrder.delivered_at) == today,
    ).scalar()
    month_start = today.replace(day=1)
    sales_month = db.session.query(func.coalesce(sales_today_usd, 0)).filter(
        Sale.branch_id == branch.id, func.date(Sale.created_at) >= month_start
    ).scalar()
    expenses = db.session.query(func.coalesce(func.sum(Expense.amount), 0)).filter(
        Expense.branch_id == branch.id, Expense.expense_date >= month_start
    ).scalar()
    revenue_usd = func.sum(case(
        (Sale.currency_code == "KHR", Sale.total_amount / Sale.exchange_rate),
        else_=Sale.total_amount,
    ))
    revenue = db.session.query(func.coalesce(revenue_usd, 0)).filter(
        Sale.branch_id == branch.id
    ).scalar()
    low_stock = Inventory.query.join(Product).filter(
        Inventory.branch_id == branch.id, Inventory.quantity <= Product.min_stock
    ).count()
    pending_orders = OnlineOrder.query.filter(
        OnlineOrder.branch_id == branch.id,
        OnlineOrder.status.in_(("pending", "confirmed", "preparing", "ready", "out_for_delivery")),
    ).count()
    demo_payments = db.session.query(func.coalesce(func.sum(OnlineOrder.paid_amount), 0)).filter(
        OnlineOrder.branch_id == branch.id,
        OnlineOrder.payment_status == "demo_paid",
        OnlineOrder.status == "delivered",
    ).scalar()
    return jsonify({
        "todaySales": decimal(sales_today) + (decimal(demo_sales_today) if current_app.debug else 0),
        "totalRevenue": decimal(revenue),
        "demoPayments": decimal(demo_payments),
        "totalExpenses": decimal(expenses),
        "netIncome": decimal(sales_month) - decimal(expenses),
        "totalProducts": Product.query.filter_by(is_active=True).count(),
        "lowStock": low_stock,
        "totalCustomers": Customer.query.count(),
        "pendingOrders": pending_orders,
    })


@api.get("/products")
@jwt_required()
def products():
    rows = product_list(public=False).get_json()
    user = db.session.get(User, int(get_jwt_identity()))
    if user and normalized_role(user.role) == "seller":
        for row in rows:
            row.pop("costPrice", None)
            row.pop("minStock", None)
    return jsonify(rows)


@api.get("/shop/products")
def shop_products():
    return product_list(public=True)


def product_list(public):
    search = request.args.get("search", "").lower()
    query = Product.query.filter_by(is_active=True)
    if search:
        query = query.filter(or_(Product.name.ilike(f"%{search}%"), Product.sku.ilike(f"%{search}%")))
    branch = current_branch()
    result = []
    for product in query.order_by(Product.name).all():
        stock = Inventory.query.filter_by(
            branch_id=branch.id, product_id=product.id
        ).first() if branch else None
        quantity = decimal(stock.quantity) if stock else 0
        if public and quantity <= 0:
            continue
        item = {
            "id": product.id,
            "name": product.name,
            "sku": product.sku,
            "category": product.category.name if product.category else "",
            "sellingPrice": decimal(product.selling_price),
            "imageUrl": product.image_url,
            "stock": quantity,
        }
        if not public:
            item.update({
                "barcode": product.barcode,
                "costPrice": decimal(product.cost_price),
                "minStock": decimal(product.min_stock),
            })
        result.append(item)
    return jsonify(result)


@api.post("/products")
@jwt_required()
def create_product():
    data = request.get_json() or {}
    if not data.get("name") or not data.get("sku") or data.get("sellingPrice") is None:
        return jsonify({"message": "Name, SKU, and selling price are required"}), 400
    if Product.query.filter_by(sku=data["sku"]).first():
        return jsonify({"message": "SKU already exists"}), 409
    category = Category.query.filter_by(name=data.get("category", "General")).first()
    if not category:
        category = Category(name=data.get("category", "General"))
        db.session.add(category)
        db.session.flush()
    product = Product(
        category_id=category.id,
        name=data["name"],
        sku=data["sku"],
        barcode=data.get("barcode"),
        cost_price=Decimal(str(data.get("costPrice", 0))),
        selling_price=Decimal(str(data["sellingPrice"])),
        min_stock=Decimal(str(data.get("minStock", 0))),
        image_url=(str(data.get("imageUrl", "")).strip() or None),
    )
    db.session.add(product)
    db.session.flush()
    branch = current_branch()
    if branch:
        initial_stock = Decimal(str(data.get("stock", 0)))
        if initial_stock < 0:
            return jsonify({"message": "Initial stock cannot be negative"}), 400
        db.session.add(Inventory(branch_id=branch.id, product_id=product.id, quantity=initial_stock))
        if initial_stock:
            db.session.add(StockMovement(
                branch_id=branch.id, product_id=product.id,
                movement_type="initial_stock", quantity_change=initial_stock,
                reason="Product setup",
            ))
    db.session.commit()
    return jsonify({"id": product.id}), 201


@api.post("/sales")
@jwt_required()
def create_sale():
    data = request.get_json() or {}
    items = data.get("items", [])
    if not isinstance(items, list) or not items:
        return jsonify({"message": "At least one product is required"}), 400
    branch = current_branch()
    if not branch:
        return jsonify({"message": "No branch configured"}), 400

    subtotal = Decimal("0")
    sale_items = []
    for item in items:
        try:
            if not isinstance(item, dict):
                raise ValueError
            product_id = int(item["productId"])
            quantity = Decimal(str(item["quantity"]))
        except (KeyError, TypeError, ValueError, ArithmeticError):
            return jsonify({"message": "Each sale item needs a valid product and quantity"}), 400
        product = db.session.get(Product, product_id)
        if not product or not product.is_active or quantity <= 0:
            return jsonify({"message": "A sale item has an invalid product or quantity"}), 400
        inventory = Inventory.query.filter_by(branch_id=branch.id, product_id=product.id).first()
        if not inventory or inventory.quantity < quantity:
            return jsonify({"message": f"Insufficient stock for {product.name}"}), 400
        inventory.quantity -= quantity
        db.session.add(StockMovement(
            branch_id=branch.id, product_id=product.id, movement_type="sale",
            quantity_change=-quantity, reason="Point of sale",
        ))
        line_total = product.selling_price * quantity
        subtotal += line_total
        sale_items.append((product, quantity, line_total))

    invoice = f"INV-{datetime.utcnow().strftime('%Y%m%d%H%M%S%f')}"
    currency = data.get("currencyCode", "USD")
    try:
        exchange_rate = Decimal(str(data.get("exchangeRate", 1)))
        discount_percent = Decimal(str(data.get("discountPercent", 0)))
    except (TypeError, ValueError):
        return jsonify({"message": "Exchange rate and discount must be valid numbers"}), 400
    if currency not in ("USD", "KHR") or exchange_rate <= 0 or not 0 <= discount_percent <= 100:
        return jsonify({"message": "Invalid currency, exchange rate, or discount"}), 400
    conversion_factor = exchange_rate if currency == "KHR" else Decimal("1")
    transaction_subtotal = subtotal * conversion_factor
    total = transaction_subtotal * (Decimal("1") - discount_percent / Decimal("100"))
    sale = Sale(
        invoice_number=invoice,
        branch_id=branch.id,
        subtotal=transaction_subtotal,
        discount_amount=transaction_subtotal - total,
        tax_amount=Decimal("0"),
        total_amount=total,
        currency_code=currency,
        exchange_rate=exchange_rate,
        payment_method=data.get("paymentMethod", "cash"),
    )
    db.session.add(sale)
    db.session.flush()
    for product, quantity, line_total in sale_items:
        db.session.add(SaleItem(
            sale_id=sale.id,
            product_id=product.id,
            quantity=quantity,
            unit_price=product.selling_price * conversion_factor,
            unit_cost=product.cost_price * conversion_factor,
            total_amount=line_total * conversion_factor,
        ))
    db.session.commit()
    return jsonify({"id": sale.id, "invoiceNumber": invoice, "total": decimal(total)}), 201


@api.get("/expenses")
@jwt_required()
def expenses():
    return jsonify([{
        "id": e.id,
        "category": e.category,
        "description": e.description,
        "amount": decimal(e.amount),
        "currencyCode": e.currency_code,
        "expenseDate": e.expense_date.isoformat() if e.expense_date else None,
        "paymentStatus": e.payment_status,
    } for e in Expense.query.order_by(Expense.id.desc()).all()])


@api.post("/expenses")
@jwt_required()
def create_expense():
    data = request.get_json() or {}
    branch = current_branch()
    if not branch:
        return jsonify({"message": "No branch configured"}), 400
    try:
        amount = Decimal(str(data["amount"]))
    except (KeyError, TypeError, ValueError):
        return jsonify({"message": "A valid expense amount is required"}), 400
    if amount <= 0 or data.get("currencyCode", "USD") != "USD":
        return jsonify({"message": "Enter a positive expense amount in USD"}), 400
    expense = Expense(
        branch_id=branch.id,
        category=data["category"],
        description=data.get("description", ""),
        amount=amount,
        currency_code=data.get("currencyCode", "USD"),
        payment_status=data.get("paymentStatus", "paid"),
    )
    db.session.add(expense)
    db.session.commit()
    return jsonify({"id": expense.id}), 201


@api.get("/customers")
@jwt_required()
def customers():
    query = Customer.query
    if request.args.get("includeArchived") != "true":
        query = query.filter_by(is_active=True)
    rows = query.order_by(Customer.created_at.desc(), Customer.id.desc()).all()
    return jsonify([{
        "id": customer.id,
        "name": customer.name,
        "phone": customer.phone,
        "address": customer.address,
        "photoFilename": customer.photo_filename,
        "createdAt": customer.created_at.isoformat() if customer.created_at else None,
        "isActive": customer.is_active,
    } for customer in rows])


@api.post("/customers")
@jwt_required()
def create_customer():
    data = request.get_json() or {}
    name = str(data.get("name", "")).strip()
    phone = str(data.get("phone", "")).strip()
    photo_filename = data.get("photoFilename") or None
    if not name or not phone:
        return jsonify({"message": "Customer name and phone are required"}), 400
    if not valid_photo_filename(photo_filename):
        return jsonify({"message": "Upload a valid profile photo"}), 400
    if Customer.query.filter_by(phone=phone).first():
        return jsonify({"message": "A customer with this phone number already exists"}), 409
    customer = Customer(
        name=name,
        phone=phone,
        address=str(data.get("address", "")).strip(),
        photo_filename=photo_filename,
    )
    db.session.add(customer)
    db.session.commit()
    return jsonify({"id": customer.id}), 201


@api.patch("/customers/<int:customer_id>")
@jwt_required()
def update_customer(customer_id):
    customer = db.session.get(Customer, customer_id)
    if not customer:
        return jsonify({"message": "Customer not found"}), 404
    data = request.get_json() or {}
    if "photoFilename" in data:
        photo_filename = data.get("photoFilename") or None
        if not valid_photo_filename(photo_filename):
            return jsonify({"message": "Upload a valid profile photo"}), 400
        customer.photo_filename = photo_filename
    if "isActive" in data:
        if not isinstance(data["isActive"], bool):
            return jsonify({"message": "Customer active status must be true or false"}), 400
        customer.is_active = data["isActive"]
    db.session.commit()
    return jsonify({"id": customer.id, "photoFilename": customer.photo_filename})


@api.delete("/customers/<int:customer_id>")
@jwt_required()
def archive_customer(customer_id):
    customer = db.session.get(Customer, customer_id)
    if not customer:
        return jsonify({"message": "Customer not found"}), 404
    customer.is_active = False
    db.session.commit()
    return jsonify({"id": customer.id, "status": "archived"})


@api.get("/suppliers")
@jwt_required()
def suppliers():
    query = Supplier.query
    if request.args.get("includeArchived") != "true":
        query = query.filter_by(is_active=True)
    rows = query.order_by(Supplier.created_at.desc(), Supplier.id.desc()).all()
    return jsonify([{
        "id": supplier.id,
        "name": supplier.name,
        "phone": supplier.phone,
        "email": supplier.email,
        "address": supplier.address,
        "photoFilename": supplier.photo_filename,
        "createdAt": supplier.created_at.isoformat() if supplier.created_at else None,
        "isActive": supplier.is_active,
    } for supplier in rows])


@api.post("/suppliers")
@jwt_required()
def create_supplier():
    data = request.get_json() or {}
    name = str(data.get("name", "")).strip()
    photo_filename = data.get("photoFilename") or None
    if not name:
        return jsonify({"message": "Supplier name is required"}), 400
    if not valid_photo_filename(photo_filename):
        return jsonify({"message": "Upload a valid profile photo"}), 400
    supplier = Supplier(
        name=name,
        phone=str(data.get("phone", "")).strip(),
        email=str(data.get("email", "")).strip(),
        address=str(data.get("address", "")).strip(),
        photo_filename=photo_filename,
    )
    db.session.add(supplier)
    db.session.commit()
    return jsonify({"id": supplier.id}), 201


@api.patch("/suppliers/<int:supplier_id>")
@jwt_required()
def update_supplier(supplier_id):
    supplier = db.session.get(Supplier, supplier_id)
    if not supplier:
        return jsonify({"message": "Supplier not found"}), 404
    data = request.get_json() or {}
    if "photoFilename" in data:
        photo_filename = data.get("photoFilename") or None
        if not valid_photo_filename(photo_filename):
            return jsonify({"message": "Upload a valid profile photo"}), 400
        supplier.photo_filename = photo_filename
    if "isActive" in data:
        if not isinstance(data["isActive"], bool):
            return jsonify({"message": "Supplier active status must be true or false"}), 400
        supplier.is_active = data["isActive"]
    db.session.commit()
    return jsonify({"id": supplier.id, "photoFilename": supplier.photo_filename})


@api.delete("/suppliers/<int:supplier_id>")
@jwt_required()
def archive_supplier(supplier_id):
    supplier = db.session.get(Supplier, supplier_id)
    if not supplier:
        return jsonify({"message": "Supplier not found"}), 404
    supplier.is_active = False
    db.session.commit()
    return jsonify({"id": supplier.id, "status": "archived"})


@api.get("/employees")
@jwt_required()
def employees():
    query = Employee.query
    if request.args.get("includeArchived") != "true":
        query = query.filter_by(status="active")
    rows = query.order_by(Employee.hire_date.desc(), Employee.id.desc()).all()
    return jsonify([{
        "id": employee.id,
        "code": employee.employee_code,
        "name": employee.full_name,
        "phone": employee.phone,
        "position": employee.position,
        "salary": decimal(employee.basic_salary),
        "status": employee.status,
        "hireDate": employee.hire_date.isoformat() if employee.hire_date else None,
        "photoFilename": employee.photo_filename,
        "isActive": employee.status == "active",
    } for employee in rows])


@api.post("/employees")
@jwt_required()
def create_employee():
    data = request.get_json() or {}
    branch = Branch.query.first()
    employee_code = str(data.get("code", "")).strip()
    employee_name = str(data.get("name", "")).strip()
    hire_date = datetime.utcnow().date()
    if data.get("hireDate"):
        try:
            hire_date = datetime.strptime(data["hireDate"], "%Y-%m-%d").date()
        except (TypeError, ValueError):
            return jsonify({"message": "Hire date must use YYYY-MM-DD format"}), 400
    if not employee_code or not employee_name:
        return jsonify({"message": "Employee code and name are required"}), 400
    photo_filename = data.get("photoFilename") or None
    if not valid_photo_filename(photo_filename):
        return jsonify({"message": "Upload a valid profile photo"}), 400
    if not branch:
        return jsonify({"message": "Create a branch before adding employees"}), 400
    try:
        salary = Decimal(str(data.get("salary", 0)))
        if not salary.is_finite() or salary < 0:
            raise ValueError
    except (TypeError, ValueError, ArithmeticError):
        return jsonify({"message": "Salary must be a non-negative number"}), 400

    employee = Employee.query.filter_by(employee_code=employee_code).first()
    if employee and employee.status == "active":
        return jsonify({"message": "An active employee already uses this code"}), 409

    if employee:
        employee.branch_id = branch.id
        employee.full_name = employee_name
        employee.phone = str(data.get("phone", "")).strip()
        employee.position = str(data.get("position", "")).strip()
        employee.basic_salary = salary
        employee.currency_code = data.get("currencyCode", "USD")
        employee.hire_date = hire_date
        if photo_filename:
            employee.photo_filename = photo_filename
        employee.status = "active"
        db.session.commit()
        return jsonify({"id": employee.id, "rehired": True}), 200

    employee = Employee(
        branch_id=branch.id,
        employee_code=employee_code,
        full_name=employee_name,
        phone=str(data.get("phone", "")).strip(),
        position=str(data.get("position", "")).strip(),
        basic_salary=salary,
        currency_code=data.get("currencyCode", "USD"),
        hire_date=hire_date,
        photo_filename=photo_filename,
    )
    db.session.add(employee)
    db.session.commit()
    return jsonify({"id": employee.id}), 201


@api.patch("/employees/<int:employee_id>")
@jwt_required()
def update_employee(employee_id):
    employee = db.session.get(Employee, employee_id)
    if not employee:
        return jsonify({"message": "Employee not found"}), 404
    data = request.get_json() or {}
    if "photoFilename" in data:
        photo_filename = data.get("photoFilename") or None
        if not valid_photo_filename(photo_filename):
            return jsonify({"message": "Upload a valid profile photo"}), 400
        employee.photo_filename = photo_filename
    if "isActive" in data:
        if not isinstance(data["isActive"], bool):
            return jsonify({"message": "Employee active status must be true or false"}), 400
        employee.status = "active" if data["isActive"] else "inactive"
    db.session.commit()
    return jsonify({"id": employee.id, "photoFilename": employee.photo_filename})


@api.delete("/employees/<int:employee_id>")
@jwt_required()
def archive_employee(employee_id):
    employee = db.session.get(Employee, employee_id)
    if not employee:
        return jsonify({"message": "Employee not found"}), 404
    employee.status = "inactive"
    db.session.commit()
    return jsonify({"id": employee.id, "status": employee.status})


@api.get("/utilities")
@jwt_required()
def utilities():
    return jsonify([{
        "id": u.id,
        "type": u.utility_type,
        "previous": decimal(u.previous_reading),
        "current": decimal(u.current_reading),
        "units": decimal(u.units_consumed),
        "amount": decimal(u.amount),
        "month": u.billing_month,
        "status": u.payment_status,
    } for u in UtilityBill.query.order_by(UtilityBill.id.desc()).all()])


@api.post("/utilities")
@jwt_required()
def create_utility():
    data = request.get_json() or {}
    branch = Branch.query.first()
    previous = Decimal(str(data.get("previous", 0)))
    current = Decimal(str(data.get("current", 0)))
    units = current - previous
    rate = Decimal(str(data.get("rate", 0)))
    bill = UtilityBill(
        branch_id=branch.id,
        utility_type=data["type"],
        previous_reading=previous,
        current_reading=current,
        units_consumed=units,
        rate_per_unit=rate,
        amount=units * rate,
        billing_month=data["month"],
        payment_status=data.get("status", "unpaid"),
    )
    db.session.add(bill)
    db.session.commit()
    return jsonify({"id": bill.id}), 201


@api.get("/taxes")
@jwt_required()
def taxes():
    return jsonify([{
        "id": t.id,
        "type": t.tax_type,
        "period": t.tax_period,
        "taxable": decimal(t.taxable_amount),
        "tax": decimal(t.tax_amount),
        "paid": decimal(t.paid_amount),
        "status": t.status,
    } for t in TaxRecord.query.order_by(TaxRecord.id.desc()).all()])


@api.post("/taxes")
@jwt_required()
def create_tax():
    data = request.get_json() or {}
    branch = Branch.query.first()
    record = TaxRecord(
        branch_id=branch.id,
        tax_type=data["type"],
        tax_period=data["period"],
        taxable_amount=Decimal(str(data.get("taxable", 0))),
        tax_amount=Decimal(str(data["tax"])),
        paid_amount=Decimal(str(data.get("paid", 0))),
        status=data.get("status", "outstanding"),
    )
    db.session.add(record)
    db.session.commit()
    return jsonify({"id": record.id}), 201


@api.get("/orders")
@jwt_required()
def orders():
    rows = OnlineOrder.query.order_by(OnlineOrder.id.desc()).all()
    order_ids = [order.id for order in rows]
    items_by_order = {}
    if order_ids:
        items = db.session.query(OnlineOrderItem, Product.name).join(
            Product, Product.id == OnlineOrderItem.product_id
        ).filter(
            OnlineOrderItem.order_id.in_(order_ids)
        ).order_by(OnlineOrderItem.id).all()
        for item, product_name in items:
            items_by_order.setdefault(item.order_id, []).append({
                "name": product_name,
                "quantity": decimal(item.quantity),
                "unitPrice": decimal(item.unit_price),
                "total": decimal(item.total_amount),
            })
    return jsonify([{
        "id": o.id,
        "number": o.order_number,
        "items": items_by_order.get(o.id, []),
        "total": decimal(o.total_amount),
        "status": o.status,
        "createdAt": o.created_at.isoformat(),
        "paymentStatus": o.payment_status,
        "paidAmount": decimal(o.paid_amount),
        "paidAt": o.paid_at.isoformat() if o.paid_at else None,
        "deliveredAt": o.delivered_at.isoformat() if o.delivered_at else None,
        "customer": o.delivery.customer_name if o.delivery else "",
        "phone": o.delivery.phone if o.delivery else "",
        "address": o.delivery.address if o.delivery else "",
        "latitude": decimal(o.delivery.latitude) if o.delivery and o.delivery.latitude is not None else None,
        "longitude": decimal(o.delivery.longitude) if o.delivery and o.delivery.longitude is not None else None,
        "paymentMethod": o.delivery.payment_method if o.delivery else "",
    } for o in OnlineOrder.query.order_by(OnlineOrder.id.desc()).all()])


@api.get("/inventory")
@jwt_required()
def inventory():
    branch = current_branch()
    if not branch:
        return jsonify({"message": "No active branch configured"}), 400
    rows = Inventory.query.join(Product).filter(
        Inventory.branch_id == branch.id
    ).order_by(Product.name).all()
    return jsonify([{
        "productId": row.product_id,
        "name": row.product.name,
        "sku": row.product.sku,
        "quantity": decimal(row.quantity),
        "minimum": decimal(row.product.min_stock),
        "status": "out" if row.quantity <= 0 else (
            "low" if row.quantity <= row.product.min_stock else "in_stock"
        ),
    } for row in rows])


@api.post("/inventory/adjustments")
@jwt_required()
def adjust_inventory():
    data = request.get_json() or {}
    branch = current_branch()
    if not branch:
        return jsonify({"message": "No active branch configured"}), 400
    try:
        product_id = int(data["productId"])
        change = Decimal(str(data["quantityChange"]))
    except (KeyError, TypeError, ValueError):
        return jsonify({"message": "Product and numeric quantity change are required"}), 400
    product = db.session.get(Product, product_id)
    if not product or change == 0:
        return jsonify({"message": "Choose a product and enter a non-zero adjustment"}), 400
    row = Inventory.query.filter_by(branch_id=branch.id, product_id=product.id).first()
    if not row:
        row = Inventory(branch_id=branch.id, product_id=product.id, quantity=0)
        db.session.add(row)
        db.session.flush()
    if row.quantity + change < 0:
        return jsonify({"message": "Adjustment cannot reduce stock below zero"}), 400
    reason = str(data.get("reason", "Stock count adjustment")).strip()[:200]
    row.quantity += change
    db.session.add(StockMovement(
        branch_id=branch.id, product_id=product.id,
        movement_type="adjustment", quantity_change=change, reason=reason,
    ))
    db.session.commit()
    return jsonify({"quantity": decimal(row.quantity)}), 200


@api.get("/stock-movements")
@jwt_required()
def stock_movements():
    branch = current_branch()
    rows = StockMovement.query.filter_by(branch_id=branch.id).order_by(
        StockMovement.id.desc()
    ).limit(100).all()
    return jsonify([{
        "id": row.id,
        "product": row.product.name,
        "type": row.movement_type,
        "quantityChange": decimal(row.quantity_change),
        "reason": row.reason,
        "createdAt": row.created_at.isoformat(),
    } for row in rows])


@api.get("/purchases")
@jwt_required()
def purchases():
    return jsonify([{
        "id": purchase.id,
        "reference": purchase.reference,
        "supplier": purchase.supplier.name,
        "total": decimal(purchase.total_amount),
        "status": purchase.status,
        "createdAt": purchase.created_at.isoformat(),
    } for purchase in Purchase.query.order_by(Purchase.id.desc()).all()])


@api.post("/purchases")
@jwt_required()
def receive_purchase():
    data = request.get_json() or {}
    branch = current_branch()
    if not branch:
        return jsonify({"message": "No active branch configured"}), 400
    try:
        supplier_id = int(data["supplierId"])
        items = data["items"]
        if not items:
            raise ValueError
    except (KeyError, TypeError, ValueError):
        return jsonify({"message": "Select a supplier and add at least one product"}), 400
    supplier = db.session.get(Supplier, supplier_id)
    if not supplier or not supplier.is_active:
        return jsonify({"message": "Supplier not found"}), 404
    prepared = []
    total = Decimal("0")
    for item in items:
        try:
            product_id = int(item["productId"])
            quantity = Decimal(str(item["quantity"]))
            unit_cost = Decimal(str(item["unitCost"]))
        except (KeyError, TypeError, ValueError):
            return jsonify({"message": "Each received item needs a product, quantity, and unit cost"}), 400
        product = db.session.get(Product, product_id)
        if not product or quantity <= 0 or unit_cost < 0:
            return jsonify({"message": "Purchase contains an invalid product, quantity, or cost"}), 400
        inventory_row = Inventory.query.filter_by(
            branch_id=branch.id, product_id=product.id
        ).first()
        if not inventory_row:
            inventory_row = Inventory(branch_id=branch.id, product_id=product.id, quantity=0)
            db.session.add(inventory_row)
            db.session.flush()
        line_total = quantity * unit_cost
        total += line_total
        prepared.append((product, inventory_row, quantity, unit_cost, line_total))

    reference = f"PO-{datetime.utcnow().strftime('%Y%m%d%H%M%S%f')}"
    purchase = Purchase(
        supplier_id=supplier.id, branch_id=branch.id, reference=reference,
        total_amount=total, status="received",
    )
    db.session.add(purchase)
    db.session.flush()
    for product, inventory_row, quantity, unit_cost, line_total in prepared:
        inventory_row.quantity += quantity
        product.cost_price = unit_cost
        db.session.add(PurchaseItem(
            purchase_id=purchase.id, product_id=product.id, quantity=quantity,
            unit_cost=unit_cost, total_amount=line_total,
        ))
        db.session.add(StockMovement(
            branch_id=branch.id, product_id=product.id, movement_type="purchase",
            quantity_change=quantity, reason=f"Received {reference}",
        ))
    db.session.commit()
    return jsonify({"id": purchase.id, "reference": reference, "total": decimal(total)}), 201


@api.post("/shop/orders")
def create_online_order():
    data = request.get_json() or {}
    required = ("customerName", "phone", "address", "items")
    if any(not data.get(field) for field in required) or not isinstance(data.get("items"), list):
        return jsonify({"message": "Name, phone, delivery address, and products are required"}), 400
    latitude = data.get("latitude")
    longitude = data.get("longitude")
    if (latitude is None) != (longitude is None):
        return jsonify({"message": "Both map coordinates are required"}), 400
    if latitude is not None:
        try:
            latitude = Decimal(str(latitude))
            longitude = Decimal(str(longitude))
            if (
                not latitude.is_finite() or not longitude.is_finite()
                or not Decimal("-90") <= latitude <= Decimal("90")
                or not Decimal("-180") <= longitude <= Decimal("180")
            ):
                raise ValueError
        except (TypeError, ValueError, ArithmeticError):
            return jsonify({"message": "Map coordinates must be valid latitude and longitude"}), 400
    payment_method = data.get("paymentMethod", "cash_on_delivery")
    if payment_method not in ("cash_on_delivery", "khqr"):
        return jsonify({"message": "Unsupported payment method"}), 400
    demo_payment = data.get("demoPayment") is True
    if demo_payment and not current_app.debug:
        return jsonify({"message": "Demo payments are only available in development mode"}), 403
    if demo_payment and payment_method != "khqr":
        return jsonify({"message": "Demo payment is only available for KHQR orders"}), 400
    branch = current_branch()
    if not branch:
        return jsonify({"message": "Store is temporarily unavailable"}), 503

    customer = Customer.query.filter_by(phone=str(data["phone"]).strip()).first()
    if customer:
        customer.name = str(data["customerName"]).strip()
        customer.address = str(data["address"]).strip()
        customer.is_active = True
    else:
        customer = Customer(
            name=str(data["customerName"]).strip(),
            phone=str(data["phone"]).strip(),
            address=str(data["address"]).strip(),
        )
        db.session.add(customer)
        db.session.flush()

    prepared = []
    total = Decimal("0")
    for item in data["items"]:
        try:
            product = db.session.get(Product, int(item["productId"]))
            quantity = Decimal(str(item["quantity"]))
        except (KeyError, TypeError, ValueError):
            return jsonify({"message": "An order item is invalid"}), 400
        if not product or not product.is_active or quantity <= 0:
            return jsonify({"message": "An order item has an invalid product or quantity"}), 400
        stock = Inventory.query.filter_by(
            branch_id=branch.id, product_id=product.id
        ).first()
        if not stock or stock.quantity < quantity:
            return jsonify({"message": f"Not enough stock for {product.name}"}), 409
        line_total = product.selling_price * quantity
        total += line_total
        prepared.append((product, stock, quantity, line_total))

    order_number = f"WEB-{datetime.utcnow().strftime('%Y%m%d%H%M%S%f')}"
    order = OnlineOrder(
        branch_id=branch.id, customer_id=customer.id, order_number=order_number,
        total_amount=total, status="pending",
    )
    if demo_payment:
        order.payment_status = "demo_paid"
        order.paid_amount = total
        order.paid_at = datetime.utcnow()
    db.session.add(order)
    db.session.flush()
    db.session.add(OrderDelivery(
        order_id=order.id,
        customer_name=str(data["customerName"]).strip(),
        phone=str(data["phone"]).strip(),
        address=str(data["address"]).strip(),
        latitude=latitude,
        longitude=longitude,
        delivery_note=str(data.get("deliveryNote", "")).strip(),
        payment_method=payment_method,
    ))
    for product, stock, quantity, line_total in prepared:
        stock.quantity -= quantity
        db.session.add(OnlineOrderItem(
            order_id=order.id, product_id=product.id, quantity=quantity,
            unit_price=product.selling_price, total_amount=line_total,
        ))
        db.session.add(StockMovement(
            branch_id=branch.id, product_id=product.id,
            movement_type="online_order", quantity_change=-quantity,
            reason=f"Reserved for {order_number}",
        ))
    db.session.commit()
    return jsonify({
        "orderNumber": order_number,
        "status": order.status,
        "total": decimal(total),
        "paymentStatus": order.payment_status,
        "paidAmount": decimal(order.paid_amount),
    }), 201


@api.get("/shop/orders/<order_number>")
def track_online_order(order_number):
    phone = request.args.get("phone", "").strip()
    order = OnlineOrder.query.filter_by(order_number=order_number).first()
    if not order or not order.delivery or order.delivery.phone != phone:
        return jsonify({"message": "Order not found. Check the order number and phone number."}), 404
    return jsonify({
        "orderNumber": order.order_number,
        "status": order.status,
        "total": decimal(order.total_amount),
        "address": order.delivery.address,
        "paymentStatus": order.payment_status,
        "paidAmount": decimal(order.paid_amount),
        "createdAt": order.created_at.isoformat(),
    })


def record_online_order_payment(order):
    if order.payment_status == "paid":
        return
    sale = Sale.query.filter_by(
        invoice_number=f"WEB-SALE-{order.order_number}"
    ).first()
    if not sale:
        sale = Sale(
            invoice_number=f"WEB-SALE-{order.order_number}",
            branch_id=order.branch_id,
            subtotal=order.total_amount,
            discount_amount=0,
            tax_amount=0,
            total_amount=order.total_amount,
            currency_code="USD",
            exchange_rate=1,
            payment_method=order.delivery.payment_method,
            status="completed",
        )
        db.session.add(sale)
        db.session.flush()
        for item in OnlineOrderItem.query.filter_by(order_id=order.id).all():
            product = db.session.get(Product, item.product_id)
            db.session.add(SaleItem(
                sale_id=sale.id, product_id=item.product_id, quantity=item.quantity,
                unit_price=item.unit_price, unit_cost=product.cost_price,
                total_amount=item.total_amount,
            ))
    order.payment_status = "paid"
    order.paid_amount = order.total_amount
    order.paid_at = datetime.utcnow()


@api.patch("/orders/<int:order_id>/payment")
@jwt_required()
def confirm_order_payment(order_id):
    order = db.session.get(OnlineOrder, order_id)
    if not order:
        return jsonify({"message": "Order not found"}), 404
    if order.status == "cancelled":
        return jsonify({"message": "A cancelled order cannot be marked as paid"}), 400
    if order.payment_status == "demo_paid":
        return jsonify({"message": "Demo payments cannot be recorded as real sales"}), 400
    record_online_order_payment(order)
    db.session.commit()
    return jsonify({
        "id": order.id,
        "paymentStatus": order.payment_status,
        "paidAmount": decimal(order.paid_amount),
        "paidAt": order.paid_at.isoformat() if order.paid_at else None,
    })


@api.patch("/orders/<int:order_id>/status")
@jwt_required()
def update_order_status(order_id):
    order = db.session.get(OnlineOrder, order_id)
    if not order:
        return jsonify({"message": "Order not found"}), 404
    new_status = (request.get_json() or {}).get("status")
    allowed = {
        "pending": {"confirmed", "cancelled"},
        "confirmed": {"preparing", "cancelled"},
        "preparing": {"ready", "cancelled"},
        "ready": {"out_for_delivery", "cancelled"},
        "out_for_delivery": {"delivered"},
        "delivered": set(),
        "cancelled": set(),
    }
    if new_status not in allowed.get(order.status, set()):
        return jsonify({"message": f"Cannot move an order from {order.status} to {new_status}"}), 400

    if new_status == "cancelled":
        if order.payment_status == "paid":
            return jsonify({"message": "A paid order cannot be cancelled without recording a refund"}), 400
        for item in OnlineOrderItem.query.filter_by(order_id=order.id).all():
            stock = Inventory.query.filter_by(
                branch_id=order.branch_id, product_id=item.product_id
            ).first()
            if stock:
                stock.quantity += item.quantity
            db.session.add(StockMovement(
                branch_id=order.branch_id, product_id=item.product_id,
                movement_type="order_cancelled", quantity_change=item.quantity,
                reason=f"Restocked cancelled {order.order_number}",
            ))
    order.status = new_status
    if new_status == "delivered":
        order.delivered_at = datetime.utcnow()
    if new_status == "delivered" and order.delivery.payment_method == "cash_on_delivery":
        record_online_order_payment(order)
    db.session.commit()
    return jsonify({"id": order.id, "status": order.status})


@api.get("/reports/finance")
@jwt_required()
def financial_report():
    branch = current_branch()
    if not branch:
        return jsonify({"message": "No active branch configured"}), 400
    sales = db.session.query(func.coalesce(func.sum(Sale.total_amount), 0)).filter(
        Sale.branch_id == branch.id
    ).scalar()
    expenses_total = db.session.query(func.coalesce(func.sum(Expense.amount), 0)).filter(
        Expense.branch_id == branch.id
    ).scalar()
    purchases_total = db.session.query(func.coalesce(func.sum(Purchase.total_amount), 0)).filter(
        Purchase.branch_id == branch.id
    ).scalar()
    sale_currency_factor = case(
        (Sale.currency_code == "KHR", Sale.exchange_rate),
        else_=1,
    )
    cogs = db.session.query(func.coalesce(
        func.sum(SaleItem.unit_cost * SaleItem.quantity / sale_currency_factor), 0
    )).select_from(SaleItem).join(
        Sale, Sale.id == SaleItem.sale_id
    ).filter(Sale.branch_id == branch.id).scalar()
    return jsonify({
        "salesRevenue": decimal(sales),
        "operatingExpenses": decimal(expenses_total),
        "purchases": decimal(purchases_total),
        "costOfGoodsSold": decimal(cogs),
        "grossProfit": decimal(sales) - decimal(cogs),
        "netOperatingProfit": decimal(sales) - decimal(cogs) - decimal(expenses_total),
    })
