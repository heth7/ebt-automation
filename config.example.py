# config.example.py
# Copy this file to config.py and fill in your own values:
#     cp config.example.py config.py
# config.py is listed in .gitignore and must never be committed.
import os

# ---------- Merchant portal credentials ----------
NRS_USER = os.environ.get("NRS_USER", "your-merchant-username")
NRS_PASS = os.environ.get("NRS_PASS", "your-merchant-password")

# ---------- OpenAI ----------
# Prefer setting the OPENAI_API_KEY environment variable instead of hardcoding it.
OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY", "sk-your-openai-api-key")

# ---------- Selenium ----------
# Absolute path to the ChromeDriver binary matching your installed Chrome version.
CHROME_DRIVER_PATH = os.environ.get("CHROME_DRIVER_PATH", "/path/to/chromedriver")

# Timeouts (seconds)
PAGE_LOAD_TIMEOUT = 30   # waits for page-level elements (login, pricebook table)
ELEMENT_TIMEOUT = 10     # waits for individual elements (edit modal, buttons)
