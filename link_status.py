"""
Link status management for document links.
This module handles tracking, persistence, and status reporting for document links.
"""

import os
import json
import time
from logger import logger
from config import CONFIG
from constants import (
    LINK_STATUS_DOWNLOADED,
    LINK_STATUS_PENDING,
    LINK_STATUS_FAILED,
    LINK_STATUS_NEW,
    LINK_STATUS_DOWNLOADING,
)


class LinkStatusTracker:
    """Tracks and persists the status of document links."""

    def __init__(self, links_file: str = "links_status.json"):
        """
        Initialize the link status tracker.

        Args:
            links_file: Path to store links with their status
        """
        self.links_file = links_file
        self.links_status = self._load_links_status()
        self._modified = False
        # Normalize any in-progress statuses left over from previous runs so they
        # re-enter the active retry pool instead of staying stuck.
        self._normalize_in_progress_statuses()

    def _load_links_status(self):
        """Load links and their status from file."""
        try:
            if os.path.exists(self.links_file):
                with open(self.links_file, "r") as f:
                    links_status = json.load(f)
                    logger.info("Loaded %d links with their status", len(links_status))
                    return links_status
            logger.info("No links status file found, creating new one")
            return {}
        except Exception as e:  # noqa: BLE001
            logger.error(f"Error loading links status: {str(e)}")
            return {}

    def _save_links_status(self, force: bool = False) -> None:
        """
        Save links status to file.

        Args:
            force: If True, save regardless of modification status
        """
        if not self._modified and not force:
            return

        try:
            with open(self.links_file, "w") as f:
                json.dump(self.links_status, f, indent=2)
            self._modified = False
        except Exception as e:  # noqa: BLE001
            logger.error(f"Error saving links status: {str(e)}")

    def _normalize_in_progress_statuses(self) -> None:
        """
        Convert any in-progress downloads from previous runs into failed entries.

        This ensures links that were marked as \"downloading\" but never completed
        are eligible for retry on the next run, rather than remaining stuck.
        """
        if not self.links_status:
            return

        changed = False
        now = time.time()
        for link_id, data in self.links_status.items():
            status = data.get("status")
            if status == LINK_STATUS_DOWNLOADING:
                data["status"] = LINK_STATUS_FAILED
                if not data.get("last_error"):
                    data["last_error"] = "incomplete_download_from_previous_run"
                data["last_attempt"] = data.get("download_start_time", now)
                data["attempts"] = data.get("attempts", 0) + 1
                changed = True

        if changed:
            self._modified = True
            self._save_links_status()

    def _build_file_info(self, file_path: str):
        """
        Build a file information dictionary for a downloaded file.

        Args:
            file_path: Path to the downloaded file

        Returns:
            dict | None: File information or None if unavailable
        """
        try:
            if not os.path.exists(file_path):
                logger.warning("File does not exist for info collection: %s", file_path)
                return None

            return {
                "path": file_path,
                "name": os.path.basename(file_path),
                "size": os.path.getsize(file_path),
                "last_modified": os.path.getmtime(file_path),
            }
        except Exception as e:  # noqa: BLE001
            logger.warning("Error building file info for %s: %s", file_path, str(e))
            return None

    def get_link_status(self, link_id: str) -> str:
        """
        Get status of a specific link.

        Args:
            link_id: The unique ID of the link

        Returns:
            str: Status of the link ('downloaded', 'failed', 'pending', or 'new')
        """
        return self.links_status.get(link_id, {}).get("status", LINK_STATUS_NEW)

    def add_link(self, link_id: str, postback_args: str, save_immediately: bool = True) -> bool:
        """
        Add a new link to tracking if it doesn't exist.

        Args:
            link_id: The unique ID of the link
            postback_args: The postback arguments for the link
            save_immediately: Whether to save to disk immediately

        Returns:
            bool: True if link was added, False if already exists
        """
        if link_id not in self.links_status:
            self.links_status[link_id] = {
                "postback_args": postback_args,
                "status": LINK_STATUS_PENDING,
                "timestamp": time.time(),
                "attempts": 0,
            }
            self._modified = True
            if save_immediately:
                self._save_links_status()
            return True
        return False

    def add_links_batch(self, links_data):
        """
        Add multiple links at once and save only once at the end.
        
        Args:
            links_data: List of dicts with 'id' and 'postback_args' keys
            
        Returns:
            int: Number of new links added
        """
        new_links_count = 0
        for link in links_data:
            if self.add_link(link['id'], link['postback_args'], save_immediately=False):
                new_links_count += 1
        
        # Save once at the end if any new links were added
        if new_links_count > 0:
            self._save_links_status()
            
        return new_links_count

    def mark_as_downloaded(self, link_id: str, file_path: str | None = None) -> bool:
        """
        Mark a link as successfully downloaded.

        Args:
            link_id: The ID of the link
            file_path: Optional path to the downloaded file

        Returns:
            bool: True if operation was successful
        """
        if link_id not in self.links_status:
            logger.warning("Attempted to mark unknown link %s as downloaded", link_id)
            return False

        strict_mode = CONFIG.get("strict_download_mode", False)

        if not file_path:
            # Legacy path: no file information. In strict mode we do not
            # upgrade the status to downloaded.
            logger.warning(
                "mark_as_downloaded called without file_path for link %s "
                "(strict_mode=%s)",
                link_id,
                strict_mode,
            )
            if strict_mode:
                return False
            # Non-strict mode: keep legacy behavior (no file_info)
            self.links_status[link_id]["status"] = LINK_STATUS_DOWNLOADED
            self.links_status[link_id]["download_timestamp"] = time.time()
        else:
            self.links_status[link_id]["status"] = LINK_STATUS_DOWNLOADED
            self.links_status[link_id]["download_timestamp"] = time.time()

            file_info = self._build_file_info(file_path)
            if file_info:
                self.links_status[link_id]["file_info"] = file_info

        self._modified = True
        self._save_links_status()
        logger.info("Marked link %s as downloaded", link_id)

        if self.links_status.get(link_id, {}).get("status") != LINK_STATUS_DOWNLOADED:
            logger.error(
                "Failed to mark link %s as downloaded - status not saved correctly", link_id
            )
            return False

        return True

    def mark_as_failed(self, link_id: str, error=None) -> bool:
        """
        Mark a link as failed to download.
        
        Args:
            link_id: The ID of the link
            error: Optional error message

        Returns:
            bool: True if operation was successful
        """
        if link_id in self.links_status:
            self.links_status[link_id]["status"] = LINK_STATUS_FAILED
            self.links_status[link_id]["last_error"] = (
                str(error) if error else "Unknown error"
            )
            self.links_status[link_id]["attempts"] = (
                self.links_status[link_id].get("attempts", 0) + 1
            )
            self.links_status[link_id]["last_attempt"] = time.time()
            self._modified = True
            self._save_links_status()
            logger.warning("Marked link %s as failed", link_id)
            return True

        logger.warning("Attempted to mark unknown link %s as failed", link_id)
        return False
    
    def get_status_summary(self):
        """
        Get a summary of link statuses.
        
        Returns:
            dict: Dictionary with counts for each status
        """
        if not self.links_status:
            return {LINK_STATUS_DOWNLOADED: 0, LINK_STATUS_FAILED: 0, LINK_STATUS_PENDING: 0, "total": 0}
        
        summary = {LINK_STATUS_DOWNLOADED: 0, LINK_STATUS_FAILED: 0, LINK_STATUS_PENDING: 0, "total": len(self.links_status)}
        
        for link_id, data in self.links_status.items():
            status = data.get('status', LINK_STATUS_PENDING)
            if status in summary:
                summary[status] += 1
        
        return summary

    def get_failed_links(self, max_attempts: int | None = None):
        """
        Return a list of failed links that are eligible for retry.

        Each item is a minimal dict with 'id' and 'postback_args' so callers
        can reconstruct the postback and feed it back into the document
        handling pipeline.
        """
        failed = []
        for link_id, data in self.links_status.items():
            if data.get("status") != LINK_STATUS_FAILED:
                continue
            if max_attempts is not None and data.get("attempts", 0) >= max_attempts:
                continue
            failed.append(
                {
                    "id": link_id,
                    "postback_args": data.get("postback_args", ""),
                }
            )
        return failed
    
    def reset_processed_links(self):
        """
        Reset the links status tracking by clearing the set and removing the file.
        
        Returns:
            bool: True if reset was successful
        """
        try:
            self.links_status = {}
            self._modified = True
            if os.path.exists(self.links_file):
                os.remove(self.links_file)
                logger.info("Reset links status - cleared file and memory")
            return True
        except Exception as e:
            logger.error(f"Error resetting links status: {str(e)}")
            return False
    
    def should_process_link(self, link_id):
        """
        Check if a link should be processed (not already downloaded).
        
        Args:
            link_id: The ID of the link
            
        Returns:
            bool: True if the link should be processed, False otherwise
        """
        status = self.get_link_status(link_id)
        return status != LINK_STATUS_DOWNLOADED
    
    def filter_links_for_processing(self, links):
        """
        Filter a list of links to only include those that need processing.
        
        Args:
            links: List of link data dictionaries with 'id' keys
            
        Returns:
            list: Filtered list of links that need processing
        """
        return [link for link in links if self.should_process_link(link['id'])]
        
    def mark_as_downloading(self, link_id, download_id=None):
        """
        Mark a link as currently downloading.
        
        Args:
            link_id: The ID of the link
            download_id: Optional download identifier
            
        Returns:
            bool: True if operation was successful
        """
        if link_id in self.links_status:
            self.links_status[link_id]['status'] = LINK_STATUS_DOWNLOADING
            self.links_status[link_id]['download_start_time'] = time.time()
            if download_id:
                self.links_status[link_id]['download_id'] = download_id
            self._modified = True
            self._save_links_status()
            logger.info(f"Marked link {link_id} as downloading")
            return True
            
        logger.warning(f"Attempted to mark unknown link {link_id} as downloading")
        return False 
