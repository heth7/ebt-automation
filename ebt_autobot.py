# ebt_autobot.py

import time
import ai_classifier
import config  # Import configurations

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import NoSuchElementException, TimeoutException
from selenium.webdriver.support.select import Select  # Added import for dropdowns

# --- SETUP SELENIUM BROWSER ---
options = Options()
options.add_argument("--start-maximized")
driver = webdriver.Chrome(service=Service(config.CHROME_DRIVER_PATH), options=options)
# Create a WebDriverWait instance to be reused
wait = WebDriverWait(driver, config.PAGE_LOAD_TIMEOUT)
element_wait = WebDriverWait(driver, config.ELEMENT_TIMEOUT)


def login():
    """Logs into the NRS Plus website."""
    print("Attempting to log in...")
    driver.get("https://mystore.nrsplus.com/merchant/")

    try:
        # Wait for login field to be present and then send keys
        wait.until(EC.presence_of_element_located((By.XPATH, "//input[@placeholder='Login']"))).send_keys(config.NRS_USER)
        
        # Find password field and send keys
        driver.find_element(By.XPATH, "//input[@placeholder='Password']").send_keys(config.NRS_PASS)
        
        # --- THE FINAL FIX ---
        # 1. Locate the button using its class and text. This is more reliable.
        # 2. Wait for it to be VISIBLE, not clickable.
        # 3. Use a direct JavaScript click.
        print("Credentials entered. Locating Sign In button...")
        sign_in_button_xpath = "//button[contains(@class, 'btn-primary') and normalize-space()='Sign In']"
        
        sign_in_button = wait.until(
            EC.visibility_of_element_located((By.XPATH, sign_in_button_xpath))
        )
        
        print("Button located. Performing JavaScript click...")
        driver.execute_script("arguments[0].click();", sign_in_button)
        
        # Wait for a specific element on the dashboard to confirm successful login
        wait.until(EC.presence_of_element_located((By.XPATH, "//h1[text()='Pricebook']")))
        print("Login successful.")
        
    except TimeoutException:
        print("\n--- LOGIN FAILED ---")
        print("The script timed out waiting for a page element. Please check:")
        print("1. Your internet connection.")
        print("2. That your NRS_USER and NRS_PASS in config.py are correct.")
        print("3. That the website interface has not changed significantly.")
        driver.quit()
        exit()

def process_pricebook():
    """Navigates to the pricebook and processes all items on all pages."""
    try:
        print("Navigating to Pricebook...")
        pricebook_button = wait.until(EC.element_to_be_clickable((By.XPATH, "//h1[text()='Pricebook']/ancestor::div[contains(@class, 'hometile')]")))
        pricebook_button.click()
        # Wait for the table of items to be visible
        wait.until(EC.visibility_of_element_located((By.ID, "pbitems")))
        print("Pricebook loaded.")
    except TimeoutException:
        print("Could not find or click the Pricebook button. Exiting.")
        return

    page_count = 1
    while True:
        print(f"--- Processing page {page_count} ---")
        
        # Wait for the edit buttons to be present on the current page
        try:
            element_wait.until(EC.presence_of_all_elements_located((By.CSS_SELECTOR, "a.btn.btn-default.btn-xs")))
        except TimeoutException:
            print("No edit buttons found on this page. It might be empty.")
        
        edit_buttons = driver.find_elements(By.CSS_SELECTOR, "a.btn.btn-default.btn-xs")
        
        items_processed = 0
        
        # Process items by index
        for i in range(len(edit_buttons)):
            
            # Temporary stop for testing purposes
            if items_processed >= 2: 
                print("--- Test run complete. Stopping loop. ---")
                break

            # Re-find buttons on each iteration to prevent StaleElementReferenceException
            buttons = driver.find_elements(By.CSS_SELECTOR, "a.btn.btn-default.btn-xs")
            if i >= len(buttons): 
                print("Page structure changed, re-evaluating page.")
                continue
            
            buttons[i].click()

            try:
                # Wait for the item description input to be visible in the modal
                item_input = element_wait.until(EC.visibility_of_element_located((By.ID, "desc")))
                product_name = item_input.get_attribute("value")
                print(f"Processing product: {product_name}")

                result = ai_classifier.classify_product(product_name)
                if not result:
                    print("--> Failed AI classification, skipping.")
                else:
                    print(f"--> AI Result: {result}")
                    # Update product name
                    item_input.clear()
                    item_input.send_keys(result["Titlecase"])

                    # Update EBT Eligibility - FIXED
                    ebt_value = 'Yes' if result['EBT'] == 'EBT-Eligible' else 'No'
                    try:
                        # More reliable button location with wait
                        ebt_button = element_wait.until(
                            EC.element_to_be_clickable(
                                (By.XPATH, f"//button[normalize-space()='{ebt_value}' and contains(@class,'btn')]")
                            )
                        )
                        # JavaScript click works even if element not in view
                        driver.execute_script("arguments[0].click();", ebt_button)
                    except Exception as e:
                        print(f"--> EBT button error: {str(e)[:100]}...")
                        # Fallback to direct click if JS fails
                        ebt_button.click()
                    
                    # Update Department - FIXED
                    try:
                        dept_dropdown = Select(
                            element_wait.until(EC.element_to_be_clickable((By.ID, "deptdrop")))
                        )
                        dept_dropdown.select_by_visible_text(result['Department'])
                    except Exception as e:
                        print(f"--> Department select error: {str(e)[:100]}...")

                # Click the "Save" button to close the modal and save changes
                driver.find_element(By.CSS_SELECTOR, "div.modal-footer button.btn-primary").click()
                # Wait for modal to disappear
                element_wait.until(EC.invisibility_of_element_located((By.ID, "itemodal")))

                items_processed += 1

            except (TimeoutException, NoSuchElementException) as e:
                print(f"--> Error processing an item: {e}. Closing modal and continuing.")
                # Attempt to close the modal to recover
                try:
                    driver.find_element(By.CSS_SELECTOR, "div.modal-footer button.btn-default").click()
                except NoSuchElementException:
                    print("Could not find close button, attempting to refresh.")
                    driver.refresh()
                    # After refresh, you need to navigate back to the pricebook state
                    break # Breaking inner loop to re-process page after refresh
            
        # --- This 'break' ensures the script stops after the first page for the test ---
        print("--- Test finished, breaking outer page loop. ---")
        break 

        # Go to next page
        try:
            next_button = driver.find_element(By.ID, "pbitems_next")
            if "disabled" in next_button.get_attribute("class"):
                print("--- All pages processed. ---")
                break
            else:
                next_button.click()
                # Wait for a stale element from the previous page to be gone
                element_wait.until(EC.staleness_of(edit_buttons[0]))
                page_count += 1
        except NoSuchElementException:
            print("--- No 'next' button found, finished. ---")
            break

# --- RUN SCRIPT ---
if __name__ == "__main__":
    login()
    process_pricebook()
    print("Script finished. Closing browser.")
    driver.quit()
