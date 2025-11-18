"""File system utility functions for managing downloads and file operations.
This module is kept for backward compatibility only.
New code should import directly from download_manager module.
"""

import os
from logger import logger
from constants import MIN_FILE_SIZE
from download_manager import DownloadManager

# Create a singleton instance of DownloadManager for backward compatibility
_download_manager = DownloadManager()

def get_directory_files(directory=None):
    """
    Get all files in a directory as a set of file paths.
    
    Args:
        directory: Directory to scan (defaults to downloads_dir from CONFIG)
        
    Returns:
        set: Set of file paths
    """
    return _download_manager.get_directory_files(directory)

def find_new_files(initial_files, current_files, exclude_patterns=None):
    """
    Find new or modified files by comparing two file sets.
    
    Args:
        initial_files: Set of initial files
        current_files: Set of current files
        exclude_patterns: List of filename patterns to exclude
        
    Returns:
        list: Paths of new or modified files
    """
    # Find the difference between sets
    new_files = current_files - initial_files
    
    # Additional filtering for specific patterns if provided
    if exclude_patterns and new_files:
        return [f for f in new_files 
                if not any(os.path.basename(f).lower().endswith(pattern) 
                           for pattern in exclude_patterns)]
    
    return list(new_files)

def filter_complete_files(file_paths):
    """
    Filter out temporary download files from a list of file paths.
    
    Args:
        file_paths: List of file paths to filter
        
    Returns:
        list: File paths excluding temporary files
    """
    return [f for f in file_paths if not _download_manager.is_temp_file(f)]

def get_newest_file(file_paths):
    """
    Get the most recently modified file from a list.
    
    Args:
        file_paths: List of file paths
        
    Returns:
        str: Path to the newest file, or None if list is empty
    """
    if not file_paths:
        return None
    return max(file_paths, key=os.path.getmtime)

def log_file_info(file_path, prefix_message="File information:"):
    """
    Log detailed information about a file.
    
    Args:
        file_path: Path to the file
        prefix_message: Message to prepend to the log
    """
    _download_manager.log_file_info(file_path, prefix_message)

def validate_downloaded_file(file_path, min_size=MIN_FILE_SIZE, context=""):
    """
    Validate that a downloaded file exists and has a reasonable size.
    
    Args:
        file_path: Path to the file to validate
        min_size: Minimum acceptable file size in bytes
        context: Context information for logging
        
    Returns:
        tuple: (is_valid, validated_path) - boolean success and path
    """
    return _download_manager.validate_downloaded_file(file_path, min_size, context) 