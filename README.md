# Mini Mart Management System

A responsive management dashboard and POS for a Cambodian mini mart. The project uses React/Vite for the frontend and Flask/SQLAlchemy for the backend.

## Features in this MVP

- Role-based staff accounts for Admin, Manager, Seller, and HR
- Dashboard metrics and sales chart
- Product catalog with minimum-stock alerts
- A 56-item starter catalog across everyday grocery categories, with product photos
- Supplier purchases that receive products into stock
- POS checkout with USD/KHR pricing and stock deduction
- Inventory count corrections, damage/loss adjustments, and movement history
- Expense recording
- Income, purchases, cost of goods sold, and operating-expense totals
- Public customer shop at `/shop`, connected to the same product and inventory data
- Responsive admin and customer layouts for phones, tablets, and desktop computers
- Delivery checkout, order tracking by order number and phone, and staff delivery-status updates
- Google Maps delivery previews, optional customer GPS pins, and staff map links for online orders
- Customer and supplier records
- Searchable customer, supplier, and employee profiles with uploaded photos and record/hire dates
- PostgreSQL-ready SQLAlchemy configuration
- SQLite local fallback

## Run locally

On Windows, start both servers with `start-dev.cmd` from the project folder. Keep both opened terminal windows running, then open `http://localhost:5173`. If the frontend is already running and login shows `502`, run `start-backend.cmd` instead.

If PowerShell blocks `.ps1` scripts, this `.cmd` launcher avoids that execution policy restriction.

Alternatively, start the backend and frontend separately:

```powershell
cd backend
.\venv\Scripts\python.exe run.py
```

Start the frontend in another terminal:

```powershell
cd frontend
npm.cmd run dev
```

Open `http://localhost:5173`.

The public customer website opens at `http://localhost:5173` (also available at `/shop`). Use **Staff / CEO login** in the website header to open the management system at `/admin`. In the management sidebar, use **Open customer website** to return to the shop.

The QuickMart logo is `frontend/public/quickmart-logo.png` and is used in the customer shop and staff management screens.

Customer, supplier, and employee profile photos accept PNG, JPG, GIF, or WEBP images up to 5 MB. Uploaded files are stored under the backend instance uploads directory; customer and supplier records show their added date, and employee records show the hire date. Delete archives a profile and preserves transaction history; use **Show archived** to restore it later.

The Vite development server proxies frontend `/api` requests to the Flask backend at port 5000. For a deployed frontend, set `VITE_API_URL` to the backend API base URL.

Default system login at `/admin`:

- Username: `admin`
- Password: `admin123`

The backend is available at `http://localhost:5000/api`.

Admins can create multiple staff accounts and manage them under **Staff access**; accounts with the same role share permissions. Admins have full access, Managers can manage operations and reports, Sellers can use POS and view products, and HR can manage employee profiles. Backend endpoints enforce these permissions as well as the management navigation.

## Main workflows

1. Add a supplier under **Suppliers**.
2. Add a product under **Products**, setting its cost, selling price, and low-stock threshold.
3. Use **Purchases & Restocking** to receive stock from a supplier. Stock increases and a movement record is saved.
4. Sell at the counter under **POS**, or take customer orders from the `/shop` website. Both use the same inventory.
5. View stock levels and correct counts under **Inventory**. Negative adjustments are blocked if they would make stock less than zero.
6. Enter business expenses under **Expenses** and compare income, stock costs, and operating expenses under **Income & expenses**.
7. Process customer orders through confirmed → preparing → ready → out for delivery → delivered. Cancelling an unpaid order releases its reserved stock. Confirm KHQR payments in **Online orders** after checking the bank transfer; cash-on-delivery payments are recorded when the order is marked delivered. Confirmed payments appear in sales and income reports.

The starter catalog is seeded whenever the backend starts, including when a database already exists. Product photos are served from Unsplash and require an internet connection; new products can use their own image URL.

The supplied ABA merchant QR is included at `frontend/public/khqr.png` and appears at checkout when customers select KHQR. The exact cart/order total is shown beside it, but customers must enter that amount manually because this is a static QR. Staff must verify the transfer and select **Confirm payment received** in **Online orders** before the amount is added to sales and income reports; automatic amount-prefill and payment verification require merchant API access. Replace the image to change the payment QR.

For a classroom demo, when both the Vite frontend and Flask backend are running in development mode, the KHQR checkout button simulates a successful payment. The order and demo-paid amount are saved and labeled **DEMO PAID**. When staff marks it delivered, its amount is added to the development dashboard's **Today sales (demo included)** and **Delivered demos** totals, but is excluded from real sales and revenue reports. No real payment is made. Do not scan the real merchant QR during the demo. Production builds do not enable this simulation.

At delivery checkout, customers can enter any delivery address, preview it on Google Maps, or share their current location to attach exact coordinates. Staff can open the saved address or pin in Google Maps from **Online orders**. Location sharing requires the customer's permission and a secure context (HTTPS, or localhost during development).

## PostgreSQL

Copy `backend/.env.example` to `backend/.env` and set `DATABASE_URL` to your PostgreSQL connection string before starting the backend. Create the database first:

```sql
CREATE DATABASE mini_mart_db;
```

Change the default staff password and secret keys before exposing the app outside your computer. Static KHQR payments must be verified by staff in **Online orders** before sales reports record the payment. Automatic payment confirmation requires a merchant payment-provider integration and credentials configured securely on the server.
