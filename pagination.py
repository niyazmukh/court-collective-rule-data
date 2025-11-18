from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import NoSuchElementException, StaleElementReferenceException
import time
import hashlib
import random

from logger import logger
from config import CONFIG
from browser_waits import wait_for_grid, wait_for_animation
from constants import (
    NEXT_PAGE_BUTTON_SELECTOR,
    GRID_ID,
    NEXT_BUTTON_CONTAINER_SELECTOR,
    ANIMATION_WAIT_TIME,
    PAGINATION_CURRENT_PAGE_ID,
    PAGINATION_TOTAL_PAGES_ID,
    DEFAULT_PAUSE_TIME
)
from human_behavior import human_delay
from session_manager import SessionManager

class PaginationHandler:
    """Handles pagination navigation for court document search results."""
    
    def __init__(self, driver):
        """Initialize with WebDriver instance."""
        self.driver = driver
        self.page_signatures = {}
        self.current_page_num = 1
        self.total_pages = 1
        
        # Try to initialize with actual page information
        try:
            page_info = self.get_pagination_info()
            self.current_page_num = page_info.get('current_page', 1)
            self.total_pages = page_info.get('total_pages', 1)
            logger.debug(f"Initialized pagination: Page {self.current_page_num} of {self.total_pages}")
        except Exception as e:
            logger.debug(f"Could not initialize with page info: {str(e)}")
            # Default values already set above
    
    def get_pagination_info(self):
        """Get current pagination information (current page, total pages, has next)."""
        result = {'current_page': self.current_page_num, 'total_pages': self.total_pages, 'has_next_page': False}

        try:
            if wait_for_grid(self.driver, GRID_ID, silent=True, wait_after=0.1):
                try:
                    current_page_element = self.driver.find_element(By.ID, PAGINATION_CURRENT_PAGE_ID)
                    if current_page_element.is_displayed() and current_page_element.text.strip():
                        result['current_page'] = int(current_page_element.text.strip())
                except Exception:
                    pass

                try:
                    total_pages_element = self.driver.find_element(By.ID, PAGINATION_TOTAL_PAGES_ID)
                    if total_pages_element.is_displayed() and total_pages_element.text.strip():
                        result['total_pages'] = int(total_pages_element.text.strip())
                except Exception:
                    pass

            result['has_next_page'] = self.has_next_page()

            if result['current_page'] > result['total_pages']:
                result['current_page'] = 1
        except Exception as e:
            logger.debug(f"Pagination info unavailable: {e}")

        return result
    
    def has_next_page(self):
        """Check if there is a next page available."""
        try:
            # Check next button container state
            next_btn_container = self.driver.find_element(By.XPATH, "//div[@ref='btNext']")
            
            # Check both indicators of disabled state
            class_disabled = 'ag-disabled' in next_btn_container.get_attribute('class')
            aria_disabled = next_btn_container.get_attribute('aria-disabled') == 'true'
            
            is_disabled = class_disabled or aria_disabled
            return not is_disabled
            
        except Exception as e:
            logger.debug(f"Error checking next button state: {str(e)}")
            return False
    
    def get_page_signature(self):
        """Generate a signature for the current page based on its content."""
        try:
            rows = self.driver.find_elements(By.CSS_SELECTOR, ".ag-row")
            if not rows:
                return "empty-page"
                
            # Use first 5 rows for signature
            signature_data = []
            for row in rows[:min(5, len(rows))]:
                row_text = row.text.strip()
                row_id = row.get_attribute('row-id') or ''
                signature_data.append(f"{row_text}|{row_id}")
                
            signature = "|".join(signature_data)
            return hashlib.md5(signature.encode()).hexdigest()
            
        except Exception as e:
            logger.debug(f"Error generating page signature: {str(e)}")
            return f"page-{self.current_page_num}-error"

    def go_to_next_page(self):
        """Navigate to the next page if available."""
        if not self.has_next_page():
            logger.info("No more pages to process (next button disabled)")
            return False

        # Human-like delay before clicking next page (like reviewing current page)
        human_delay()

        # Store current page signature for verification
        current_signature = self.get_page_signature()

        try:
            # Find and click the next button
            try:
                next_btn = self.driver.find_element(By.XPATH, NEXT_PAGE_BUTTON_SELECTOR)
                if not next_btn.is_displayed() or not next_btn.is_enabled():
                    logger.warning("Next button found but not clickable")
                    return False

                # Register this pagination request before clicking
                if hasattr(self.driver, 'navigator') or hasattr(self, 'navigator'):
                    # Try to find navigator reference to register request
                    try:
                        # Attempt to access navigator through the driver
                        if hasattr(self.driver, 'navigator'):
                            self.driver.navigator.session_manager.register_request()
                        elif hasattr(self, 'navigator'):
                            self.navigator.session_manager.register_request()
                    except:
                        # If we can't access navigator, just pass
                        pass

                # Human-like delay before clicking next page button
                human_delay()

                next_btn.click()
                logger.info("Clicked next page button")
            except NoSuchElementException:
                logger.warning("Next button not found")
                return False
            except Exception as e:
                logger.error(f"Error clicking next button: {str(e)}")
                return False

            # Wait for page to load with human-like behavior
            wait_for_animation(ANIMATION_WAIT_TIME * 1.5)
            if not wait_for_grid(self.driver, GRID_ID, timeout=3):
                logger.warning("Grid not found after pagination")
                return False

            # Human-like delay after page loads (like reviewing the new page)
            human_delay()

            # Verify we moved to a new page by comparing content
            new_signature = self.get_page_signature()
            if current_signature == new_signature:
                logger.warning("Page content unchanged after navigation - reached end of pagination")
                return False

            self.current_page_num += 1
            return True

        except Exception as e:
            logger.error(f"Error during next page navigation: {str(e)}")
            return False
