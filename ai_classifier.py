# ai_classifier.py
import json
import openai
import config

# ---------- allowed departments (copy-pasted from the <option> labels) ----------
VALID_DEPTS = {
    "Candy", "Chai cup", "Chat /Samosa", "Customer Tab", "Drinks", "Frozen",
    "Grocery", "Misc.", "Non food", "Pinless Recharge", "Produce",
    "Ready to eat foods", "Rice", "Rice 40lb", "Service Fees", "Snacks",
    "Sweets", "Tandoori Naan", "Tobaco"          # note single “c”
}

# ---------- OpenAI client ----------
try:
    client = openai.OpenAI(api_key=config.OPENAI_API_KEY)
except Exception as e:
    print(f"Error initializing OpenAI client: {e}")
    client = None

# ---------- helper: build the system prompt ----------
_DEPT_LIST_STR = "', '".join(sorted(VALID_DEPTS))
SYSTEM_PROMPT = f"""
You are an expert grocery-store inventory assistant.
Given a product name, return **only** this JSON schema:

{{
  "Titlecase": "<title-cased product name>",
  "EBT": "<EBT-Eligible | Non-Eligible>",
  "Department": "<one of: '{_DEPT_LIST_STR}'>"
}}

• The value of "Department" **must** match one item in that list *exactly*.
• Output only a valid JSON object, nothing else (no markdown, no prose).
"""

# ---------- main function ----------
def classify_product(product_name: str) -> dict | None:
    """
    Ask OpenAI to classify a product; return dict or None on error/invalid dept.
    """
    if not client:
        print("OpenAI client is not available.")
        return None

    try:
        response = client.chat.completions.create(
            model="gpt-4o",
            response_format={"type": "json_object"},
            temperature=0,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": f"Product: {product_name}"}
            ],
        )
        data = json.loads(response.choices[0].message.content)

        # -------- strict validation ----------
        dept = data.get("Department", "").strip()
        if dept not in VALID_DEPTS:
            print(f"[AI] Invalid dept '{dept}' for '{product_name}'. Skipping.")
            return None

        return data

    except openai.APIError as e:
        print(f"OpenAI API error: {e}")
    except Exception as e:
        print(f"Unexpected classification error: {e}")

    return None
