from flask import Flask, render_template, redirect, url_for, request, session, jsonify, flash
import sqlite3
import os
import hashlib
import secrets
from datetime import datetime, timedelta
from functools import wraps
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(__file__), '..', '.env'))

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET", secrets.token_hex(32))

DB_PATH = os.path.join(os.path.dirname(__file__), '..', 'data', 'pandastore.db')
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "admin")
ADMIN_USERNAME = os.getenv("ADMIN_USERNAME", "admin")


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'logged_in' not in session:
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated


@app.route('/')
def index():
    if 'logged_in' in session:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username', '')
        password = request.form.get('password', '')
        if username == ADMIN_USERNAME and password == ADMIN_PASSWORD:
            session['logged_in'] = True
            session['username'] = username
            return redirect(url_for('dashboard'))
        flash('Invalid credentials.', 'error')
    return render_template('login.html')


@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))


@app.route('/dashboard')
@login_required
def dashboard():
    db = get_db()
    stats = {
        'total_users': db.execute("SELECT COUNT(*) FROM users").fetchone()[0],
        'total_orders': db.execute("SELECT COUNT(*) FROM orders").fetchone()[0],
        'total_revenue': db.execute("SELECT COALESCE(SUM(total_price),0) FROM orders WHERE status='completed'").fetchone()[0],
        'open_tickets': db.execute("SELECT COUNT(*) FROM tickets WHERE status='open'").fetchone()[0],
        'active_items': db.execute("SELECT COUNT(*) FROM items WHERE is_active=1").fetchone()[0],
        'pending_orders': db.execute("SELECT COUNT(*) FROM orders WHERE status='pending'").fetchone()[0],
    }
    recent_orders = db.execute(
        """SELECT o.order_code, u.username, i.name, o.total_price, o.status, o.created_at
           FROM orders o
           LEFT JOIN users u ON o.buyer_discord_id=u.discord_id
           LEFT JOIN items i ON o.item_id=i.id
           ORDER BY o.created_at DESC LIMIT 8"""
    ).fetchall()
    recent_users = db.execute(
        "SELECT username, discord_id, balance, total_orders, registered_at FROM users ORDER BY registered_at DESC LIMIT 8"
    ).fetchall()
    db.close()
    return render_template('dashboard.html', stats=stats, recent_orders=recent_orders, recent_users=recent_users)


@app.route('/orders')
@login_required
def orders():
    db = get_db()
    status_filter = request.args.get('status', '')
    search = request.args.get('search', '')
    query = """SELECT o.order_code, u.username, i.name, o.quantity, o.total_price, o.status, o.payment_method, o.created_at, o.id
               FROM orders o
               LEFT JOIN users u ON o.buyer_discord_id=u.discord_id
               LEFT JOIN items i ON o.item_id=i.id
               WHERE 1=1"""
    params = []
    if status_filter:
        query += " AND o.status=?"
        params.append(status_filter)
    if search:
        query += " AND (o.order_code LIKE ? OR u.username LIKE ? OR i.name LIKE ?)"
        params.extend([f"%{search}%", f"%{search}%", f"%{search}%"])
    query += " ORDER BY o.created_at DESC LIMIT 100"
    orders_list = db.execute(query, params).fetchall()
    db.close()
    return render_template('orders.html', orders=orders_list, status_filter=status_filter, search=search)


@app.route('/orders/<order_code>/update', methods=['POST'])
@login_required
def update_order(order_code):
    new_status = request.form.get('status')
    valid = ['pending', 'processing', 'completed', 'cancelled']
    if new_status not in valid:
        flash('Invalid status.', 'error')
        return redirect(url_for('orders'))
    db = get_db()
    db.execute("UPDATE orders SET status=? WHERE order_code=?", (new_status, order_code))
    db.commit()
    db.close()
    flash(f'Order {order_code} updated to {new_status}.', 'success')
    return redirect(url_for('orders'))


@app.route('/users')
@login_required
def users():
    db = get_db()
    search = request.args.get('search', '')
    query = "SELECT discord_id, username, balance, total_spent, total_orders, reputation, registered_at, is_banned FROM users WHERE 1=1"
    params = []
    if search:
        query += " AND (username LIKE ? OR discord_id LIKE ?)"
        params.extend([f"%{search}%", f"%{search}%"])
    query += " ORDER BY registered_at DESC LIMIT 100"
    users_list = db.execute(query, params).fetchall()
    db.close()
    return render_template('users.html', users=users_list, search=search)


@app.route('/users/<discord_id>/edit', methods=['POST'])
@login_required
def edit_user(discord_id):
    balance = request.form.get('balance', type=float)
    is_banned = 1 if request.form.get('is_banned') == 'on' else 0
    db = get_db()
    if balance is not None:
        db.execute("UPDATE users SET balance=?, is_banned=? WHERE discord_id=?", (balance, is_banned, discord_id))
    else:
        db.execute("UPDATE users SET is_banned=? WHERE discord_id=?", (is_banned, discord_id))
    db.commit()
    db.close()
    flash('User updated.', 'success')
    return redirect(url_for('users'))


@app.route('/items')
@login_required
def items():
    db = get_db()
    items_list = db.execute("SELECT * FROM items ORDER BY category, name").fetchall()
    db.close()
    return render_template('items.html', items=items_list)


@app.route('/items/add', methods=['POST'])
@login_required
def add_item():
    name = request.form.get('name')
    description = request.form.get('description', '')
    price = request.form.get('price', type=float)
    stock = request.form.get('stock', type=int, default=0)
    category = request.form.get('category', 'General')
    image_url = request.form.get('image_url', '')

    if not name or price is None:
        flash('Name and price are required.', 'error')
        return redirect(url_for('items'))

    db = get_db()
    db.execute(
        "INSERT INTO items (name, description, price, stock, category, image_url) VALUES (?,?,?,?,?,?)",
        (name, description, price, stock, category, image_url)
    )
    db.commit()
    db.close()
    flash(f'Item "{name}" added.', 'success')
    return redirect(url_for('items'))


@app.route('/items/<int:item_id>/edit', methods=['POST'])
@login_required
def edit_item(item_id):
    name = request.form.get('name')
    price = request.form.get('price', type=float)
    stock = request.form.get('stock', type=int)
    is_active = 1 if request.form.get('is_active') == 'on' else 0
    db = get_db()
    db.execute("UPDATE items SET name=?, price=?, stock=?, is_active=? WHERE id=?",
               (name, price, stock, is_active, item_id))
    db.commit()
    db.close()
    flash('Item updated.', 'success')
    return redirect(url_for('items'))


@app.route('/tickets')
@login_required
def tickets():
    db = get_db()
    status_filter = request.args.get('status', 'open')
    tickets_list = db.execute(
        "SELECT t.*, u.username FROM tickets t LEFT JOIN users u ON t.discord_id=u.discord_id WHERE t.status=? ORDER BY t.created_at DESC LIMIT 50",
        (status_filter,)
    ).fetchall()
    db.close()
    return render_template('tickets.html', tickets=tickets_list, status_filter=status_filter)


@app.route('/reviews')
@login_required
def reviews():
    db = get_db()
    reviews_list = db.execute(
        """SELECT r.*, u.username, o.order_code FROM reviews r
           LEFT JOIN users u ON r.discord_id=u.discord_id
           LEFT JOIN orders o ON r.order_id=o.id
           ORDER BY r.created_at DESC LIMIT 100"""
    ).fetchall()
    db.close()
    return render_template('reviews.html', reviews=reviews_list)


@app.route('/wallet')
@login_required
def wallet():
    db = get_db()
    search = request.args.get('search', '')
    query = """SELECT wt.*, u.username FROM wallet_transactions wt
               LEFT JOIN users u ON wt.discord_id=u.discord_id WHERE 1=1"""
    params = []
    if search:
        query += " AND (u.username LIKE ? OR wt.type LIKE ?)"
        params.extend([f"%{search}%", f"%{search}%"])
    query += " ORDER BY wt.created_at DESC LIMIT 100"
    txns = db.execute(query, params).fetchall()
    db.close()
    return render_template('wallet.html', transactions=txns, search=search)


@app.route('/api/stats')
@login_required
def api_stats():
    db = get_db()
    data = {
        'users': db.execute("SELECT COUNT(*) FROM users").fetchone()[0],
        'orders': db.execute("SELECT COUNT(*) FROM orders").fetchone()[0],
        'revenue': db.execute("SELECT COALESCE(SUM(total_price),0) FROM orders WHERE status='completed'").fetchone()[0],
        'tickets': db.execute("SELECT COUNT(*) FROM tickets WHERE status='open'").fetchone()[0],
    }
    db.close()
    return jsonify(data)


@app.route('/api/orders/chart')
@login_required
def api_orders_chart():
    db = get_db()
    rows = db.execute(
        "SELECT DATE(created_at) as day, COUNT(*) as cnt FROM orders WHERE created_at >= DATE('now', '-30 days') GROUP BY day ORDER BY day"
    ).fetchall()
    db.close()
    return jsonify({'labels': [r[0] for r in rows], 'data': [r[1] for r in rows]})


if __name__ == '__main__':
    port = int(os.getenv("DASHBOARD_PORT", 5000))
    debug = os.getenv("FLASK_DEBUG", "false").lower() == "true"
    app.run(host='0.0.0.0', port=port, debug=debug)
