# Brew & Bite Cafe Management System

A responsive, beginner-friendly Flask project with customer ordering, table reservations and an admin dashboard.

## Features
- Customer registration, login and logout
- Menu browsing by category and cart
- Order placement, 5% GST calculation and order history
- Table booking for 20 tables, with same-table/date/time conflict checking
- Booking history and cancellation
- Admin dashboard: customer/order/booking/revenue summary
- Admin menu availability management
- Admin booking confirmation/cancellation and order status updates
- Daily sales report
- SQLite database created automatically on first run

## Run on macOS
1. Install Python 3.
2. Open Terminal and go to this folder:
   `cd ~/Downloads/Cafe_Management_System`
3. Create a virtual environment:
   `python3 -m venv venv`
4. Activate it:
   `source venv/bin/activate`
5. Install dependencies:
   `pip install -r requirements.txt`
6. Start:
   `python3 app.py`
7. Open `http://127.0.0.1:5000`

## Demo admin login
- Email: `admin@cafe.com`
- Password: `Admin@123`

Change the demo password and `SECRET_KEY` before deploying publicly. Do not use Flask debug mode in production.

## Important notes
- The project uses SQLite so it runs immediately without installing MySQL. `cafe.db` is created automatically.
- “UPI at Cafe” is only a payment preference/status record. A real online payment gateway is not integrated.
- Contact form is a UI demo and does not send/store messages.
- Table availability is checked for an exact table, date and time. Admin confirmation is required.
- This is a learning/portfolio starter; add CSRF protection, stronger validation, proper table capacity rules, and production deployment configuration before real business use.
