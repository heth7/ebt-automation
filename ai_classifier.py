# ai_classifier.py
import json
import openai
import config

# ---------- OpenAI client ----------
try:
    client = openai.OpenAI(api_key=config.OPENAI_API_KEY)
except Exception as e:
    print(f"Error initializing OpenAI client: {e}")
    client = None

# ---------- system prompt (no Department key) ----------
SYSTEM_PROMPT = """
You are an expert grocery-store inventory assistant.
Given a product name, output *only* this JSON object:

{
  "Titlecase": "<product name in correct Title Case>",
  "EBT": "<EBT-Eligible | Non-Eligible>"
}

• The value of "EBT" must be either "EBT-Eligible" or "Non-Eligible".
• Return a valid JSON object and nothing else (no markdown, no extra text).
"""

# ---------- main function ----------
def classify_product(product_name: str) -> dict | None:
    """
    Classify a product (Titlecase + EBT). Returns dict or None on error.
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
        return json.loads(response.choices[0].message.content)

    except openai.APIError as e:
        print(f"OpenAI API error: {e}")
    except Exception as e:
        print(f"Unexpected classification error: {e}")

    return None
