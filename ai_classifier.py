# ai_classifier.py

import openai
import json
import config # Import configurations

# Initialize the OpenAI client with the API key from the config file
# This uses the modern (v1.0+) OpenAI library syntax
try:
    client = openai.OpenAI(api_key=config.OPENAI_API_KEY)
except Exception as e:
    print(f"Error initializing OpenAI client: {e}")
    client = None

def classify_product(product_name: str) -> dict | None:
    """
    Classifies a product using the OpenAI API.

    Args:
        product_name: The name of the product to classify.

    Returns:
        A dictionary with the classification result or None if an error occurs.
    """
    if not client:
        print("OpenAI client is not available.")
        return None

    system_prompt = """
    You are an expert grocery store inventory assistant.
    Given a product name, return a JSON object with three keys:
    - "Titlecase": The product name, correctly title-cased.
    - "EBT": The EBT eligibility, which must be either "EBT-Eligible" or "Non-Eligible".
    - "Department": The product's department, which must be one of the following strings:
      'Candy', 'Chai cup', 'Chat /Samosa', 'Customer Tab', 'Drinks', 'Frozen', 'Grocery',
      'Misc.', 'Non food', 'Pinless Recharge', 'Produce', 'Ready to eat foods', 'Rice',
      'Rice 40lb', 'Service Fees', 'Snacks', 'Sweets', 'Tandoori Naan', 'Tobacco'.
    Your output must be a valid JSON object and nothing else.
    """

    try:
        response = client.chat.completions.create(
            model="gpt-4o",
            # This critical setting forces the model to output valid JSON
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": f"Product: {product_name}"}
            ],
            temperature=0
        )
        # The response is now a JSON object, so we can parse it directly
        reply_content = response.choices[0].message.content
        return json.loads(reply_content)

    except openai.APIError as e:
        print(f"An OpenAI API error occurred: {e}")
        return None
    except Exception as e:
        print(f"An unexpected error occurred during AI classification: {e}")
        return None
