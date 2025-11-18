"""
Compatibility module that redirects to refactored modules.
This module is kept for backward compatibility only.
New code should import directly from browser_waits.py or file_waits.py.
"""

from browser_waits import (
    wait_for_animation, wait_for_element, wait_for_element_present,
    wait_for_page_load, wait_for_grid, wait_for_rows, wait_for_new_window
)

from files_waits import (
    wait_for_download_start, wait_for_new_file, get_latest_download
)

# For backward compatibility with code that imports from util
# Define class-like interfaces that delegate to our new functions
class FileSystemWaits:
    """Legacy compatibility class. Use file_waits functions directly instead."""
    
    @staticmethod
    def wait_for_download_start(*args, **kwargs):
        return wait_for_download_start(*args, **kwargs)
        
    @staticmethod
    def wait_for_new_file(*args, **kwargs):
        return wait_for_new_file(*args, **kwargs)
        
    @staticmethod
    def get_latest_download(*args, **kwargs):
        return get_latest_download(*args, **kwargs)

class WebDriverWaits:
    """Legacy compatibility class. Use browser_waits functions directly instead."""
    
    @staticmethod
    def wait_for_element(*args, **kwargs):
        return wait_for_element(*args, **kwargs)
    
    @staticmethod
    def wait_for_element_present(*args, **kwargs):
        return wait_for_element_present(*args, **kwargs)
    
    @staticmethod
    def wait_for_page_load(*args, **kwargs):
        return wait_for_page_load(*args, **kwargs)
    
    @staticmethod
    def wait_for_grid(*args, **kwargs):
        return wait_for_grid(*args, **kwargs)
    
    @staticmethod
    def wait_for_rows(*args, **kwargs):
        return wait_for_rows(*args, **kwargs)
    
    @staticmethod
    def wait_for_new_window(*args, **kwargs):
        return wait_for_new_window(*args, **kwargs)