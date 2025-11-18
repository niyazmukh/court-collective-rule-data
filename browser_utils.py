"""Browser window and tab management utilities."""

from logger import logger

def switch_to_new_tab(driver, original_window):
    """
    Switch to a new tab/window that opened.
    
    Args:
        driver: WebDriver instance
        original_window: Handle of the original window
        
    Returns:
        bool: True if successfully switched, False otherwise
    """
    try:
        # Find and switch to the new window
        for window_handle in driver.window_handles:
            if window_handle != original_window:
                driver.switch_to.window(window_handle)
                return True
        
        logger.error("Could not find a new window to switch to")
        return False
    except Exception as e:
        logger.error(f"Error switching to new tab: {str(e)}")
        return False

def close_tab_and_return(driver, original_window):
    """
    Close the current tab and switch back to the original window.
    
    Args:
        driver: WebDriver instance
        original_window: Handle of the window to return to
        
    Returns:
        bool: True if successfully returned, False otherwise
    """
    try:
        # Close the current tab if it's not the original search window.
        if driver.current_window_handle != original_window:
            driver.close()

        # Always return focus to the original window so subsequent operations
        # (search, grid extraction, next document) run in the expected context.
        if original_window in driver.window_handles:
            driver.switch_to.window(original_window)
            return True

        logger.error("Original window no longer exists")
        return False
    except Exception as e:
        logger.error(f"Error closing tab and returning: {str(e)}")

        # Try to recover if possible by switching to any remaining window.
        try:
            if driver.window_handles:
                driver.switch_to.window(driver.window_handles[0])
                return True
        except Exception:
            pass

        return False 
