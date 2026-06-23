# 🐼 PandaStore — ARC Raiders Discord Marketplace Bot

A full-featured Discord marketplace bot and Flask web dashboard for ARC Raiders item trading.

## Features
- 🛒 **Orders System** — Buy, track, complete, cancel orders
- 🎫 **Tickets System** — Support tickets with category channels
- ⭐ **Reviews System** — 1-5 star reviews with public feed
- 💰 **Wallet System** — Balance, deposits, transfers, history
- 🔫 **Inventory System** — Shop items with stock management
- 👤 **Verification/Registration** — User profiles and role assignment
- 🔌 **Eldorado.gg Integration** — Auto order sync with HMAC signing
- ⚙️ **Setup System** — Per-server channel/role configuration
- 📊 **Flask Dashboard** — Full admin panel with dark ARC Raiders theme

## Setup

### 1. Install dependencies
```bash
pip install -r requirements.txt
```

### 2. Configure environment
```bash
cp .env.example .env
# Edit .env with your values
```

### 3. Verify setup
```bash
python verify_startup.py
```

### 4. Run the bot
```bash
python bot.py
```

### 5. Run the dashboard (separate terminal)
```bash
python run_dashboard.py
```

## Discord Bot Commands

### Orders
- `/order buy <item_id> [quantity]` — Purchase an item
- `/order status <order_code>` — Check order status
- `/order list` — View your orders
- `/order complete <order_code>` — [Admin] Mark complete
- `/order cancel <order_code>` — [Admin] Cancel + refund

### Wallet
- `/wallet balance` — Check balance
- `/wallet add <user> <amount>` — [Admin] Add funds
- `/wallet remove <user> <amount>` — [Admin] Remove funds
- `/wallet transfer <user> <amount>` — Transfer to user
- `/wallet history` — View transactions

### Items (Shop)
- `/item list` — List all items
- `/item info <id>` — Item details
- `/item add <name> <price>` — [Admin] Add item
- `/item edit <id>` — [Admin] Edit item
- `/item restock <id> <amount>` — [Admin] Add stock
- `/item delete <id>` — [Admin] Deactivate item

### Tickets
- `/ticket panel` — [Admin] Send ticket panel
- `/ticket list` — [Admin] List open tickets
- `/ticket close` — Close current ticket

### Reviews
- `/review add <order_code>` — Leave a review
- `/review list` — View reviews
- `/review stats` — Rating statistics

### User
- `/register` — Register your account
- `/profile` — View your profile
- `/verify` — [Admin] Send registration panel
- `/ban <user>` — [Admin] Ban user
- `/unban <user>` — [Admin] Unban user

### Eldorado.gg
- `/eldorado setup <api_key> <api_secret> <seller_id>` — [Admin] Configure
- `/eldorado status` — Check integration status
- `/eldorado sync` — [Admin] Manual sync
- `/eldorado disable` — [Admin] Disable integration

### Server Setup
- `/setup init` — Initialize server
- `/setup channel` — Configure channels
- `/setup roles` — Configure roles
- `/setup view` — View current config

## Dashboard
Access at `http://localhost:5000` (default)
Login with `ADMIN_USERNAME` / `ADMIN_PASSWORD` from `.env`

## Project Structure
```
PandaStore/
├── bot.py                    # Main bot entry point
├── run_dashboard.py          # Dashboard runner
├── verify_startup.py         # Pre-launch checks
├── requirements.txt
├── .env.example
├── README.md
├── data/
│   └── pandastore.db         # SQLite database (auto-created)
├── cogs/
│   ├── orders.py
│   ├── tickets.py
│   ├── reviews.py
│   ├── wallet.py
│   ├── inventory.py
│   ├── verification.py
│   ├── eldorado.py
│   └── setup.py
└── dashboard/
    ├── app.py                # Flask application
    ├── templates/
    │   ├── base.html
    │   ├── login.html
    │   ├── dashboard.html
    │   ├── orders.html
    │   ├── users.html
    │   ├── items.html
    │   ├── tickets.html
    │   ├── reviews.html
    │   └── wallet.html
    └── static/
        ├── css/style.css
        └── js/main.js
```
