import logging
import os
from datetime import datetime

# Configure logging with more advanced options
def setup_logger(log_level=logging.INFO, console=True, file=True):
    """Set up logger with console and/or file output."""
    logger = logging.getLogger(__name__)
    logger.setLevel(log_level)
    logger.handlers = []  # Clear existing handlers
    
    # Create formatters
    detailed_formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
    
    # Console handler
    if console:
        console_handler = logging.StreamHandler()
        console_handler.setFormatter(detailed_formatter)
        logger.addHandler(console_handler)
    
    # File handler (optional)
    if file:
        log_dir = 'logs'
        os.makedirs(log_dir, exist_ok=True)
        
        today = datetime.now().strftime('%Y-%m-%d')
        log_file = os.path.join(log_dir, f'court_scraper_{today}.log')
        
        file_handler = logging.FileHandler(log_file)
        file_handler.setFormatter(detailed_formatter)
        logger.addHandler(file_handler)
    
    return logger

# Custom log filter to remove repeated messages
class DuplicateFilter(logging.Filter):
    def __init__(self, name=''):
        super(DuplicateFilter, self).__init__(name)
        self.last_log = None
        self.repeat_count = 0
        self.max_repeats = 1  # Only show each message once (changed from 3)

    def filter(self, record):
        current = record.getMessage()
        if current == self.last_log:
            self.repeat_count += 1
            return False  # Don't show duplicate messages at all
        else:
            if self.repeat_count > 1:
                # Reset without logging summary - we're just suppressing duplicates
                self.last_log = current
                self.repeat_count = 1
                return True
            self.last_log = current
            self.repeat_count = 1
            return True

# Create the default logger
logger = setup_logger(log_level=logging.INFO, file=False)

# Apply duplicate filter
for handler in logger.handlers:
    handler.addFilter(DuplicateFilter())

# Utility functions to adjust log level during runtime
def set_debug_mode():
    """Set logger to DEBUG level for more verbose output."""
    logger.setLevel(logging.DEBUG)
    
def set_info_mode():
    """Set logger to INFO level for normal operation."""
    logger.setLevel(logging.INFO)
    
def set_quiet_mode():
    """Set logger to WARNING level to reduce output."""
    logger.setLevel(logging.WARNING) 