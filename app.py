from flask import Flask, render_template, request, redirect, session
import mysql.connector
from functools import wraps

def login_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if not session.get('logged_in'):
            return redirect('/login_inline')
        return f(*args, **kwargs)
    return wrapper

app = Flask(__name__)
app.secret_key = "secret123"

# 🔌 DATABASE CONNECTION
def get_db_connection():
    return mysql.connector.connect(
        host="localhost",
        user="root",
        password="0416",
        database="restaurant_db"
    )


# =========================
# 📞 SUPPORT TICKETS SYSTEM
# =========================

def ensure_tickets_table():
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS tickets (
            id INT AUTO_INCREMENT PRIMARY KEY,
            name VARCHAR(100),
            email VARCHAR(100),
            subject VARCHAR(200),
            message TEXT,
            status VARCHAR(50) DEFAULT 'Pending'
        )
    """)

    conn.commit()
    conn.close()  


@app.route('/contact')
def contact():
    return render_template('contact.html')


@app.route('/submit_ticket', methods=['POST'])
def submit_ticket():

    ensure_tickets_table()

    name = request.form['name']
    email = request.form['email']
    subject = request.form['subject']
    message = request.form['message']

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO tickets (name, email, subject, message, status)
        VALUES (%s, %s, %s, %s, %s)
    """, (name, email, subject, message, "Pending"))

    conn.commit()
    conn.close()

    return redirect('/contact')
# 🔐 ADMIN LOGIN PROTECTION
def admin_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if not session.get('admin'):
            return redirect('/admin_login')
        return f(*args, **kwargs)
    return wrapper
# 🏠 HOME PAGE
@app.route('/')
def index():

    print("logged_in =", session.get('logged_in'))
    print("otp_sent =", session.get('otp_sent'))
    print("otp =", session.get('otp'))
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM menu")
    items = cursor.fetchall()

    conn.close()

    return render_template('index.html', items=items)


# ➕ ADD TO CART
# =========================
# ADD TO CART
# =========================

@app.route('/add', methods=['POST'])
def add():

    if not session.get('logged_in'):
        return redirect('/')

    name = request.form['name']
    price = int(request.form['price'])
    quantity = int(request.form.get('quantity', 1))

    total_price = price * quantity

    if 'cart_items' not in session:
        session['cart_items'] = []

    cart_items = session['cart_items']

    cart_items.append({
        'name': name,
        'price': total_price,
        'quantity': quantity
    })

    session['cart_items'] = cart_items
    session.modified = True

    return redirect('/')
# 🛒 CART PAGE + 💰 PROMO SYSTEM (NEW FIX)
@app.route('/cart', methods=['GET', 'POST'])
def cart():
    if not session.get('logged_in'):
        return redirect('/')

    items = session.get('cart_items', [])

    subtotal = sum(item['price'] for item in items)

    discount = 0
    final_total = subtotal
    applied_code = None

    if request.method == 'POST':

        code = request.form.get('promo', '').strip().upper()

        if code == "FAMILY50":
            discount = round(subtotal * 0.50, 2)
            final_total = subtotal - discount
            applied_code = "FAMILY50"
            print(session.get('cart_items'))

    return render_template(
        'cart.html',
        items=items,
        subtotal=subtotal,
        discount=discount,
        total=final_total,
        applied_code=applied_code
    )
# =========================
# 📦 ORDER SYSTEM
# =========================

def ensure_feedback_table():
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS feedback (
            id INT AUTO_INCREMENT PRIMARY KEY,
            customer_name VARCHAR(100),
            mobile VARCHAR(20),
            rating INT,
            feedback TEXT,
            recommend VARCHAR(10),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    conn.commit()
    conn.close()
    
def ensure_order_status_column():
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("SHOW COLUMNS FROM orders LIKE 'status'")
    result = cursor.fetchone()

    if not result:
        cursor.execute("""
            ALTER TABLE orders
            ADD COLUMN status VARCHAR(50)
            DEFAULT 'Pending'
        """)
        conn.commit()

    conn.close()

@app.route('/order', methods=['POST'])
def order():

    ensure_order_status_column()

    conn = get_db_connection()
    cursor = conn.cursor()

    items = session.get('cart_items', [])
    customer_name = request.form['customer_name']
    mobile = request.form['mobile']
    address = request.form['address']
    landmark = request.form['landmark']

    total = 0
    item_names = []

    for item in items:
        total += item['price']
        item_names.append(item['name'])

    all_items = ", ".join(item_names)

    cursor.execute("""
        INSERT INTO orders
        (customer_name, item_name, price, mobile, address, landmark, status)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
    """, (
        customer_name,
        all_items,
        total,
        mobile,
        address,
        landmark,
        "Pending"
    ))

    conn.commit()

    # ✅ GET GENERATED ORDER ID
    order_id = cursor.lastrowid
    conn.close()

    session['order_id'] = order_id
    session['mobile'] = mobile
    session['total'] = total

    session.pop('cart_items', None)

    return render_template(
        'order.html',
        order_id=order_id,
        total=total,
        customer_name=customer_name,
        mobile=mobile,
        address=address,
        landmark=landmark,
        items=all_items
        
    )

@app.route('/confirm_payment', methods=['POST'])
def confirm_payment():

    payment = request.form.get('payment')

    if payment == "UPI":
        upi_id = request.form.get('upi_id')

    elif payment == "Card":
        card_number = request.form.get('card_number')
        bank = request.form.get('bank')

    # ✅ GET DATA FROM SESSION
    order_id = session.get('order_id')
    mobile = session.get('mobile')
    total = session.get('total')

    return render_template(
        "receipt.html",
        order_id=order_id,
        mobile=mobile,
        total=total,
        payment_status="success"
    )

# 🔐 ADMIN LOGIN
@app.route('/admin_login', methods=['GET', 'POST'])
def admin_login():

    if request.method == 'POST':

        username = request.form['username']
        password = request.form['password']

        if username == "admin" and password == "1234":
            session['admin'] = True
            return redirect('/admin')
        else:
            return "❌ Invalid Credentials"

    return render_template('admin_login.html')


# 🚪 LOGOUT
@app.route('/logout')
def logout():
    session.clear()
    return redirect('/')


# =========================
# 📊 ADMIN DASHBOARD
# =========================

@app.route('/admin')
@admin_required
def admin():

    ensure_order_status_column()

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM orders ORDER BY id DESC")
    orders = cursor.fetchall()

    total_orders = len(orders)
    total_revenue = sum(order[2] for order in orders) if orders else 0

    ensure_tickets_table()
    ensure_feedback_table()

    cursor.execute("SELECT * FROM tickets ORDER BY id DESC")
    tickets = cursor.fetchall()
    cursor.execute("""
    SELECT * FROM feedback
    ORDER BY id DESC
""")

    feedbacks = cursor.fetchall()

    conn.close()

    return render_template(
    'admin.html',
    orders=orders,
    total_orders=total_orders,
    total_revenue=total_revenue,
    tickets=tickets,
    feedbacks=feedbacks
)
    


# =========================
# ORDER STATUS ACTIONS
# =========================
@app.route('/delete/<int:id>')
@admin_required
def delete(id):

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("DELETE FROM orders WHERE id=%s", (id,))

    conn.commit()
    conn.close()

    return redirect('/admin')

@app.route('/accept/<int:id>')
@admin_required
def accept(id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE orders SET status=%s WHERE id=%s", ("Accepted", id))
    conn.commit()
    conn.close()
    return redirect('/admin')


@app.route('/deliver/<int:id>')
@admin_required
def deliver(id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE orders SET status=%s WHERE id=%s", ("Delivered", id))
    conn.commit()
    conn.close()
    return redirect('/admin')


@app.route('/reject/<int:id>')
@admin_required
def reject(id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE orders SET status=%s WHERE id=%s", ("Rejected", id))
    conn.commit()
    conn.close()
    return redirect('/admin')
@app.route('/remove_from_cart/<int:item_id>')
def remove_from_cart(item_id):

    cart_items = session.get('cart_items', [])

    if 0 <= item_id < len(cart_items):
        cart_items.pop(item_id)

    session['cart_items'] = cart_items
    session.modified = True

    return redirect('/cart')
@app.route('/login_inline', methods=['POST'])
def login_inline():

    import random

    contact = request.form.get('contact')

    otp = random.randint(1000, 9999)

    print("OTP:", otp)

    session['otp'] = str(otp)
    session['contact'] = contact
    session['otp_sent'] = True

    return redirect('/')

@app.route('/verify_inline', methods=['POST'])
def verify_inline():

    user_otp = request.form.get('otp')

    stored_otp = session.get('otp')

    if stored_otp and user_otp == stored_otp:

        session['logged_in'] = True

        session.pop('otp', None)

        return redirect('/')

    return "❌ Invalid OTP"
@app.route('/clear_session')
def clear_session():
    session.clear()
    return redirect('/')
@app.route('/feedback')
def feedback():
    return render_template('feedback.html')
@app.route('/submit_feedback', methods=['POST'])
def submit_feedback():

    ensure_feedback_table()

    customer_name = request.form['customer_name']
    mobile = request.form['mobile']
    rating = request.form['rating']
    feedback_text = request.form['feedback']
    recommend = request.form.get('recommend')

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
    INSERT INTO feedback
    (customer_name, mobile, rating, feedback, recommend)
    VALUES (%s, %s, %s, %s, %s)
""", (
    customer_name,
    mobile,
    rating,
    feedback_text,
    recommend
))

    conn.commit()
    conn.close()

    return redirect('/feedback')
# ▶️ RUN APP
if __name__ == '__main__':
    app.run(debug=True)