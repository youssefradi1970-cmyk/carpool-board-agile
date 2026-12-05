import os
import sys
from datetime import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from carpool import db  # noqa: E402


def before_scenario(context, scenario):
    context.db = db.connect(":memory:")
    db.init_schema(context.db)
    context.now = datetime(2030, 1, 1, 7, 0)
    context.users = {}
    context.ride_id = None
    context.bookings = {}
    context.error = None


def after_scenario(context, scenario):
    context.db.close()
