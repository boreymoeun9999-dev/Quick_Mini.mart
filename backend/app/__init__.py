from flask import Flask
from flask_cors import CORS
from sqlalchemy import inspect, text
from config import Config
from extensions import db, jwt, migrate
from app.routes import api
from app.models import Branch, User, Category, Product, Inventory


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.from_object(Config)
    app.config.setdefault("MAX_CONTENT_LENGTH", 6 * 1024 * 1024)
    if test_config:
        app.config.update(test_config)
    CORS(app, resources={r"/api/*": {"origins": "*"}})

    db.init_app(app)
    jwt.init_app(app)
    migrate.init_app(app, db)
    app.register_blueprint(api)

    with app.app_context():
        db.create_all()
        add_contact_profile_columns()
        add_delivery_location_columns()
        add_order_payment_columns()
        seed_database()
    return app


def add_contact_profile_columns():
    columns_by_table = {
        "customers": {
            "photo_filename": "VARCHAR(100)",
            "created_at": "TIMESTAMP",
        },
        "suppliers": {
            "photo_filename": "VARCHAR(100)",
            "created_at": "TIMESTAMP",
        },
        "employees": {
            "photo_filename": "VARCHAR(100)",
        },
    }
    with db.engine.begin() as connection:
        for table, columns in columns_by_table.items():
            existing = {column["name"] for column in inspect(db.engine).get_columns(table)}
            for name, column_type in columns.items():
                if name not in existing:
                    connection.execute(text(
                        f"ALTER TABLE {table} ADD COLUMN {name} {column_type}"
                    ))
            if table in ("customers", "suppliers"):
                connection.execute(text(
                    f"UPDATE {table} SET created_at = CURRENT_TIMESTAMP WHERE created_at IS NULL"
                ))


def add_delivery_location_columns():
    columns = {column["name"] for column in inspect(db.engine).get_columns("order_delivery")}
    with db.engine.begin() as connection:
        if "latitude" not in columns:
            connection.execute(text("ALTER TABLE order_delivery ADD COLUMN latitude NUMERIC(10, 7)"))
        if "longitude" not in columns:
            connection.execute(text("ALTER TABLE order_delivery ADD COLUMN longitude NUMERIC(10, 7)"))
        if "payment_method" not in columns:
            connection.execute(text(
                "ALTER TABLE order_delivery ADD COLUMN payment_method "
                "VARCHAR(30) NOT NULL DEFAULT 'cash_on_delivery'"
            ))


def add_order_payment_columns():
    columns = {column["name"] for column in inspect(db.engine).get_columns("orders")}
    with db.engine.begin() as connection:
        if "payment_status" not in columns:
            connection.execute(text(
                "ALTER TABLE orders ADD COLUMN payment_status VARCHAR(20) NOT NULL DEFAULT 'unpaid'"
            ))
        if "paid_amount" not in columns:
            connection.execute(text(
                "ALTER TABLE orders ADD COLUMN paid_amount NUMERIC(14, 4) NOT NULL DEFAULT 0"
            ))
        if "paid_at" not in columns:
            connection.execute(text("ALTER TABLE orders ADD COLUMN paid_at DATETIME"))
        if "delivered_at" not in columns:
            connection.execute(text("ALTER TABLE orders ADD COLUMN delivered_at DATETIME"))
        connection.execute(text(
            "UPDATE orders SET payment_status = 'paid', paid_amount = total_amount, "
            "paid_at = COALESCE(paid_at, created_at) "
            "WHERE status = 'delivered' AND payment_status = 'unpaid' "
            "AND EXISTS (SELECT 1 FROM sales "
            "WHERE sales.invoice_number = 'WEB-SALE-' || orders.order_number)"
        ))


def seed_database():
    branch = Branch.query.filter_by(code="MAIN-01").first()
    if not branch:
        branch = Branch(
            name="Main Branch", code="MAIN-01",
            address="Phnom Penh, Cambodia", phone="+855",
        )
        db.session.add(branch)
        db.session.flush()

    owner = User.query.filter_by(username="admin").first()
    if not owner:
        owner = User(username="admin", role="owner", branch_id=branch.id)
        owner.set_password("admin123")
        db.session.add(owner)

    catalog = [
        ("Water 500ml", "WATER-500", "Beverages", "0.20", "0.35", 80, "photo-1548839140-29a749e1cf4d"),
        ("Coca-Cola", "COKE-330", "Beverages", "0.35", "0.60", 45, "photo-1554866585-cd94860890b7"),
        ("Instant Noodles", "NOODLE-001", "Snacks", "0.25", "0.40", 120, "photo-1569718212165-3a8278d5f624"),
        ("Fresh Milk", "MILK-1L", "Dairy", "0.80", "1.10", 24, "photo-1550583724-b2692b85b150"),
        ("Orange Juice 1L", "JUICE-ORG-1L", "Beverages", "1.10", "1.65", 24, "photo-1600271886742-f049cd451bba"),
        ("Green Tea Bottle", "TEA-GREEN-500", "Beverages", "0.45", "0.75", 36, "photo-1556679343-c7306c1976bc"),
        ("Sparkling Water", "WATER-SPARK-500", "Beverages", "0.35", "0.65", 30, "photo-1513558161293-cdab765edfd7"),
        ("Iced Coffee Can", "COFFEE-ICE-250", "Beverages", "0.55", "0.90", 24, "photo-1517701550927-30cf4ba1dba5"),
        ("Potato Chips", "CHIPS-SEA-150", "Snacks", "0.55", "0.85", 32, "photo-1566478989037-eec170784d0b"),
        ("Chocolate Cookies", "COOKIE-CHOCO-200", "Snacks", "0.70", "1.10", 28, "photo-1499636136210-6f4ee915583e"),
        ("Milk Chocolate Bar", "CHOCO-MILK-100", "Snacks", "0.60", "0.95", 40, "photo-1511381939415-e44015466834"),
        ("Salted Peanuts", "NUT-PEANUT-150", "Snacks", "0.45", "0.75", 30, "photo-1505576399274-565b52d4ac71"),
        ("Butter Croissant", "BAKE-CROISSANT", "Bakery", "0.55", "0.90", 18, "photo-1555507036-ab1f4038808a"),
        ("Sliced White Bread", "BAKE-BREAD-01", "Bakery", "0.80", "1.20", 20, "photo-1509440159596-0249088772ff"),
        ("Eggs (10 pack)", "DAIRY-EGG-10", "Dairy", "1.20", "1.75", 18, "photo-1506976785307-8732e854ad03"),
        ("Cheddar Cheese", "DAIRY-CHED-200", "Dairy", "1.40", "2.10", 14, "photo-1486297678162-eb2a19b0a32d"),
        ("Yogurt Strawberry", "DAIRY-YOG-STRAW", "Dairy", "0.45", "0.75", 24, "photo-1488477181946-6428a0291777"),
        ("Bananas (per bunch)", "PROD-BANANA", "Produce", "0.80", "1.25", 20, "photo-1571771894821-ce9b6c11b08e"),
        ("Red Apples (3 pack)", "PROD-APPLE-3", "Produce", "1.00", "1.55", 16, "photo-1560806887-1e4cd0b6cbd6"),
        ("Fresh Oranges (3 pack)", "PROD-ORANGE-3", "Produce", "0.90", "1.40", 18, "photo-1547514701-42782101795e"),
        ("Tomatoes (500g)", "PROD-TOMATO-500", "Produce", "0.65", "1.05", 16, "photo-1546094096-0df4bcaaa337"),
        ("Potatoes (1kg)", "PROD-POTATO-1K", "Produce", "0.75", "1.15", 20, "photo-1518977676601-b53f82aba655"),
        ("Jasmine Rice (2kg)", "PANTRY-RICE-2K", "Pantry", "2.10", "2.95", 24, "photo-1586201375761-83865001e31c"),
        ("Cooking Oil (1L)", "PANTRY-OIL-1L", "Pantry", "1.50", "2.10", 18, "photo-1474979266404-7eaacbcd87c5"),
        ("Tomato Ketchup", "PANTRY-KETCHUP", "Pantry", "0.85", "1.30", 20, "photo-1472476443507-c7a5948772fc"),
        ("Canned Sweet Corn", "PANTRY-CORN-400", "Pantry", "0.60", "0.95", 24, "photo-1604908176997-125f25cc6f3d"),
        ("Laundry Detergent", "HOME-DET-1K", "Household", "2.30", "3.25", 16, "photo-1604335399105-a0c585fd81a1"),
        ("Dishwashing Liquid", "HOME-DISH-500", "Household", "1.00", "1.55", 18, "photo-1583947215259-38e31be8751f"),
        ("Paper Towels (2 pack)", "HOME-TOWEL-2", "Household", "1.20", "1.85", 18, "photo-1584556812952-905ffd0c611a"),
        ("Toothpaste", "CARE-TOOTH-100", "Personal care", "0.95", "1.45", 24, "photo-1609840114035-3c981b782dfe"),
        ("Shampoo (400ml)", "CARE-SHAMPOO-400", "Personal care", "2.00", "2.90", 16, "photo-1608248543803-ba4f8c70ae0b"),
        ("Hand Soap", "CARE-SOAP-250", "Personal care", "0.75", "1.20", 22, "photo-1600857544200-b2f666a9a2ec"),
        ("Vanilla Ice Cream", "FROZEN-ICE-VAN", "Frozen", "2.20", "3.20", 12, "photo-1563805042-7684c019e1cb"),
        ("Frozen Mixed Vegetables", "FROZEN-VEG-500", "Frozen", "1.30", "1.95", 14, "photo-1540420773420-3366772f4999"),
        ("Baby Wipes", "BABY-WIPES-80", "Baby care", "1.40", "2.10", 16, "photo-1515488042361-ee00e0ddd4e4"),
        ("Energy Drink (250ml)", "BEV-ENERGY-250", "Beverages", "0.45", "0.75", 24, "photo-1560689189-65b6ed6228e7"),
        ("Crackers (200g)", "SNACK-CRACKER-200", "Snacks", "0.55", "0.90", 24, "photo-1691332663036-6f196621c2ee"),
        ("Butter (200g)", "DAIRY-BUTTER-200", "Dairy", "1.10", "1.65", 16, "photo-1589985270826-4b7bb135bc9d"),
        ("Plain Yogurt (500g)", "DAIRY-YOG-PLAIN", "Dairy", "0.85", "1.30", 18, "photo-1604095853918-1a1823a63dd5"),
        ("French Baguette", "BAKE-BAGUETTE", "Bakery", "0.65", "1.00", 16, "photo-1599819055803-717bba43890f"),
        ("Blueberry Muffin", "BAKE-MUFFIN-BLUE", "Bakery", "0.70", "1.10", 14, "photo-1607958996333-41aef7caefaa"),
        ("Chocolate Donut", "BAKE-DONUT-CHOCO", "Bakery", "0.55", "0.90", 14, "photo-1551106652-a5bcf4b29ab6"),
        ("Carrots (500g)", "PROD-CARROT-500", "Produce", "0.55", "0.90", 18, "photo-1590868309235-ea34bed7bd7f"),
        ("Soy Sauce (500ml)", "PANTRY-SOY-500", "Pantry", "0.75", "1.20", 18, "photo-1582581720432-de83a98176ab"),
        ("Canned Tuna", "PANTRY-TUNA-185", "Pantry", "0.95", "1.50", 20, "photo-1590769383363-5681e57ff10f"),
        ("Facial Tissue Box", "HOME-TISSUE-BOX", "Household", "0.70", "1.10", 20, "photo-1609840112990-4265448268d1"),
        ("Trash Bags (30 pack)", "HOME-TRASH-30", "Household", "1.10", "1.75", 16, "photo-1606037150583-fb842a55bae7"),
        ("Body Wash (400ml)", "CARE-BODYWASH-400", "Personal care", "1.80", "2.60", 16, "photo-1725940889761-35d90aead72d"),
        ("Toothbrush", "CARE-TOOTHBRUSH", "Personal care", "0.45", "0.80", 24, "photo-1693692258834-74c62f467cb7"),
        ("Frozen Dumplings", "FROZEN-DUMPLING-500", "Frozen", "2.10", "3.10", 12, "photo-1496116218417-1a781b1c416c"),
        ("Chicken Nuggets (500g)", "FROZEN-NUGGET-500", "Frozen", "2.50", "3.60", 12, "photo-1627662055487-551888db3aa8"),
        ("Frozen Fish Fillet (400g)", "FROZEN-FISH-400", "Frozen", "2.80", "4.00", 10, "photo-1634932515818-7f9292c4e149"),
        ("Baby Diapers (M, 20 pack)", "BABY-DIAPER-M20", "Baby care", "3.20", "4.50", 12, "photo-1716972065448-e08a46809530"),
        ("Baby Formula (400g)", "BABY-FORMULA-400", "Baby care", "5.50", "7.20", 10, "photo-1623707430616-d9f956bcac2b"),
        ("Baby Lotion (200ml)", "BABY-LOTION-200", "Baby care", "1.80", "2.70", 12, "photo-1623143445418-40c192fa3d11"),
        ("Baby Cereal (200g)", "BABY-CEREAL-200", "Baby care", "2.00", "3.00", 12, "photo-1574665619640-df774e5f01bb"),
    ]
    category_names = {row[2] for row in catalog}
    categories = {category.name: category for category in Category.query.all()}
    for name in category_names:
        if name not in categories:
            category = Category(name=name)
            db.session.add(category)
            categories[name] = category
    db.session.flush()
    used_barcodes = {
        barcode for (barcode,) in db.session.query(Product.barcode).filter(
            Product.barcode.isnot(None)
        ).all()
    }

    for name, sku, category_name, cost, price, stock, photo_id in catalog:
        product = Product.query.filter_by(sku=sku).first()
        image_url = (
            f"https://images.unsplash.com/{photo_id}"
            "?auto=format&fit=crop&w=640&q=80"
        )
        if not product:
            barcode = f"885{sku[-6:].replace('-', '')}"
            if barcode in used_barcodes:
                barcode = f"885{sku.replace('-', '')}"
            base_barcode = barcode
            suffix = 1
            while barcode in used_barcodes:
                barcode = f"{base_barcode}{suffix}"
                suffix += 1
            product = Product(
                category_id=categories[category_name].id,
                name=name,
                sku=sku,
                barcode=barcode,
                cost_price=cost,
                selling_price=price,
                min_stock=10,
            )
            used_barcodes.add(barcode)
            db.session.add(product)
            db.session.flush()
            db.session.add(Inventory(
                branch_id=branch.id, product_id=product.id, quantity=stock,
            ))
        elif not Inventory.query.filter_by(
            branch_id=branch.id, product_id=product.id
        ).first():
            db.session.add(Inventory(
                branch_id=branch.id, product_id=product.id, quantity=stock,
            ))
        product.image_url = image_url
    db.session.commit()
