"""
File system waiting utilities for detecting download events.
This module is kept for backward compatibility only.
New code should import directly from download_manager module.
"""

import os
import time
from logger import logger
from constants import (
    FILE_EXTENSION_EXCEL, 
    DOWNLOAD_START_TIMEOUT, 
    DOWNLOAD_CHECK_INTERVAL
)
from browser_waits import wait_for_animation
from download_manager import DownloadManager

# Create a singleton instance of DownloadManager
_download_manager = DownloadManager()

def wait_for_download_start(timeout=DOWNLOAD_START_TIMEOUT, check_interval=DOWNLOAD_CHECK_INTERVAL):
    """
    Wait only for a download to START (not complete). Returns immediately once a download begins.
    
    Args:
        timeout: Maximum time to wait for download to start
        check_interval: Time between checks
    
    Returns:
        dict: {'detected': bool, 'file_path': str or None, 'complete': bool}
    """
    return _download_manager.wait_for_download_start(timeout, check_interval)

def wait_for_new_file(extension=FILE_EXTENSION_EXCEL, timeout=10, check_interval=1):
    """
    Wait for a new file with specified extension to appear in downloads directory.
    
    Args:
        extension: File extension to filter by
        timeout: Maximum time to wait
        check_interval: Time between checks
        
    Returns:
        str: Path to the new file or None if timeout
    """
    # Get initial files
    initial_files = _download_manager.get_directory_files()
    
    # Wait for new file
    start_time = time.time()
    while time.time() - start_time < timeout:
        current_files = _download_manager.get_directory_files()
        new_files = current_files - initial_files
        
        if new_files:
            # Filter by extension if specified
            if extension:
                new_files = [f for f in new_files if f.lower().endswith(extension.lower())]
                
            if new_files:
                newest_file = max(new_files, key=os.path.getmtime)
                logger.info(f"Found new file: {os.path.basename(newest_file)}")
                return newest_file
        
        # Pause between checks
        wait_for_animation(check_interval)
    
    logger.warning(f"No new {extension} file detected within timeout period")
    return None

def get_latest_download(extension=None, timeout=0):
    """
    Get the most recently downloaded file in the downloads directory.
    
    Args:
        extension: File extension to filter by
        timeout: Time to wait for at least one file
        
    Returns:
        str: Path to the newest file or None if no files found
    """
    try:
        if timeout > 0:
            # Wait for at least one file
            start_time = time.time()
            while time.time() - start_time < timeout:
                files = _download_manager.get_directory_files()
                if files:
                    break
                time.sleep(0.5)
        
        # Get all files in downloads directory
        files = _download_manager.get_directory_files()
        
        # Filter by extension if specified
        if extension and files:
            files = [f for f in files if f.lower().endswith(extension.lower())]
            
        # Return newest file
        if files:
            return max(files, key=os.path.getmtime)
        return None
        
    except Exception as e:
        logger.error(f"Error getting latest download: {str(e)}")
        return None 