"""
Batch operations for link status tracking.
"""

import time
from logger import logger
from constants import (
    LINK_STATUS_DOWNLOADED,
    LINK_STATUS_FAILED,
    LINK_STATUS_DOWNLOADING
)

class LinkStatusBatchProcessor:
    """Handles batch operations for link status tracking."""
    
    def __init__(self, tracker):
        """Initialize with a reference to the main tracker."""
        self.tracker = tracker
    
    def add_links_batch(self, links_data):
        """Add multiple links at once and save only once at the end."""
        if not links_data:
            return 0
            
        new_links_count = 0
        
        for link in links_data:
            try:
                if self.tracker.add_link(link['id'], link['postback_args'], save_immediately=False):
                    new_links_count += 1
            except Exception as e:
                logger.error(f"Error adding link in batch: {str(e)}")
        
        # Save once at the end if any new links were added
        if new_links_count > 0:
            self.tracker._modified = True
            self.tracker._save_links_status()
            logger.info(f"Added {new_links_count} new links in batch")
            
        return new_links_count
    
    def mark_batch_as_downloading(self, links_with_ids):
        """Mark multiple links as in progress of downloading."""
        if not links_with_ids:
            return 0
            
        count = 0
        timestamp = time.time()
        
        for item in links_with_ids:
            # Support both (link_id, download_id) tuples and just link_id strings
            if isinstance(item, (list, tuple)) and len(item) > 1:
                link_id = item[0]
                download_id = item[1]
            else:
                link_id = item
                download_id = None
            
            if link_id in self.tracker.links_status:
                update_data = {
                    'status': LINK_STATUS_DOWNLOADING,
                    'download_timestamp': timestamp,
                    'attempts': self.tracker.links_status[link_id].get('attempts', 0) + 1
                }
                
                # Add download_id if provided
                if download_id:
                    update_data['download_id'] = download_id
                
                self.tracker.links_status[link_id].update(update_data)
                count += 1
                self.tracker._modified = True
        
        if count > 0:
            self.tracker._save_links_status()
        
        return count
    
    def mark_batch_as_failed(self, links_with_errors):
        """Mark multiple links as failed to download."""
        if not links_with_errors:
            return 0
            
        count = 0
        timestamp = time.time()
        
        for link_data in links_with_errors:
            # Extract link_id and error from input
            link_id = link_data[0] if isinstance(link_data, (list, tuple)) else link_data
            error = link_data[1] if isinstance(link_data, (list, tuple)) and len(link_data) > 1 else None
            
            if link_id in self.tracker.links_status:
                update_data = {
                    'status': LINK_STATUS_FAILED,
                    'failed_timestamp': timestamp
                }
                if error is not None:
                    update_data['error'] = str(error)
                    
                self.tracker.links_status[link_id].update(update_data)
                count += 1
                self.tracker._modified = True
        
        if count > 0:
            self.tracker._save_links_status()
            
        return count
    
    def mark_batch_as_downloaded(self, links_with_info):
        """Mark multiple links as successfully downloaded."""
        if not links_with_info:
            return 0
            
        count = 0
        timestamp = time.time()
        
        for link_data in links_with_info:
            # Support both (link_id, file_path, file_info) tuples and just link_id strings
            if isinstance(link_data, (list, tuple)):
                link_id = link_data[0]
                file_path = link_data[1] if len(link_data) > 1 else None
                file_info = link_data[2] if len(link_data) > 2 else None
            else:
                link_id = link_data
                file_path = None
                file_info = None
            
            if link_id in self.tracker.links_status:
                # Update status
                update_data = {
                    'status': LINK_STATUS_DOWNLOADED,
                    'downloaded_timestamp': timestamp
                }
                
                # Add file info if available
                if file_path:
                    file_info = file_info or self.tracker._build_file_info(file_path)
                    if file_info:
                        update_data['file_info'] = file_info
                
                self.tracker.links_status[link_id].update(update_data)
                count += 1
                self.tracker._modified = True
        
        if count > 0:
            self.tracker._save_links_status()
            
        return count 