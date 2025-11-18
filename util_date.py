from datetime import datetime, timedelta
from config import CONFIG
from constants import (
    DATE_FORMAT_SEARCH,
    DATE_FORMAT_FILENAME,
    DATE_FORMAT_TIMESTAMP
)

def get_date_range(days_back=None, start_offset=None, end_offset=None):
    """
    Calculate start and end dates for search and file naming purposes.
    
    Args:
        days_back (int, optional): Number of days to look back. Defaults to config value or 6.
        start_offset (int, optional): Days from today for start date.
        end_offset (int, optional): Days from today for end date.
        
    Returns:
        tuple: (start_date, end_date) as datetime objects
    """
    # If using the new offset-based approach
    if start_offset is not None and end_offset is not None:
        end_date = datetime.now() - timedelta(days=end_offset)
        start_date = datetime.now() - timedelta(days=start_offset)
        return start_date, end_date
        
    # Legacy approach - use days_back from today
    if days_back is None:
        days_back = CONFIG.get('default_days_back', 6)
        
    end_date = datetime.now()
    start_date = end_date - timedelta(days=days_back)
    
    return start_date, end_date

def format_date_for_search(date_obj):
    """
    Format a date for search form input (DDMMYYYY).
    
    Args:
        date_obj (datetime): Date to format
        
    Returns:
        str: Formatted date string
    """
    return date_obj.strftime(DATE_FORMAT_SEARCH)

def format_date_for_filename(date_obj):
    """
    Format a date for use in filenames (DD-MM-YYYY).
    
    Args:
        date_obj (datetime): Date to format
        
    Returns:
        str: Formatted date string
    """
    return date_obj.strftime(DATE_FORMAT_FILENAME)

def format_date_range_for_filename(start_date=None, end_date=None, days_back=None, start_offset=None, end_offset=None):
    """
    Create a formatted date range string for filenames.
    
    Args:
        start_date (datetime, optional): Start date. If None, calculated from days_back or offsets.
        end_date (datetime, optional): End date. If None, uses current date or calculated from offset.
        days_back (int, optional): Days to look back if start_date not provided.
        start_offset (int, optional): Days from today for start date.
        end_offset (int, optional): Days from today for end date.
        
    Returns:
        str: Formatted date range (e.g., "01-01-2023_to_07-01-2023")
    """
    if start_date is None or end_date is None:
        start_date, end_date = get_date_range(days_back, start_offset, end_offset)
        
    start_str = format_date_for_filename(start_date)
    end_str = format_date_for_filename(end_date)
    
    return f"{start_str}_to_{end_str}"

def get_current_timestamp():
    """
    Get current time formatted as a timestamp for filenames.
    
    Returns:
        str: Timestamp in HHMMSS format
    """
    return datetime.now().strftime(DATE_FORMAT_TIMESTAMP)

def generate_filename(prefix, date_range=None, timestamp=None):
    """
    Generate a standardized filename with date range and timestamp.
    
    Args:
        prefix (str): Filename prefix (e.g., 'grid_data', 'xlsx_data')
        date_range (str, optional): Date range string. If None, generated automatically.
        timestamp (str, optional): Timestamp string. If None, generated automatically.
        
    Returns:
        str: Formatted filename (without path)
    """
    if date_range is None:
        date_range = format_date_range_for_filename()
        
    if timestamp is None:
        timestamp = get_current_timestamp()
        
    from constants import FILE_EXTENSION_EXCEL
    return f"{prefix}_{date_range}_{timestamp}{FILE_EXTENSION_EXCEL}" 