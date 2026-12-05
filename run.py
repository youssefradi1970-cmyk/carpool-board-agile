"""Start the app:  python run.py   then open http://127.0.0.1:5000"""
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, "src"))

from carpool import create_app  # noqa: E402
from carpool.db import connect  # noqa: E402
from carpool.seed import seed_demo  # noqa: E402

app = create_app()


def load_demo_data():
    """On the first run, add demo users and rides (set CARPOOL_DEMO=0 to skip)."""
    if os.environ.get("CARPOOL_DEMO", "1") == "0":
        return
    conn = connect(app.config["DATABASE"])
    try:
        if seed_demo(conn):
            print("Demo data created. See README for the demo logins.")
    finally:
        conn.close()


if __name__ == "__main__":
    load_demo_data()
    app.run(debug=True)
