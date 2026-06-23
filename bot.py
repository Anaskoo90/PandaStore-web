import discord
from discord.ext import commands
import asyncio
import aiosqlite
import os
from dotenv import load_dotenv
from pathlib import Path

load_dotenv()

intents = discord.Intents.default()
intents.message_content = True
intents.members = True
intents.guilds = True

bot = commands.Bot(command_prefix="!", intents=intents)

DB_PATH = "data/pandastore.db"

COGS = [
    "cogs.orders",
    "cogs.tickets",
    "cogs.reviews",
    "cogs.wallet",
    "cogs.inventory",
    "cogs.verification",
    "cogs.eldorado",
    "cogs.setup",
]


async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.executescript("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                discord_id TEXT UNIQUE NOT NULL,
                username TEXT NOT NULL,
                balance REAL DEFAULT 0.0,
                total_spent REAL DEFAULT 0.0,
                total_orders INTEGER DEFAULT 0,
                reputation INTEGER DEFAULT 0,
                registered_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                is_banned INTEGER DEFAULT 0,
                notes TEXT DEFAULT ''
            );

            CREATE TABLE IF NOT EXISTS items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                description TEXT DEFAULT '',
                price REAL NOT NULL,
                stock INTEGER DEFAULT 0,
                category TEXT DEFAULT 'General',
                image_url TEXT DEFAULT '',
                is_active INTEGER DEFAULT 1,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_code TEXT UNIQUE NOT NULL,
                buyer_discord_id TEXT NOT NULL,
                item_id INTEGER NOT NULL,
                quantity INTEGER DEFAULT 1,
                total_price REAL NOT NULL,
                status TEXT DEFAULT 'pending',
                payment_method TEXT DEFAULT 'wallet',
                eldorado_order_id TEXT DEFAULT '',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                completed_at TIMESTAMP DEFAULT NULL,
                notes TEXT DEFAULT '',
                FOREIGN KEY (item_id) REFERENCES items(id)
            );

            CREATE TABLE IF NOT EXISTS tickets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ticket_code TEXT UNIQUE NOT NULL,
                discord_id TEXT NOT NULL,
                channel_id TEXT NOT NULL,
                subject TEXT DEFAULT '',
                status TEXT DEFAULT 'open',
                priority TEXT DEFAULT 'normal',
                assigned_to TEXT DEFAULT '',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                closed_at TIMESTAMP DEFAULT NULL,
                order_id INTEGER DEFAULT NULL,
                FOREIGN KEY (order_id) REFERENCES orders(id)
            );

            CREATE TABLE IF NOT EXISTS reviews (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                discord_id TEXT NOT NULL,
                order_id INTEGER NOT NULL,
                rating INTEGER NOT NULL CHECK(rating BETWEEN 1 AND 5),
                comment TEXT DEFAULT '',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (order_id) REFERENCES orders(id)
            );

            CREATE TABLE IF NOT EXISTS wallet_transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                discord_id TEXT NOT NULL,
                amount REAL NOT NULL,
                type TEXT NOT NULL,
                description TEXT DEFAULT '',
                reference TEXT DEFAULT '',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS inventory (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                item_id INTEGER NOT NULL,
                serial_key TEXT NOT NULL,
                is_used INTEGER DEFAULT 0,
                assigned_order_id INTEGER DEFAULT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (item_id) REFERENCES items(id)
            );

            CREATE TABLE IF NOT EXISTS verification (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                discord_id TEXT UNIQUE NOT NULL,
                verified INTEGER DEFAULT 0,
                verification_code TEXT DEFAULT '',
                verified_at TIMESTAMP DEFAULT NULL,
                ip_address TEXT DEFAULT ''
            );

            CREATE TABLE IF NOT EXISTS eldorado_config (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                api_key TEXT DEFAULT '',
                api_secret TEXT DEFAULT '',
                seller_id TEXT DEFAULT '',
                webhook_secret TEXT DEFAULT '',
                is_active INTEGER DEFAULT 0,
                last_sync TIMESTAMP DEFAULT NULL
            );

            CREATE TABLE IF NOT EXISTS guild_config (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                guild_id TEXT UNIQUE NOT NULL,
                orders_channel_id TEXT DEFAULT '',
                tickets_category_id TEXT DEFAULT '',
                reviews_channel_id TEXT DEFAULT '',
                log_channel_id TEXT DEFAULT '',
                admin_role_id TEXT DEFAULT '',
                support_role_id TEXT DEFAULT '',
                verified_role_id TEXT DEFAULT '',
                customer_role_id TEXT DEFAULT '',
                welcome_channel_id TEXT DEFAULT '',
                shop_channel_id TEXT DEFAULT ''
            );

            CREATE TABLE IF NOT EXISTS panel_sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                token TEXT UNIQUE NOT NULL,
                discord_id TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                expires_at TIMESTAMP NOT NULL
            );
        """)
        await db.commit()
    print("[DB] Database initialized successfully.")


@bot.event
async def on_ready():
    print(f"[BOT] Logged in as {bot.user} ({bot.user.id})")
    try:
        synced = await bot.tree.sync()
        print(f"[BOT] Synced {len(synced)} slash commands.")
    except Exception as e:
        print(f"[BOT] Sync error: {e}")


async def main():
    Path("data").mkdir(exist_ok=True)
    await init_db()

    async with bot:
        for cog in COGS:
            try:
                await bot.load_extension(cog)
                print(f"[COG] Loaded: {cog}")
            except Exception as e:
                print(f"[COG] Failed to load {cog}: {e}")

        token = os.getenv("DISCORD_TOKEN")
        if not token:
            raise ValueError("DISCORD_TOKEN not set in .env")
        await bot.start(token)


if __name__ == "__main__":
    asyncio.run(main())
