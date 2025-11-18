from selenium.webdriver.common.by import By
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import os
from datetime import datetime, timedelta

from logger import logger
from config import CONFIG
from constants import (
    GRID_ID,
    GRID_SELECTOR,
    FILE_PREFIX_XLSX
)
from browser_waits import wait_for_element_present, wait_for_grid
from files_waits import wait_for_new_file
from util_date import format_date_range_for_filename, generate_filename

class ExportHandler:
    """Export grid data using UI right-click mechanism."""
    
    def __init__(self, driver, navigator):
        """Initialize with WebDriver and navigator."""
        self.driver = driver
        self.navigator = navigator
        self.download_dir = CONFIG['downloads_dir']
        self.xlsx_dir = os.path.join(self.download_dir, "xlsx_data")
        # Ensure the xlsx_data directory exists
        os.makedirs(self.xlsx_dir, exist_ok=True)
    
    def export_grid_to_excel(self, grid_selector=GRID_SELECTOR, grid_id=GRID_ID):
        """Export the grid data to Excel via right-click menu."""
        try:
            # Wait for the grid to be available
            if not wait_for_grid(self.driver, grid_id, silent=True):
                logger.error("Grid not found, cannot proceed with export")
                return None
                
            # Find the grid root wrapper for right-clicking
            grid_element = wait_for_element_present(self.driver, By.CSS_SELECTOR, grid_selector)
            if not grid_element:
                return None
            
            # Right-click on the grid to open context menu
            actions = ActionChains(self.driver)
            actions.context_click(grid_element).perform()
            logger.info("Context menu opened")
            
            # Click on export elements in sequence
            export_clicked = self._click_menu_item("//span[contains(text(), 'יצוא נתונים')]")
            excel_clicked = self._click_menu_item("//span[contains(text(), 'Excel')]")
            
            if not export_clicked or not excel_clicked:
                return None
            
            # Wait for and handle the downloaded file
            downloaded_file = wait_for_new_file()
            if not downloaded_file:
                return None
                
            # Generate and apply standardized filename
            date_range = format_date_range_for_filename()
            new_filename = generate_filename(FILE_PREFIX_XLSX, date_range)
            new_filepath = os.path.join(self.xlsx_dir, new_filename)
            
            try:
                # Ensure the xlsx_data directory exists again (in case it was deleted)
                os.makedirs(self.xlsx_dir, exist_ok=True)
                os.rename(downloaded_file, new_filepath)
                logger.info(f"Excel export saved to xlsx_data folder as: {new_filename}")
                return new_filepath
            except Exception as e:
                logger.error(f"Failed to move downloaded file to xlsx_data folder: {str(e)}")
                return downloaded_file
                
        except Exception as e:
            logger.error(f"Error during Excel export: {str(e)}")
            return None
            
    def _click_menu_item(self, xpath_selector, timeout=3):
        """Helper method to click a menu item by xpath."""
        try:
            element = WebDriverWait(self.driver, timeout).until(
                EC.element_to_be_clickable((By.XPATH, xpath_selector))
            )
            element.click()
            return True
        except Exception:
            return False 