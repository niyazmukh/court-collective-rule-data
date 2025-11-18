import random
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

from logger import logger
from constants import (
    GRID_ID,
    ROW_SELECTOR,
    MAX_SCROLLS,
    DEFAULT_PAUSE_TIME,
    NO_CHANGE_THRESHOLD,
    GRID_LOAD_TIMEOUT,
    HUMAN_LIKE_SCROLL_MIN_PIXELS,
    HUMAN_LIKE_SCROLL_MAX_PIXELS
)
from browser_waits import wait_for_animation, wait_for_grid, wait_for_rows, wait_for_page_load
from js_snippets import EXPAND_ALL_GRID_ROWS
from human_behavior import human_like_scroll, human_delay

class GridScroller:
    """Class responsible for interacting with ag-Grid instances."""
    
    def __init__(self, driver):
        """Initialize with a Selenium WebDriver."""
        self.driver = driver
    
    def expand_all_rows(self, grid_id=GRID_ID, wait_after_expand=1):
        """Expand all rows in the grid using JavaScript."""
        try:
            # First ensure the grid is available
            if not wait_for_grid(self.driver, grid_id, silent=True):
                return False

            # Add human-like delay before expanding
            human_delay()

            # Use the JavaScript snippet from js_snippets.py
            self.driver.execute_script(EXPAND_ALL_GRID_ROWS, grid_id)
            logger.info("All rows expanded")

            # Wait for expansion animation to complete with human-like delay
            if wait_after_expand > 0:
                wait_for_animation(wait_after_expand)

            return True
        except Exception as e:
            logger.error(f"Failed to expand rows: {str(e)}")
            return False

    def scroll_through_grid(self, viewport_selector='.ag-body-viewport', row_selector=ROW_SELECTOR,
                           pause_time=DEFAULT_PAUSE_TIME, max_scrolls=MAX_SCROLLS, timeout=GRID_LOAD_TIMEOUT):
        """Scroll through an ag-Grid to load all content."""
        try:
            # Wait for grid to be present and have at least one row
            if not wait_for_rows(self.driver, row_selector, min_rows=1, timeout=timeout):
                return False

            # Get initial row count
            initial_rows = len(self.driver.find_elements(By.CSS_SELECTOR, row_selector))

            scroll_count = 0
            last_row_count = initial_rows
            no_change_count = 0

            while scroll_count < max_scrolls:
                try:
                    # Use human-like scrolling behavior
                    # Instead of jumping by full viewport, scroll smaller amounts
                    human_like_scroll_amount = random.randint(50, 200)
                    self.driver.execute_script(f"""
                        var viewport = document.querySelector('{viewport_selector}');
                        viewport.scrollTop += {human_like_scroll_amount};
                    """)

                    # Human-like pause after scroll to allow content to load
                    human_delay()

                    # Count current rows
                    current_rows = len(self.driver.find_elements(By.CSS_SELECTOR, row_selector))

                    # Check if we're at the bottom
                    scroll_position = self.driver.execute_script(f"""
                        var viewport = document.querySelector('{viewport_selector}');
                        return {{
                            scrollTop: viewport.scrollTop,
                            scrollHeight: viewport.scrollHeight,
                            clientHeight: viewport.clientHeight
                        }};
                    """)

                    # If at bottom and row count hasn't changed, we're done
                    if scroll_position['scrollTop'] + scroll_position['clientHeight'] >= scroll_position['scrollHeight']:
                        if current_rows == last_row_count:
                            no_change_count += 1
                            if no_change_count >= NO_CHANGE_THRESHOLD:
                                logger.info(f"Completed grid scroll, found {current_rows} rows")
                                break
                        else:
                            no_change_count = 0

                    last_row_count = current_rows
                    scroll_count += 1

                except Exception as e:
                    logger.error(f"Error during scrolling: {str(e)}")
                    break

            # Scroll back to top with human-like behavior
            human_delay()
            self.driver.execute_script(f"""
                document.querySelector('{viewport_selector}').scrollTop = 0;
            """)

            # Wait for the page to be stable with human-like behavior
            wait_for_page_load(self.driver, 2)

            return True

        except Exception as e:
            logger.error(f"Error scrolling grid: {str(e)}")
            return False

    def scroll_page(self, percent=50):
        """Scroll the main page by a percentage of the viewport height."""
        try:
            # Calculate target position
            target_position = f"document.body.scrollHeight * {percent/100}"

            # Instead of a single scroll, simulate human-like scrolling
            # by scrolling in chunks with pauses
            for i in range(0, int(percent), random.randint(5, 15)):
                partial_target = f"document.body.scrollHeight * {min(i + random.randint(5, 10), percent)/100}"
                self.driver.execute_script(f"window.scrollTo(0, {partial_target});")
                human_delay()  # Pause between scroll increments

            # Final scroll to target position
            self.driver.execute_script(f"window.scrollTo(0, {target_position});")

            logger.info(f"Scrolled page by {percent}%")

            # Wait for the page to be stable after scrolling with human-like behavior
            wait_for_page_load(self.driver, 2)

            return True
        except Exception as e:
            logger.error(f"Error scrolling page: {str(e)}")
            return False