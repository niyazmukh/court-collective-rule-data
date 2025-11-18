"""
Constants and shared configuration values for the court document system.
This file centralizes various constants used throughout the application.
"""

# Grid-related constants
GRID_ID = "RepresentativeRegistryGrid"
GRID_SELECTOR = ".ag-root-wrapper"
ROW_SELECTOR = ".ag-row"

# Date related constants
DATE_FORMAT_SEARCH = "%d%m%Y"  # Format for date in search fields (DDMMYYYY)
DATE_FORMAT_FILENAME = "%d-%m-%Y"  # Format for dates in filenames (DD-MM-YYYY)
DATE_FORMAT_TIMESTAMP = "%H%M%S"  # Format for time in filenames (HHMMSS)
DATE_FORMAT_GRID = "%d/%m/%Y %H:%M:%S"  # Format for date in grid data

# File-related constants
FILE_PREFIX_GRID = "grid_data"
FILE_PREFIX_XLSX = "xlsx_data"
FILE_EXTENSION_EXCEL = ".xlsx"

# Form element IDs
START_DATE_FIELD_ID = "CaseSearchViewGeneral1_startDate"
END_DATE_FIELD_ID = "CaseSearchViewGeneral1_finishDate"
SEARCH_BUTTON_ID = "CaseSearchViewGeneral1_buttonsGroup_searchButton"
SAVE_BUTTON_ID = "btnSave"

# Grid columns
# Hebrew header text for the opening date column as it appears in the grid.
DATE_COLUMN_HEBREW = "תאריך פתיחה"  # Opening date column in Hebrew

# Pagination selectors (based on visible Hebrew labels in the pager)
NEXT_PAGE_BUTTON_SELECTOR = "//button[contains(text(), 'לדף הבא')]"
PREVIOUS_PAGE_BUTTON_SELECTOR = "//button[contains(text(), 'לדף הקודם')]"
FIRST_PAGE_BUTTON_SELECTOR = "//button[contains(text(), 'להתחלה')]"
LAST_PAGE_BUTTON_SELECTOR = "//button[contains(text(), 'לסוף')]"
CURRENT_PAGE_SELECTOR = "//span[@ref='lbCurrent']"
TOTAL_PAGES_SELECTOR = "//span[@ref='lbTotal']"
RECORD_COUNT_SELECTOR = "//span[@ref='lbRecordCount']"
NEXT_BUTTON_CONTAINER_SELECTOR = "//div[@ref='btNext']"
FIRST_ROW_SELECTOR = "//span[@ref='lbFirstRowOnPage']"
LAST_ROW_SELECTOR = "//span[@ref='lbLastRowOnPage']"

# Pagination element IDs
PAGINATION_CURRENT_PAGE_ID = "lbCurrent"  # ID for the current page element
PAGINATION_TOTAL_PAGES_ID = "lbTotal"  # ID for the total pages element

# Navigation / error-page constants
NOTEPAD_BUTTON_ID = "btnNotePad"
RETURN_FOCUS_BUTTON_ID = "returnFocus"

# Generic security/error page message shown by the court site when it detects
# suspicious or unauthorized activity.
UNAUTHORIZED_ACTIVITY_HEBREW = "זוהתה פעילות בלתי מורשת"

# Processing limits
MAX_PAGES = 10  # Safety limit for pagination
MAX_ITERATIONS = 2000  # Maximum number of date range iterations (weeks to go back)
MAX_SCROLLS = 15  # Maximum number of scroll attempts for grid
NO_CHANGE_THRESHOLD = 3  # Number of unchanged scroll attempts before stopping
MIN_FILE_SIZE = 100  # Minimum acceptable file size in bytes (for validation)

# Wait timeouts and intervals
DEFAULT_PAUSE_TIME = 0.2  # Default pause between scrolls
DOWNLOAD_START_TIMEOUT = 6  # Seconds to wait for download to start (legacy helper)
DOWNLOAD_CHECK_INTERVAL = 0.1  # Seconds between download status checks
GRID_LOAD_TIMEOUT = 4  # Seconds to wait for grid to load
NEW_WINDOW_TIMEOUT = 2  # Seconds to wait for a new window to appear
MENU_CLICK_TIMEOUT = 1  # Seconds to wait for menu items to be clickable
ANIMATION_WAIT_TIME = 0.5  # Default seconds to wait for animations to complete

# Human-like behavior parameters
HUMAN_LIKE_MIN_DELAY = 0.3  # Minimum delay for human-like behavior
HUMAN_LIKE_MAX_DELAY = 2.0  # Maximum delay for human-like behavior
HUMAN_LIKE_SCROLL_MIN_PIXELS = 50  # Minimum pixels to scroll
HUMAN_LIKE_SCROLL_MAX_PIXELS = 300  # Maximum pixels to scroll
HUMAN_MISTAKE_CHANCE = 0.05  # Chance of simulating human mistake (5%)
HUMAN_READING_PAUSE_CHANCE = 0.15  # Chance of longer pause like reading (15%)
HUMAN_MOUSE_MOVE_CHANCE = 0.2  # Chance of random mouse movement (20%)
HUMAN_RANDOM_SCROLL_CHANCE = 0.3  # Chance of random scroll (30%)

# Session management
SESSION_MIN_DURATION = 60  # Minimum session duration in seconds
SESSION_MAX_DURATION = 600  # Maximum session duration in seconds
BROWSER_FINGERPRINTING_DELAY = 0.1  # Delay to mimic browser fingerprinting protection

# Link status constants
LINK_STATUS_DOWNLOADED = "downloaded"
LINK_STATUS_DOWNLOADING = "downloading"  # In-progress downloads
LINK_STATUS_PENDING = "pending"
LINK_STATUS_FAILED = "failed"
LINK_STATUS_NEW = "new"

# Download verification
DOWNLOAD_VERIFICATION_INTERVAL = 5  # Seconds between download verification checks
DOWNLOAD_MAX_WAIT_TIME = 600  # Maximum time to wait for a download to complete (10 minutes)

