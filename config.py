"""
Configuration settings for court document scraper.
"""

import os

BASE_DIR = os.path.abspath(os.path.dirname(__file__))

CONFIG = {
    "url": "https://www.court.gov.il/NGCS.Web.Site/SiteMap.aspx",
    "timeout": 10,
    "headless": False,  # Set to True for headless operation
    # Leave as None to auto-manage ChromeDriver with webdriver-manager.
    # Set to a full path if you need a pinned driver binary.
    "chromedriver_path": None,
    # Directory where Chrome will write downloads and where the pipeline
    # expects to find newly created files before validation.
    "downloads_dir": os.path.join(BASE_DIR, "downloads"),
    "default_days_back": 13,  # Default number of days to look back in search
    "state_file": "pipeline_state.json",
    "document_retry_rounds": 1,  # Additional passes over failed links per page
    "download_pause_min": 2,
    "download_pause_max": 8,
    "typing_min_delay": 0.05,
    "typing_max_delay": 0.2,
    "print_worker_count": 9,
    "warmup_url": "",  # Optional warm-up page before hitting court.gov.il
    "enable_initial_browsing": True,
    # When True, only mark links as downloaded when a concrete file path
    # and metadata have been recorded.
    "strict_download_mode": False,
    # Optional override for temporary download extensions.
    # If not provided, a sensible Chrome-centric default is used.
    # "temp_download_extensions": (".crdownload", ".part", ".tmp", ".download"),
}

