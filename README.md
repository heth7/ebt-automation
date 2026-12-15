# AI-Powered Inventory Compliance Bot

A Python + Selenium bot that logs into a retail merchant portal, pages through a store's
~7,900-item pricebook, and uses GPT-4o to standardize each product's name and classify
its SNAP/EBT eligibility, then writes both changes back to the portal. It cut the time
needed to audit the pricebook by about 10× compared with editing items by hand.

![Python](https://img.shields.io/badge/Python-3.10%2B-blue)
![Selenium](https://img.shields.io/badge/Selenium-WebDriver-green)
![OpenAI](https://img.shields.io/badge/OpenAI-GPT--4o-black)

---

## What it does

For every item in the store pricebook, the bot:

1. Opens the item's edit modal in the merchant portal.
2. Reads the current product name.
3. Sends the name to GPT-4o, which returns a cleaned-up Title Case name and an EBT
   eligibility label (`EBT-Eligible` or `Non-Eligible`).
4. Updates the name field, sets the EBT eligibility flag (Yes/No), and saves.
5. Moves to the next item, then to the next page, until the whole pricebook is done.

The AI's eligibility classifications are about **80% accurate**. Use the
bot to speed up an audit, and have a person review its results.

## Highlights

- **LLM classification with deterministic output.** GPT-4o is called through the OpenAI API
  in JSON mode (`response_format={"type": "json_object"}`) at `temperature=0`, so responses
  parse reliably and are as repeatable as the model allows.
- **Fault-tolerant browser automation** built for a dynamic, Angular-driven portal:
  - **Pagination retries.** The "Next" click is retried up to 3 times, falling back to a
    JavaScript click and re-scrolling when the click is intercepted.
  - **Page-change detection.** After clicking "Next", the bot compares the first table row
    before and after the click (30-second timeout), so a stalled or failed page load is never mistaken for a new page.
  - **Four fallback strategies for dynamic modals.** Opening an item tries the edit button,
    then the row, then the first cell, then a specific numeric cell. Closing a modal tries
    the Cancel button, the Escape key, hiding the modal, and removing the backdrop.
  - **Human-in-the-loop reCAPTCHA handling.** When a reCAPTCHA iframe appears, the bot
    pauses and waits for a person to solve it in the browser before it continues.
  - **Resume from any page.** Pass a starting page number to pick up a long run where it
    left off.

## Architecture

```
┌──────────────────────┐        product name         ┌──────────────────────┐
│    ebt_autobot.py    │ ──────────────────────────▶ │   ai_classifier.py   │
│  Selenium controller │                             │   OpenAI GPT-4o      │
│                      │ ◀────────────────────────── │   (JSON mode, T=0)   │
│  login → pricebook → │  {"Titlecase": ..., "EBT"}  └──────────────────────┘
│  per-item edit/save  │
│  → paginate          │
└──────────┬───────────┘
           │ reads credentials, driver path, timeouts
           ▼
      config.py  (gitignored; copy from config.example.py)
```

| File | Role |
| --- | --- |
| `ebt_autobot.py` | Browser automation: Chrome/Selenium setup, login, navigating to the pricebook, resuming from a page, opening and closing item modals, editing name and EBT fields, saving, pagination, overlay cleanup, and reCAPTCHA detection. |
| `ai_classifier.py` | AI layer: `classify_product(name)` sends a strict JSON-only system prompt to GPT-4o and returns `{"Titlecase": str, "EBT": "EBT-Eligible" \| "Non-Eligible"}`, or `None` on error. When it returns `None`, the bot skips that item. |
| `config.example.py` | Template for the local `config.py`: portal credentials, OpenAI key, ChromeDriver path, and timeouts. |

## Setup

**Requirements:** Python 3.10+, Google Chrome, and a matching
[ChromeDriver](https://developer.chrome.com/docs/chromedriver/downloads).

```bash
git clone https://github.com/heth7/ebt-automation.git
cd ebt-automation

python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt

cp config.example.py config.py  # then edit config.py
```

In `config.py`, set:

| Setting | Description |
| --- | --- |
| `NRS_USER` / `NRS_PASS` | Your merchant portal login |
| `OPENAI_API_KEY` | Your OpenAI API key |
| `CHROME_DRIVER_PATH` | Absolute path to the ChromeDriver binary |
| `PAGE_LOAD_TIMEOUT` / `ELEMENT_TIMEOUT` | Selenium wait times in seconds |

The template reads each secret from an environment variable first, so you can keep
secrets out of the file entirely:

```bash
export OPENAI_API_KEY="sk-..."
export NRS_USER="..."
export NRS_PASS="..."
```

`config.py` and `.env` are gitignored. Never commit real credentials.

## Usage

```bash
python ebt_autobot.py           # start from page 1 (or enter a page when prompted)
python ebt_autobot.py 300       # resume from page 300
python ebt_autobot.py --help    # show usage
```

The browser opens maximized so you can watch the run. Progress is logged per item and per
page. If a reCAPTCHA appears, solve it in the browser window and press **Enter** in the
terminal to continue.

## Responsible use

- The bot was built to automate a tedious audit on the **owner's own store account**. Run it
  only against accounts you are authorized to manage, and follow the portal's terms of
  service.
- It does **not** bypass CAPTCHAs. When one appears, it stops and waits for a person to solve it.
- EBT eligibility decisions have compliance consequences, and the classifier is not perfect
  (about 80% accurate). Review its changes before you rely on them.

## Tech stack

Python · Selenium WebDriver · OpenAI API (GPT-4o, JSON mode) · ChromeDriver
