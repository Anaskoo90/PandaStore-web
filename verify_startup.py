"""
PandaStore Startup Verification Script
Run this before starting the bot to check configuration and DB integrity.
"""
import os
import sqlite3
import sys
from pathlib import Path

print("=" * 50)
print("  PandaStore - Startup Verification")
print("=" * 50)

errors = []
warnings = []

# Check .env
if not Path('.env').exists():
    errors.append(".env file not found. Copy .env.example to .env and fill in values.")
else:
    from dotenv import load_dotenv
    load_dotenv()
    token = os.getenv("DISCORD_TOKEN")
    if not token or token == "your_discord_bot_token_here":
        errors.append("DISCORD_TOKEN is not set in .env")
    else:
        print(f"[OK] DISCORD_TOKEN: set ({token[:20]}...)")

    admin_pass = os.getenv("ADMIN_PASSWORD", "")
    if admin_pass in ("change_me_now", "", "admin"):
        warnings.append("ADMIN_PASSWORD is weak or default. Change it in .env!")
    else:
        print("[OK] ADMIN_PASSWORD: set")

# Check data dir
Path("data").mkdir(exist_ok=True)
print("[OK] data/ directory exists")

# Check DB tables
db_path = "data/pandastore.db"
if Path(db_path).exists():
    conn = sqlite3.connect(db_path)
    tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
    required = ["users","items","orders","tickets","reviews","wallet_transactions","inventory","verification","eldorado_config","guild_config","panel_sessions"]
    for t in required:
        if t in tables:
            print(f"[OK] Table: {t}")
        else:
            warnings.append(f"Table '{t}' not found — will be created on first run.")
    conn.close()
else:
    print("[INFO] Database does not exist yet — will be created on first run.")

# Check cogs
cog_files = ["orders","tickets","reviews","wallet","inventory","verification","eldorado","setup"]
for cog in cog_files:
    path = Path(f"cogs/{cog}.py")
    if path.exists():
        print(f"[OK] Cog: {cog}.py")
    else:
        errors.append(f"Missing cog: cogs/{cog}.py")

# Check dashboard
if Path("dashboard/app.py").exists():
    print("[OK] Dashboard: app.py")
else:
    errors.append("Missing: dashboard/app.py")

print()
if warnings:
    print("WARNINGS:")
    for w in warnings:
        print(f"  ⚠️  {w}")

if errors:
    print("\nERRORS (must fix before running):")
    for e in errors:
        print(f"  ❌ {e}")
    sys.exit(1)
else:
    print("✅ All checks passed! You can now run:")
    print("   python bot.py          (Discord bot)")
    print("   python dashboard/app.py (Web dashboard)")
    print()
