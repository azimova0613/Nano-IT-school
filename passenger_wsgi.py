"""aHost / cPanel (Passenger) uchun kirish fayli. Startup file: passenger_wsgi.py, Entry point: application"""
import os
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

# Server uchun xavfsiz sozlamalar
os.environ.setdefault("NANO_DEMO", "0")          # namunaviy o'quvchilar qo'shilmasin
os.environ.setdefault("NANO_REQUIRE_PIN", "1")   # PIN o'rnatilmaguncha panel yopiq
os.environ.setdefault("NANO_HTTPS", "1")         # cookie faqat HTTPS orqali
os.environ.setdefault("NANO_DEBUG", "0")

from app import app as application  # noqa: E402
