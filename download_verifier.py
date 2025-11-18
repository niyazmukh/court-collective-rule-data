"""
This module is deprecated and will be removed in a future version.
The DownloadManager class now handles all verification functionality directly.
"""

from logger import logger

class DownloadVerifier:
    """Deprecated class, maintained for backwards compatibility only."""
    
    def __init__(self):
        """Initialize with empty dependencies."""
        pass
        
    def add_download(self, link_id, download_id):
        """No-op method for backward compatibility."""
        logger.debug(f"DownloadVerifier is deprecated, ignoring download {link_id}")
        return True
    
    def stop(self):
        """No-op method for backward compatibility."""
        pass 