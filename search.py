import random
import time
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys

from config import CONFIG
from logger import logger
from constants import (
    START_DATE_FIELD_ID,
    END_DATE_FIELD_ID,
    SEARCH_BUTTON_ID,
)
from browser_waits import (
    wait_for_element,
    wait_for_element_present,
    wait_for_animation,
    wait_for_page_load,
    wait_for_overlay_to_clear,
)
from util_date import get_date_range, format_date_for_search
from human_behavior import human_delay, human_typing, realistic_page_load_wait
from session_manager import SessionManager

class CourtSearch:
    def __init__(self, driver, navigator):
        self.driver = driver
        self.navigator = navigator
        self.days_back = None  # Kept for backward compatibility
        self.start_date_offset = None  # Days from today to start date
        self.end_date_offset = None  # Days from today to end date
        self.active_start_date = None
        self.active_end_date = None

    def set_date_range(self, days_back=None):
        """Set date range for search."""
        # Get date range based on different possible configurations
        if self.start_date_offset is not None and self.end_date_offset is not None:
            # Use sliding window with specific start and end offsets
            start_date, end_date = get_date_range(
                start_offset=self.start_date_offset,
                end_offset=self.end_date_offset,
            )
            window_size = self.start_date_offset - self.end_date_offset
            logger.info(
                f"Date range set using offsets: {window_size} days "
                f"from {self.start_date_offset} to {self.end_date_offset} days ago"
            )
        else:
            # Legacy approach - use days_back parameter or self.days_back
            if days_back is None:
                days_back = self.days_back

            start_date, end_date = get_date_range(days_back=days_back)
            logger.info(
                f"Date range set: "
                f"{days_back if days_back is not None else CONFIG.get('default_days_back', 6)} days back"
            )

        self.active_start_date = start_date
        self.active_end_date = end_date

        start_ok = self._set_date(START_DATE_FIELD_ID, format_date_for_search(start_date))
        end_ok = self._set_date(END_DATE_FIELD_ID, format_date_for_search(end_date))

        if start_ok and end_ok:
            dom_start = self._read_date_field_value(START_DATE_FIELD_ID)
            dom_end = self._read_date_field_value(END_DATE_FIELD_ID)
            logger.info("Search inputs now read %s -> %s", dom_start, dom_end)

        return start_ok and end_ok

    def ensure_form_ready(self, timeout=None):
        """Confirm that start/end date inputs exist and are interactable."""
        timeout = timeout or CONFIG.get('timeout', 10)
        ready_start = wait_for_element_present(self.driver, By.ID, START_DATE_FIELD_ID, timeout)
        ready_end = wait_for_element_present(self.driver, By.ID, END_DATE_FIELD_ID, timeout)
        return ready_start is not None and ready_end is not None

    def _set_date(self, element_id, date_str):
        """Set date value with proper format and validation."""
        formatted_date = f"{date_str[:2]}/{date_str[2:4]}/{date_str[4:]}"

        current_value = self._read_date_field_value(element_id)
        if current_value == formatted_date:
            return True

        human_delay()
        success = False
        last_error = None

        for _ in range(3):
            try:
                with wait_for_element(self.driver, By.ID, element_id) as element:
                    element.click()
                    try:
                        element.send_keys(Keys.CONTROL, "a")
                        element.send_keys(Keys.DELETE)
                    except Exception:
                        try:
                            element.clear()
                        except Exception:
                            pass
                    human_typing(
                        element,
                        formatted_date,
                        min_delay=CONFIG.get("typing_min_delay", 0.05),
                        max_delay=CONFIG.get("typing_max_delay", 0.2),
                    )
                    try:
                        element.send_keys(Keys.TAB)
                    except Exception:
                        pass
            except Exception as exc:  # noqa: BLE001
                last_error = str(exc)

            wait_for_animation(0.3)
            if self._verify_date_value(element_id, formatted_date):
                success = True
                break

            try:
                self.driver.execute_script(
                    """
                    const field = document.getElementById(arguments[0]);
                    if (!field) { return null; }
                    field.value = arguments[1];
                    field.dispatchEvent(new Event('input', { bubbles: true }));
                    field.dispatchEvent(new Event('change', { bubbles: true }));
                    return field.value;
                    """,
                    element_id,
                    formatted_date,
                )
            except Exception as exc:  # noqa: BLE001
                last_error = str(exc)

            wait_for_animation(0.1)
            if self._verify_date_value(element_id, formatted_date):
                success = True
                break

        if not success:
            logger.error(
                "Failed to set date field %s to %s (last error: %s)",
                element_id,
                formatted_date,
                last_error,
            )
        return success

    def _verify_date_value(self, element_id, expected_value):
        actual_value = self._read_date_field_value(element_id)
        if actual_value != expected_value:
            logger.warning(
                "Field %s currently shows %s (expected %s)",
                element_id,
                actual_value,
                expected_value,
            )
            return False
        return True

    def _read_date_field_value(self, element_id):
        try:
            return self.driver.execute_script(
                "const el = document.getElementById(arguments[0]); return el ? el.value : null;",
                element_id,
            )
        except Exception:  # noqa: BLE001
            return None

    def click_search(self):
        """Execute search and handle potential errors."""
        # Register this search request
        if hasattr(self.navigator, 'session_manager'):
            self.navigator.session_manager.register_request()

        # Human-like delay before clicking search
        human_delay()

        # Ensure modal/overlay that blocks clicks is gone. Use a shorter,
        # explicit timeout here to avoid long pauses once the form is ready.
        wait_for_overlay_to_clear(self.driver, timeout=min(CONFIG.get('timeout', 10), 6))

        # We expect the search button to be present once the dates are set;
        # use a tighter wait here than the global timeout to keep the
        # \"inputs set\" → \"search executed\" path responsive.
        button_timeout = min(CONFIG.get('timeout', 10), 6)
        with wait_for_element(self.driver, By.ID, SEARCH_BUTTON_ID, timeout=button_timeout) as button:
            # Short delay to mimic user focus but keep responsiveness
            time.sleep(0.5)

            button.click()
            logger.info("Search executed")

            realistic_page_load_wait(self.driver, allow_random_browse=False)

            if self.navigator._handle_error_page():
                self.navigator.navigate_to_court()
                self.navigator.navigate_to_notepad()
                return False

        wait_for_page_load(self.driver)
        return True


