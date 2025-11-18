from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.by import By
from contextlib import contextmanager
import time

from logger import logger
from config import CONFIG
from constants import GRID_ID, ROW_SELECTOR, HUMAN_LIKE_MIN_DELAY, HUMAN_LIKE_MAX_DELAY
from human_behavior import human_sleep, human_delay

def wait_for_animation(duration=1):
    """Pause execution to allow animations to complete."""
    # Use human-like delay instead of fixed delay
    if duration == 1:  # Default case
        human_delay()
    else:
        time.sleep(duration)
    return True


def wait_for_overlay_to_clear(driver, timeout=None):
    """
    Wait for modal/overlay elements that block interaction to disappear.

    The court site occasionally shows full-screen overlays such as
    ``lean_overlay_MessageUI`` that sit above the search button and cause
    ElementClickInterceptedException. This helper waits for the known overlay
    to either be hidden or removed before proceeding.
    """
    timeout = _get_timeout(timeout)
    end_time = time.time() + timeout

    overlay_selectors = [
        "#lean_overlay_MessageUI",
        "#lean_overlay_MessageLS_TooManyRepresentativeRegistryDocs",
        "[id^='lean_overlay_Message']",
        "#waitBlockedDiv",
        "#lean_overlay",
    ]

    while time.time() < end_time:
        try:
            overlays = []
            for selector in overlay_selectors:
                overlays.extend(driver.find_elements(By.CSS_SELECTOR, selector))

            # Consider overlays blocking only if they are displayed and visible
            blocking = [
                o for o in overlays
                if o.is_displayed() and o.value_of_css_property("opacity") != "0"
            ]

            if not blocking:
                return True

            # Try to dismiss known message/dialog UIs that use this overlay.
            if _dismiss_message_ui(driver):
                time.sleep(0.3)
                continue

            # As a fallback, try clicking the overlay itself (common for
            # leanModal-style overlays) to close the dialog.
            try:
                blocking[0].click()
                time.sleep(0.3)
                continue
            except Exception:
                pass
        except Exception:
            # If anything goes wrong, assume not blocked and let normal waits handle it
            return True

        time.sleep(0.2)

    logger.warning("Timeout waiting for overlays to clear before clicking")
    return False


def _dismiss_message_ui(driver):
    """
    Best-effort dismissal of the court site's message dialog that uses
    ``lean_overlay_MessageUI``. Clicking any visible button/anchor inside
    the message container typically closes the 'invalid date' or similar
    warning dialog.
    """
    targeted_selectors = [
        "#returnFocus",
        ".modal_ReturnMessageClose",
        ".modal_close2",
        ".modal_close",
        "a.messageButton",
    ]
    try:
        targeted_buttons = driver.find_elements(By.CSS_SELECTOR, ", ".join(targeted_selectors))
        for btn in targeted_buttons:
            try:
                if btn.is_displayed():
                    btn.click()
                    return True
            except Exception:
                continue
    except Exception:
        pass

    try:
        containers = driver.find_elements(
            By.CSS_SELECTOR,
            "#MessageUI, .MessageUI, [id*='MessageUI'], [class*='MessageUI'], [id^='MessageLS_'], [id*='MessagePanel']",
        )
        if not containers:
            return False

        for container in containers:
            if not container.is_displayed():
                continue

            buttons = container.find_elements(
                By.XPATH,
                ".//button|.//a|.//input[@type='button' or @type='submit']",
            )
            for btn in buttons:
                try:
                    if btn.is_displayed():
                        btn.click()
                        return True
                except Exception:
                    continue

        return False
    except Exception:
        return False

def _get_timeout(timeout=None):
    """Helper to get timeout value from config if not specified."""
    return timeout if timeout is not None else CONFIG['timeout']

@contextmanager
def wait_for_element(driver, by, value, timeout=None):
    """Wait for and yield a clickable element."""
    try:
        element = WebDriverWait(driver, _get_timeout(timeout)).until(
            EC.element_to_be_clickable((by, value))
        )
        yield element
    except Exception as e:
        logger.error(f"Element not found: {value} - {e}")
        raise

def wait_for_element_present(driver, by, value, timeout=None):
    """Wait for an element to be present in the DOM."""
    try:
        return WebDriverWait(driver, _get_timeout(timeout)).until(
            EC.presence_of_element_located((by, value))
        )
    except Exception as e:
        logger.error(f"Element not found: {value} - {e}")
        return None

def wait_for_page_load(driver, timeout=None):
    """Wait for page to completely load."""
    try:
        return WebDriverWait(driver, _get_timeout(timeout)).until(
            lambda d: d.execute_script('return document.readyState') == 'complete'
        )
    except Exception as e:
        logger.warning(f"Page load timeout: {str(e)}")
        return False

def wait_for_grid(driver, grid_id=GRID_ID, timeout=None, wait_after=1, silent=False):
    """Wait for a grid to be present and interactive."""
    try:
        element = wait_for_element_present(driver, By.ID, grid_id, _get_timeout(timeout))
        if element and wait_after > 0:
            time.sleep(wait_after)
        
        if element and not silent:
            logger.info(f"Grid {grid_id} found")
            
        return element is not None
    except Exception as e:
        if not silent:
            logger.error(f"Grid {grid_id} not found: {str(e)}")
        return False

def wait_for_rows(driver, row_selector=ROW_SELECTOR, min_rows=1, timeout=None):
    """Wait for a minimum number of rows to be present in a grid."""
    timeout = _get_timeout(timeout)
    start_time = time.time()
    
    try:
        # First, wait for at least one row to be present
        if not wait_for_element_present(driver, By.CSS_SELECTOR, row_selector, timeout):
            return False
        
        # Then wait for minimum required rows
        while time.time() - start_time < timeout:
            rows = driver.find_elements(By.CSS_SELECTOR, row_selector)
            if len(rows) >= min_rows:
                return True
            time.sleep(0.5)
        
        logger.warning(f"Timeout waiting for {min_rows} rows")
        return False
    except Exception as e:
        logger.error(f"Error waiting for rows: {str(e)}")
        return False

def wait_for_new_window(driver, original_window, timeout=None):
    """Wait for a new window/tab to open with faster polling."""
    timeout = _get_timeout(timeout)
    
    # Check if we already have more window handles than before
    if len(driver.window_handles) > 1:
        return True
        
    # Use more aggressive polling for faster detection
    polling_interval = 0.03  # 30ms polling interval
    start_time = time.time()
    
    while time.time() - start_time < timeout:
        if len(driver.window_handles) > 1:
            return True
        time.sleep(polling_interval)
        
    logger.error(f"Timeout waiting for new window after {timeout}s")
    return False 
