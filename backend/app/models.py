from datetime import datetime
from decimal import Decimal
from werkzeug.security import generate_password_hash, check_password_hash
from extensions import db


class Branch(db.Model):
    __tablename__ = "branches"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(150), nullable=False)
    code = db.Column(db.String(20), unique=True, nullable=False)
    address = db.Column(db.Text)
    phone = db.Column(db.String(30))
    is_active = db.Column(db.Boolean, default=True)


class User(db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    branch_id = db.Column(db.Integer, db.ForeignKey("branches.id"))
    username = db.Column(db.String(100), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(30), default="cashier")
    is_active = db.Column(db.Boolean, default=True)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class Category(db.Model):
    __tablename__ = "categories"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(150), nullable=False)


class Product(db.Model):
    __tablename__ = "products"
    id = db.Column(db.Integer, primary_key=True)
    category_id = db.Column(db.Integer, db.ForeignKey("categories.id"))
    name = db.Column(db.String(200), nullable=False)
    sku = db.Column(db.String(50), unique=True, nullable=False)
    barcode = db.Column(db.String(100), unique=True)
    cost_price = db.Column(db.Numeric(14, 4), nullable=False, default=0)
    selling_price = db.Column(db.Numeric(14, 4), nullable=False)
    min_stock = db.Column(db.Numeric(14, 3), default=0)
    image_url = db.Column(db.Text)
    is_active = db.Column(db.Boolean, default=True)
    category = db.relationship("Category")


class Inventory(db.Model):
    __tablename__ = "inventory"
    id = db.Column(db.Integer, primary_key=True)
    branch_id = db.Column(db.Integer, db.ForeignKey("branches.id"), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey("products.id"), nullable=False)
    quantity = db.Column(db.Numeric(14, 3), nullable=False, default=0)
    product = db.relationship("Product")
    __table_args__ = (
        db.UniqueConstraint("branch_id", "product_id", name="uq_branch_product"),
    )


class StockMovement(db.Model):
    __tablename__ = "stock_movements"
    id = db.Column(db.Integer, primary_key=True)
    branch_id = db.Column(db.Integer, db.ForeignKey("branches.id"), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey("products.id"), nullable=False)
    movement_type = db.Column(db.String(30), nullable=False)
    quantity_change = db.Column(db.Numeric(14, 3), nullable=False)
    reason = db.Column(db.String(200))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    product = db.relationship("Product")


class Sale(db.Model):
    __tablename__ = "sales"
    id = db.Column(db.Integer, primary_key=True)
    invoice_number = db.Column(db.String(50), unique=True, nullable=False)
    branch_id = db.Column(db.Integer, db.ForeignKey("branches.id"), nullable=False)
    subtotal = db.Column(db.Numeric(14, 4), nullable=False)
    discount_amount = db.Column(db.Numeric(14, 4), default=0)
    tax_amount = db.Column(db.Numeric(14, 4), default=0)
    total_amount = db.Column(db.Numeric(14, 4), nullable=False)
    currency_code = db.Column(db.String(3), default="USD")
    exchange_rate = db.Column(db.Numeric(18, 6), default=1)
    payment_method = db.Column(db.String(30), nullable=False)
    status = db.Column(db.String(30), default="completed")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class SaleItem(db.Model):
    __tablename__ = "sale_items"
    id = db.Column(db.Integer, primary_key=True)
    sale_id = db.Column(db.Integer, db.ForeignKey("sales.id"), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey("products.id"), nullable=False)
    quantity = db.Column(db.Numeric(14, 3), nullable=False)
    unit_price = db.Column(db.Numeric(14, 4), nullable=False)
    unit_cost = db.Column(db.Numeric(14, 4), nullable=False)
    total_amount = db.Column(db.Numeric(14, 4), nullable=False)


class Expense(db.Model):
    __tablename__ = "expenses"
    id = db.Column(db.Integer, primary_key=True)
    branch_id = db.Column(db.Integer, db.ForeignKey("branches.id"), nullable=False)
    category = db.Column(db.String(50), nullable=False)
    description = db.Column(db.Text)
    amount = db.Column(db.Numeric(14, 4), nullable=False)
    currency_code = db.Column(db.String(3), default="USD")
    expense_date = db.Column(db.Date, default=lambda: datetime.utcnow().date())
    payment_status = db.Column(db.String(30), default="paid")


class Customer(db.Model):
    __tablename__ = "customers"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(150), nullable=False)
    phone = db.Column(db.String(30), unique=True)
    address = db.Column(db.Text)
    photo_filename = db.Column(db.String(100))
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    is_active = db.Column(db.Boolean, default=True)


class Supplier(db.Model):
    __tablename__ = "suppliers"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(150), nullable=False)
    phone = db.Column(db.String(30))
    email = db.Column(db.String(150))
    address = db.Column(db.Text)
    photo_filename = db.Column(db.String(100))
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    is_active = db.Column(db.Boolean, default=True)


class Purchase(db.Model):
    __tablename__ = "purchases"
    id = db.Column(db.Integer, primary_key=True)
    supplier_id = db.Column(db.Integer, db.ForeignKey("suppliers.id"), nullable=False)
    branch_id = db.Column(db.Integer, db.ForeignKey("branches.id"), nullable=False)
    reference = db.Column(db.String(50), unique=True, nullable=False)
    total_amount = db.Column(db.Numeric(14, 4), nullable=False)
    status = db.Column(db.String(30), default="received")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    supplier = db.relationship("Supplier")


class PurchaseItem(db.Model):
    __tablename__ = "purchase_items"
    id = db.Column(db.Integer, primary_key=True)
    purchase_id = db.Column(db.Integer, db.ForeignKey("purchases.id"), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey("products.id"), nullable=False)
    quantity = db.Column(db.Numeric(14, 3), nullable=False)
    unit_cost = db.Column(db.Numeric(14, 4), nullable=False)
    total_amount = db.Column(db.Numeric(14, 4), nullable=False)


class Employee(db.Model):
    __tablename__ = "employees"
    id = db.Column(db.Integer, primary_key=True)
    branch_id = db.Column(db.Integer, db.ForeignKey("branches.id"), nullable=False)
    employee_code = db.Column(db.String(30), unique=True, nullable=False)
    full_name = db.Column(db.String(150), nullable=False)
    phone = db.Column(db.String(30))
    position = db.Column(db.String(100))
    basic_salary = db.Column(db.Numeric(14, 4), nullable=False, default=0)
    currency_code = db.Column(db.String(3), default="USD")
    hire_date = db.Column(db.Date, default=lambda: datetime.utcnow().date())
    photo_filename = db.Column(db.String(100))
    status = db.Column(db.String(30), default="active")


class UtilityBill(db.Model):
    __tablename__ = "utility_bills"
    id = db.Column(db.Integer, primary_key=True)
    branch_id = db.Column(db.Integer, db.ForeignKey("branches.id"), nullable=False)
    utility_type = db.Column(db.String(30), nullable=False)
    previous_reading = db.Column(db.Numeric(14, 3), default=0)
    current_reading = db.Column(db.Numeric(14, 3), default=0)
    units_consumed = db.Column(db.Numeric(14, 3), default=0)
    rate_per_unit = db.Column(db.Numeric(14, 4), default=0)
    amount = db.Column(db.Numeric(14, 4), nullable=False)
    currency_code = db.Column(db.String(3), default="USD")
    billing_month = db.Column(db.String(20), nullable=False)
    payment_status = db.Column(db.String(30), default="unpaid")


class TaxRecord(db.Model):
    __tablename__ = "tax_records"
    id = db.Column(db.Integer, primary_key=True)
    branch_id = db.Column(db.Integer, db.ForeignKey("branches.id"), nullable=False)
    tax_type = db.Column(db.String(100), nullable=False)
    tax_period = db.Column(db.String(30), nullable=False)
    taxable_amount = db.Column(db.Numeric(16, 4), default=0)
    tax_amount = db.Column(db.Numeric(16, 4), nullable=False)
    paid_amount = db.Column(db.Numeric(16, 4), default=0)
    currency_code = db.Column(db.String(3), default="USD")
    due_date = db.Column(db.Date)
    status = db.Column(db.String(30), default="outstanding")


class OnlineOrder(db.Model):
    __tablename__ = "orders"
    id = db.Column(db.Integer, primary_key=True)
    branch_id = db.Column(db.Integer, db.ForeignKey("branches.id"), nullable=False)
    customer_id = db.Column(db.Integer, db.ForeignKey("customers.id"))
    order_number = db.Column(db.String(50), unique=True, nullable=False)
    total_amount = db.Column(db.Numeric(14, 4), nullable=False)
    status = db.Column(db.String(30), default="pending")
    payment_status = db.Column(db.String(20), nullable=False, default="unpaid")
    paid_amount = db.Column(db.Numeric(14, 4), nullable=False, default=0)
    paid_at = db.Column(db.DateTime)
    delivered_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    delivery = db.relationship("OrderDelivery", uselist=False, backref="order")


class OnlineOrderItem(db.Model):
    __tablename__ = "order_items"
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey("orders.id"), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey("products.id"), nullable=False)
    quantity = db.Column(db.Numeric(14, 3), nullable=False)
    unit_price = db.Column(db.Numeric(14, 4), nullable=False)
    total_amount = db.Column(db.Numeric(14, 4), nullable=False)


class OrderDelivery(db.Model):
    __tablename__ = "order_delivery"
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey("orders.id"), nullable=False, unique=True)
    customer_name = db.Column(db.String(150), nullable=False)
    phone = db.Column(db.String(30), nullable=False)
    address = db.Column(db.Text, nullable=False)
    latitude = db.Column(db.Numeric(10, 7))
    longitude = db.Column(db.Numeric(10, 7))
    delivery_note = db.Column(db.Text)
    payment_method = db.Column(db.String(30), default="cash_on_delivery")
