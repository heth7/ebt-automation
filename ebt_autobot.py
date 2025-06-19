# ebt_autobot.py
import time
import sys
import ai_classifier
import config

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import NoSuchElementException, TimeoutException, StaleElementReferenceException

# ---------- SELENIUM SETUP ---------------------------------------------------
options = Options()
options.add_argument("--start-maximized")
driver = webdriver.Chrome(service=Service(config.CHROME_DRIVER_PATH), options=options)

wait         = WebDriverWait(driver, config.PAGE_LOAD_TIMEOUT)
element_wait = WebDriverWait(driver, config.ELEMENT_TIMEOUT)

# ---------- LOGIN ------------------------------------------------------------
def login():
    print("Attempting to log in...")
    driver.get("https://mystore.nrsplus.com/merchant/")

    wait.until(EC.presence_of_element_located(
        (By.XPATH, "//input[@placeholder='Login']"))
    ).send_keys(config.NRS_USER)

    driver.find_element(By.XPATH, "//input[@placeholder='Password']").send_keys(config.NRS_PASS)

    sign_btn = wait.until(
        EC.visibility_of_element_located(
            (By.XPATH, "//button[contains(@class,'btn-primary') and normalize-space()='Sign In']")
        )
    )
    driver.execute_script("arguments[0].click();", sign_btn)
    wait.until(EC.presence_of_element_located((By.XPATH, "//h1[text()='Pricebook']")))
    print("Login successful.")

# ---------- USER INPUT ------------------------------------------------------
recaptcha_handled = False  # Track if reCAPTCHA has been handled in this session

def get_starting_page():
    """Get starting page from command line arguments or user input."""
    if len(sys.argv) > 1:
        try:
            page_num = int(sys.argv[1])
            if page_num < 1:
                print("Page number must be 1 or greater. Using page 1.")
                return 1
            return page_num
        except ValueError:
            print("Invalid page number provided. Please provide a valid number.")
            print("Usage: python ebt_autobot.py [page_number]")
            sys.exit(1)
    else:
        # Fallback to user input if no command line argument
        while True:
            try:
                page_input = input("Enter the page number to start processing from (default is 1): ").strip()
                if not page_input:  # Empty input, use default
                    return 1
                page_num = int(page_input)
                if page_num < 1:
                    print("Page number must be 1 or greater. Please try again.")
                    continue
                return page_num
            except ValueError:
                print("Please enter a valid number. Try again.")

# ---------- PRICEBOOK PROCESSING --------------------------------------------
def process_pricebook():
    print("Navigating to Pricebook…")
    wait.until(EC.element_to_be_clickable(
        (By.XPATH, "//h1[text()='Pricebook']/ancestor::div[contains(@class,'hometile')]"))
    ).click()
    wait.until(EC.visibility_of_element_located((By.ID, "pbitems")))
    print("Pricebook loaded.")

    # Get starting page from user
    target_page = get_starting_page()
    print(f"User requested to start from page {target_page}.")

    # Navigate to the target page
    current_page = 1
    if target_page > 1:
        print(f"Navigating to page {target_page}...")
        navigation_attempts = 0
        max_navigation_attempts = target_page + 10  # Allow some extra attempts for reCAPTCHA delays
        
        while current_page < target_page and navigation_attempts < max_navigation_attempts:
            navigation_attempts += 1
            print(f"Navigation attempt {navigation_attempts}: trying to go from page {current_page} to page {current_page + 1}")
            
            # Check for reCAPTCHA before attempting navigation
            if check_for_recaptcha():
                print("Resuming navigation after reCAPTCHA completion...")
            
            if not go_next_page():
                print(f"Reached last page at page {current_page}, cannot go to page {target_page}.")
                print(f"Starting processing from page {current_page} instead.")
                break
            
            # Get the actual current page number from the UI
            actual_page = get_current_page_number()
            if actual_page:
                print(f"UI shows we are now on page {actual_page}")
                current_page = actual_page
            else:
                current_page += 1
            
            # Add delay between page navigation to avoid triggering anti-bot measures
            if current_page < target_page:
                print(f"Successfully navigated to page {current_page}, waiting before next navigation...")
                time.sleep(2)
        
        if navigation_attempts >= max_navigation_attempts:
            print(f"⚠️  Warning: Reached maximum navigation attempts ({max_navigation_attempts})")
            print(f"   Only reached page {current_page} instead of target page {target_page}")
        
        print(f"Successfully navigated to page {current_page}.")
        
        # Verify we reached the target page
        if current_page != target_page:
            print(f"⚠️  Warning: Expected to reach page {target_page}, but only reached page {current_page}")
            print("   This might be due to reCAPTCHA blocking navigation or insufficient pages available.")
            print(f"   Will start processing from page {current_page} instead.")
    else:
        print("Starting from page 1.")

    # Process pages starting from current_page
    # If we just navigated to a target page, start processing from the next page
    if target_page > 1:
        print(f"Starting processing from page {current_page} (as requested).")
    else:
        print(f"Starting processing from page {current_page}.")
    
    while True:
        print(f"--- Processing page {current_page} ---")
        
        # Try to get actual page number from UI if available
        try:
            page_info = driver.find_element(By.CSS_SELECTOR, ".dataTables_info").text
            print(f"Page info from UI: {page_info}")
        except:
            pass
        
        # Check for reCAPTCHA before processing page
        if check_for_recaptcha():
            print("Resuming page processing after reCAPTCHA completion...")
        
        process_current_page_items()
        if not go_next_page():
            print("--- All pages processed. ---")
            break
        current_page += 1

# ---------- HELPERS ----------------------------------------------------------
def get_current_page_number():
    """Get the current page number from the DataTables pagination info."""
    try:
        page_info = driver.find_element(By.CSS_SELECTOR, ".dataTables_info").text
        # Extract page number from text like "Showing 71 to 80 of 7,936 entries"
        # We can calculate the page number from the "Showing X to Y" part
        import re
        match = re.search(r'Showing (\d+) to (\d+) of ([\d,]+) entries', page_info)
        if match:
            start_entry = int(match.group(1))
            # Assuming 10 entries per page (standard DataTables default)
            entries_per_page = 10
            current_page = (start_entry - 1) // entries_per_page + 1
            return current_page
    except Exception as e:
        print(f"Could not get current page number: {e}")
    return None

def check_for_recaptcha():
    """Check if reCAPTCHA is present and provide user guidance."""
    global recaptcha_handled
    try:
        recaptcha = driver.find_element(By.XPATH, "//iframe[contains(@src, 'recaptcha')]")
        if recaptcha and not recaptcha_handled:
            print("⚠️  reCAPTCHA detected! The bot may be blocked.")
            print("   Please manually complete the reCAPTCHA in the browser window.")
            print("   The bot will continue after you complete it.")
            input("Press Enter after completing the reCAPTCHA...")
            recaptcha_handled = True
            return True
        elif recaptcha and recaptcha_handled:
            # reCAPTCHA already handled, just wait a bit for it to process
            print("reCAPTCHA detected (already handled), waiting for processing...")
            time.sleep(3)
            return True
    except NoSuchElementException:
        pass
    return False

def process_current_page_items():
    """Process every item on the table currently displayed."""
    # wait until edit buttons appear
    element_wait.until(EC.presence_of_all_elements_located(
        (By.CSS_SELECTOR, "a.btn.btn-default.btn-xs"))
    )

    edit_buttons = driver.find_elements(By.CSS_SELECTOR, "a.btn.btn-default.btn-xs")
    print(f"Found {len(edit_buttons)} items to process on current page")

    for idx in range(len(edit_buttons)):
        # always re-find buttons to avoid stale references
        buttons = driver.find_elements(By.CSS_SELECTOR, "a.btn.btn-default.btn-xs")
        try:
            buttons[idx].click()
        except StaleElementReferenceException:
            # table was refreshed; refetch and retry
            buttons = driver.find_elements(By.CSS_SELECTOR, "a.btn.btn-default.btn-xs")
            buttons[idx].click()

        try:
            item_input = element_wait.until(
                EC.visibility_of_element_located((By.ID, "desc"))
            )
            original_name = item_input.get_attribute("value")
            print(f"Processing item {idx + 1}: {original_name}")

            result = ai_classifier.classify_product(original_name)
            if not result:
                print("--> AI classification failed; skipping.")
                cancel_modal()
                continue

            # Title-case
            item_input.clear()
            item_input.send_keys(result["Titlecase"])

            # EBT eligibility
            ebt_value  = "Yes" if result["EBT"] == "EBT-Eligible" else "No"
            ebt_button = element_wait.until(
                EC.element_to_be_clickable(
                    (By.XPATH, f"//button[normalize-space()='{ebt_value}' and contains(@class,'btn')]")
                )
            )
            driver.execute_script("arguments[0].click();", ebt_button)

            # Save
            save_btn = element_wait.until(
                EC.element_to_be_clickable(
                    (By.XPATH, "//button[@ng-click='mc.save()' and contains(@class,'btn-primary')]")
                )
            )
            driver.execute_script("arguments[0].click();", save_btn)
            element_wait.until(EC.staleness_of(save_btn))

        except Exception as e:
            print(f"--> Error: {e}")
            cancel_modal()

def cancel_modal():
    """Close the edit modal safely."""
    try:
        cancel = driver.find_element(By.XPATH, "//button[@ng-click='mc.cancel()' or normalize-space()='Cancel']")
        driver.execute_script("arguments[0].click();", cancel)
        element_wait.until(EC.staleness_of(cancel))
    except Exception:
        pass

def go_next_page() -> bool:
    """
    Click the "Next" pagination link.
    Returns True if a page change occurred, False if there was no next page.
    """
    try:
        next_btn = driver.find_element(By.ID, "pbitems_next")
    except NoSuchElementException:
        return False  # pagination not present at all

    if "disabled" in next_btn.get_attribute("class"):
        return False  # already on last page

    # Remember first row to detect page change
    try:
        first_row_before = driver.find_element(By.CSS_SELECTOR, "#pbitems tbody tr:first-child").text
    except:
        print("Could not get first row text for page change detection")
        return False
    
    # Try to click with retry logic for intercepted elements
    max_retries = 3
    for attempt in range(max_retries):
        try:
            # Scroll the button into view
            driver.execute_script("arguments[0].scrollIntoView(true);", next_btn)
            time.sleep(0.5)  # Brief pause for any animations
            
            # Try regular click first
            next_btn.click()
            break
        except Exception as e:
            if "ElementClickInterceptedException" in str(e) and attempt < max_retries - 1:
                print(f"Click intercepted (attempt {attempt + 1}/{max_retries}), trying JavaScript click...")
                try:
                    # Try JavaScript click as fallback
                    driver.execute_script("arguments[0].click();", next_btn)
                    break
                except Exception as js_e:
                    print(f"JavaScript click also failed: {js_e}")
                    # Try scrolling more and waiting
                    driver.execute_script("window.scrollBy(0, 100);")
                    time.sleep(1)
                    continue
            else:
                print(f"Failed to click next button after {max_retries} attempts: {e}")
                return False
    
    # Wait for page change with longer timeout and better detection
    print("Waiting for page change...")
    max_wait_time = 30  # 30 seconds timeout
    start_time = time.time()
    
    while time.time() - start_time < max_wait_time:
        try:
            # Check if reCAPTCHA appeared during page load
            if check_for_recaptcha():
                print("reCAPTCHA appeared during page load, waiting for it to complete...")
                time.sleep(3)  # Give reCAPTCHA time to process
            
            # Try to get the new first row
            new_first_row = driver.find_element(By.CSS_SELECTOR, "#pbitems tbody tr:first-child").text
            
            # Check if page actually changed
            if new_first_row != first_row_before:
                print("Page change detected successfully!")
                return True
            else:
                # Page hasn't changed yet, wait a bit more
                time.sleep(1)
                
        except Exception as e:
            print(f"Error checking page change: {e}")
            time.sleep(1)
    
    print("Page change not detected after clicking next button (timeout reached)")
    return False

# ---------- MAIN -------------------------------------------------------------
if __name__ == "__main__":
    # Show usage if help is requested
    if len(sys.argv) > 1 and sys.argv[1] in ['-h', '--help', 'help']:
        print("EBT Autobot - Automated product classification and EBT eligibility setting")
        print("Usage: python ebt_autobot.py [page_number]")
        print("  page_number: Optional starting page number (default: 1)")
        print("Examples:")
        print("  python ebt_autobot.py          # Start from page 1")
        print("  python ebt_autobot.py 300      # Start from page 300")
        sys.exit(0)
    
    login()
    process_pricebook()
    print("Done. Closing browser.")
    driver.quit()

