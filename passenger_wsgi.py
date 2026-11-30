"""Entry point for cPanel "Setup Python App" (Phusion Passenger).

cPanel settings: Application startup file = passenger_wsgi.py, Application Entry point = application.
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.prod")

from config.wsgi import application  # noqa: E402,F401
