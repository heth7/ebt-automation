# ebt_autobot.py
import time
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

# ---------- PRICEBOOK PROCESSING --------------------------------------------
def process_pricebook():
    print("Navigating to Pricebook…")
    wait.until(EC.element_to_be_clickable(
        (By.XPATH, "//h1[text()='Pricebook']/ancestor::div[contains(@class,'hometile')]"))
    ).click()
    wait.until(EC.visibility_of_element_located((By.ID, "pbitems")))
    print("Pricebook loaded.")

    # ----------- jump to page 2 (click Next once) ----------------------------
    moved = go_next_page()
    if moved:
        print("Moved to page 2; starting processing there.")
        page_num = 2
    else:
        print("No next page; processing page 1.")
        page_num = 1

    current_page = 1
    while current_page < page_num:
        if not go_next_page():
            print(f"Reached last page at page {current_page}, cannot go to page {page_num}.")
            break
        current_page += 1
    print(f"Starting processing at page {current_page}.")

    while True:
        print(f"--- Processing page {current_page} ---")
        process_current_page_items()
        if not go_next_page():
            print("--- All pages processed. ---")
            break
        current_page += 1

# ---------- HELPERS ----------------------------------------------------------
def process_current_page_items():
    """Process every item on the table currently displayed."""
    # wait until edit buttons appear
    element_wait.until(EC.presence_of_all_elements_located(
        (By.CSS_SELECTOR, "a.btn.btn-default.btn-xs"))
    )

    edit_buttons = driver.find_elements(By.CSS_SELECTOR, "a.btn.btn-default.btn-xs")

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
            print(f"Processing: {original_name}")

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
    first_row_before = driver.find_element(By.CSS_SELECTOR, "#pbitems tbody tr:first-child").text
    next_btn.click()
    # Wait until that first row becomes stale/changes
    wait.until(lambda d: driver.find_element(By.CSS_SELECTOR, "#pbitems tbody tr:first-child").text != first_row_before)
    return True

# ---------- MAIN -------------------------------------------------------------
if __name__ == "__main__":
    login()
    process_pricebook()
    print("Done. Closing browser.")
    driver.quit()

