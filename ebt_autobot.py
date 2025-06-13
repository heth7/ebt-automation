import time
import ai_classifier
import config

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import NoSuchElementException, TimeoutException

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

    try:
        wait.until(EC.presence_of_element_located(
            (By.XPATH, "//input[@placeholder='Login']"))
        ).send_keys(config.NRS_USER)

        driver.find_element(
            By.XPATH, "//input[@placeholder='Password']"
        ).send_keys(config.NRS_PASS)

        print("Credentials entered. Locating Sign In button...")
        sign_btn = wait.until(
            EC.visibility_of_element_located(
                (By.XPATH, "//button[contains(@class,'btn-primary') and normalize-space()='Sign In']")
            )
        )
        driver.execute_script("arguments[0].click();", sign_btn)

        wait.until(EC.presence_of_element_located((By.XPATH, "//h1[text()='Pricebook']")))
        print("Login successful.")
    except TimeoutException:
        print("\n--- LOGIN FAILED ---")
        driver.quit()
        exit()

# ---------- PRICEBOOK PROCESSING --------------------------------------------
def process_pricebook():
    try:
        print("Navigating to Pricebook...")
        wait.until(EC.element_to_be_clickable(
            (By.XPATH, "//h1[text()='Pricebook']/ancestor::div[contains(@class,'hometile')]"))
        ).click()

        wait.until(EC.visibility_of_element_located((By.ID, "pbitems")))
        print("Pricebook loaded.")
            # ------------------ jump to NEXT page ------------------
        try:
            next_btn = driver.find_element(By.ID, "pbitems_next")
            if "disabled" not in next_btn.get_attribute("class"):
                next_btn.click()
                # Wait until the table reloads (staleness of any element on old page)                    wait.until(EC.staleness_of(driver.find_element(By.CSS_SELECTOR, "table#pbitems")))
                wait.until(EC.visibility_of_element_located((By.ID, "pbitems")))
                print("Moved to page 2; starting processing there.")
            else:
                print("Next button is disabled — only one page present.")
        except NoSuchElementException:
            print("Next button not found; proceeding with current page.")
            # -------------------------------------------------------
    except TimeoutException:
        print("Could not open Pricebook.")
        return

    page = 2
    while True:
        print(f"--- Processing page {page} ---")

        try:
            element_wait.until(EC.presence_of_all_elements_located(
                (By.CSS_SELECTOR, "a.btn.btn-default.btn-xs"))
            )
        except TimeoutException:
            print("No items on this page.")
            break

        edit_buttons = driver.find_elements(By.CSS_SELECTOR, "a.btn.btn-default.btn-xs")
        items_done   = 0

        for i in range(len(edit_buttons)):
            

            driver.find_elements(By.CSS_SELECTOR, "a.btn.btn-default.btn-xs")[i].click()

            try:
                # ------------ Grab current name -------------
                item_input = element_wait.until(
                    EC.visibility_of_element_located((By.ID, "desc"))
                )
                original_name = item_input.get_attribute("value")
                print(f"Processing product: {original_name}")

                result = ai_classifier.classify_product(original_name)
                if not result:
                    print("--> Failed AI classification, skipping.")
                    cancel_modal()
                    continue

                print(f"--> AI Result: {result}")

                # ------------ Update Title ------------------
                item_input.clear()
                item_input.send_keys(result["Titlecase"])

                # ------------ Update EBT --------------------
                ebt_value  = 'Yes' if result["EBT"] == 'EBT-Eligible' else 'No'
                ebt_button = element_wait.until(
                    EC.element_to_be_clickable(
                        (By.XPATH, f"//button[normalize-space()='{ebt_value}' and contains(@class,'btn')]")
                    )
                )
                driver.execute_script("arguments[0].click();", ebt_button)

                # ------------ Save --------------------------
                save_button = element_wait.until(
                    EC.element_to_be_clickable(
                        (By.XPATH, "//button[@ng-click='mc.save()' and contains(@class,'btn-primary')]")
                    )
                )
                driver.execute_script("arguments[0].click();", save_button)

                # Wait until modal closes
                element_wait.until(EC.staleness_of(save_button))

                items_done += 1

            except (TimeoutException, NoSuchElementException) as e:
                print(f"--> Error: {e}. Trying to close modal.")
                cancel_modal()

        #print("--- Test finished, breaking outer page loop. ---")
        #break  # remove this break when you want to process every page

# ---------- HELPERS ----------------------------------------------------------
def cancel_modal():
    """Click the Cancel button to close the edit modal if it's still open."""
    try:
        cancel = driver.find_element(By.XPATH, "//button[@ng-click='mc.cancel()' or normalize-space()='Cancel']")
        driver.execute_script("arguments[0].click();", cancel)
        element_wait.until(EC.staleness_of(cancel))
    except Exception:
        pass

# ---------- MAIN -------------------------------------------------------------
if __name__ == "__main__":
    login()
    process_pricebook()
    print("Script finished. Closing browser.")
    driver.quit()
