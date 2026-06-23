"""Convenience runner for the Flask dashboard."""
import sys
import os
sys.path.insert(0, os.path.dirname(__file__))
from dashboard.app import app
from dotenv import load_dotenv
load_dotenv()
port = int(os.getenv("DASHBOARD_PORT", 5000))
debug = os.getenv("FLASK_DEBUG", "false").lower() == "true"
print(f"[DASHBOARD] Starting on http://0.0.0.0:{port}")
app.run(host="0.0.0.0", port=port, debug=debug)
