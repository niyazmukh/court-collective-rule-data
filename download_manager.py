"""
Download manager module to handle file downloads and verification.
"""

import os
import random
import threading
import time
from datetime import datetime
import shutil
from typing import Dict, Optional, Set, Tuple

from logger import logger
from config import CONFIG
from constants import MIN_FILE_SIZE
from human_behavior import human_delay


# Default temporary download extensions (Chrome-style)
DEFAULT_TEMP_DOWNLOAD_EXTENSIONS: Tuple[str, ...] = (
    ".crdownload",
    ".part",
    ".tmp",
    ".download",
)


class DownloadManager:
    """Manages file downloads and validation."""

    def __init__(self, status_tracker=None):
        """
        Initialize the download manager.

        Args:
            status_tracker: Optional LinkStatusTracker instance for tracking link status
        """
        self.downloads_dir = CONFIG["downloads_dir"]
        self.processed_dir = os.path.join(self.downloads_dir, "processed")
        self.status_tracker = status_tracker
        # Allow overriding temp extensions from config for flexibility
        self.temp_extensions: Tuple[str, ...] = tuple(
            CONFIG.get("temp_download_extensions", DEFAULT_TEMP_DOWNLOAD_EXTENSIONS)
        )
        self._ensure_directories()
        self.min_download_pause = CONFIG.get("download_pause_min", 2)
        self.max_download_pause = CONFIG.get("download_pause_max", 8)
        if self.max_download_pause < self.min_download_pause:
            self.max_download_pause = self.min_download_pause

        # Track download times to space out requests
        self.last_download_time = None
        self._download_lock = threading.Lock()

    def _ensure_directories(self) -> None:
        """Ensure all required directories exist."""
        os.makedirs(self.downloads_dir, exist_ok=True)
        os.makedirs(self.processed_dir, exist_ok=True)

    def wait_between_downloads(self) -> None:
        """
        Wait between downloads to appear more human-like, without globally
        serializing completion across worker threads.

        Previously this method used a single shared timestamp and lock to ensure
        that only one download completed every N seconds for the entire
        process. That effectively throttled overall throughput to a single
        stream even when multiple render workers were configured.

        Now each worker sleeps independently for a small random interval, so
        multiple downloads can complete in parallel while still avoiding a
        perfectly \"robotic\" pattern of requests.
        """
        delay = random.uniform(self.min_download_pause, self.max_download_pause)
        time.sleep(delay)

    def get_directory_files(self, directory: Optional[str] = None) -> Set[str]:
        """Get all files in a directory as a set of file paths."""
        directory = directory or self.downloads_dir
        files: Set[str] = set()
        try:
            for filename in os.listdir(directory):
                file_path = os.path.join(directory, filename)
                if os.path.isfile(file_path):
                    files.add(file_path)
        except Exception as e:
            logger.error(f"Error getting directory files: {str(e)}")
        return files

    # ------------------------------------------------------------------
    # Download detection / completion helpers
    # ------------------------------------------------------------------

    def is_temp_file(self, file_path: str) -> bool:
        """Check if a file is a temporary download file."""
        lower_path = file_path.lower()
        return any(lower_path.endswith(ext) for ext in self.temp_extensions)

    def _detect_new_non_temp_file(
        self,
        initial_files: Set[str],
        timeout: float,
        check_interval: float,
    ) -> Tuple[bool, Optional[str], Optional[str]]:
        """
        Detect a new non-temporary file relative to the initial snapshot.

        Returns:
            (success, file_path, reason)
        """
        start_time = time.time()

        while time.time() - start_time < timeout:
            current_files = self.get_directory_files()
            new_files = current_files - initial_files

            if not new_files:
                time.sleep(check_interval)
                continue

            non_temp_files = [f for f in new_files if not self.is_temp_file(f)]
            if not non_temp_files:
                # Only temp files so far; keep waiting within timeout
                time.sleep(check_interval)
                continue

            if len(non_temp_files) > 1:
                logger.error(
                    "Ambiguous download - multiple new non-temp files detected: %s",
                    ", ".join(os.path.basename(f) for f in non_temp_files),
                )
                return False, None, "ambiguous_new_files"

            # Exactly one non-temp candidate
            return True, non_temp_files[0], None

        return False, None, "no_new_file_detected"

    def wait_for_download_completion(
        self,
        initial_files: Optional[Set[str]] = None,
        timeout: float = 60.0,
        check_interval: float = 0.5,
    ) -> Tuple[bool, Optional[str], Optional[str]]:
        """
        Wait for a new non-temporary file to appear and reach a stable size.

        Args:
            initial_files: Snapshot of files before the download action.
            timeout: Maximum total time in seconds to wait for detection + completion.
            check_interval: Interval between polling attempts in seconds.

        Returns:
            (success, file_path, reason)
        """
        if initial_files is None:
            initial_files = self.get_directory_files()

        # Stage 1: detect candidate file
        detected, candidate_path, reason = self._detect_new_non_temp_file(
            initial_files, timeout, check_interval
        )
        if not detected or not candidate_path:
            if reason != "no_new_file_detected":
                logger.warning("Download detection failed: %s", reason)
            return False, None, reason

        # Stage 2: wait for stable size of the candidate
        start_time = time.time()
        last_size: Optional[int] = None
        stable_count = 0

        while time.time() - start_time < timeout:
            try:
                if not os.path.exists(candidate_path):
                    logger.warning("Candidate download file disappeared: %s", candidate_path)
                    return False, None, "candidate_file_missing"

                size = os.path.getsize(candidate_path)
            except OSError as e:
                logger.error(f"Filesystem error reading candidate file: {e}")
                return False, None, "filesystem_error"

            if size > 0 and last_size is not None and size == last_size:
                stable_count += 1
                if stable_count >= 2:
                    # Consider file complete
                    # Add a human-like delay before confirming completion
                    human_delay()
                    return True, candidate_path, None
            else:
                stable_count = 0

            last_size = size
            # Use human-like variable sleep instead of fixed interval
            time.sleep(check_interval)

            # Occasionally add a human-like break during waiting
            if stable_count > 0 and stable_count % 5 == 0:  # Every 5 checks during stable state
                human_delay()

        logger.warning("Download incomplete or stalled for file: %s", candidate_path)
        return False, candidate_path, "download_incomplete_or_stalled"

    def wait_for_download_start(self, timeout: float = 5.0, check_interval: float = 0.1) -> Dict[str, Optional[object]]:
        """
        Backwards-compatible helper kept for legacy callers.

        Historically this method reported when a download \"started\" and might
        return a temp-only state. New code should prefer wait_for_download_completion.

        Returns:
            dict: {'detected': bool, 'file_path': str or None, 'complete': bool}
        """
        initial_files = self.get_directory_files()
        success, file_path, reason = self.wait_for_download_completion(
            initial_files=initial_files,
            timeout=timeout,
            check_interval=check_interval,
        )

        if not success or not file_path:
            # Preserve old shape but report incomplete state
            return {"detected": False, "file_path": None, "complete": False}

        return {"detected": True, "file_path": file_path, "complete": True}

    # ------------------------------------------------------------------
    # Validation / logging
    # ------------------------------------------------------------------

    def validate_downloaded_file(
        self,
        file_path: str,
        min_size: int = MIN_FILE_SIZE,
        context: str = "",
    ) -> Tuple[bool, Optional[str]]:
        """
        Validate that a downloaded file exists, has a reasonable size,
        and appears to be a valid PDF (cheap magic-byte check).

        Returns:
            tuple: (is_valid, validated_path) - boolean success and path
        """
        try:
            if not os.path.exists(file_path):
                logger.warning(f"File does not exist: {file_path}")
                return False, None

            try:
                size = os.path.getsize(file_path)
            except OSError as e:
                logger.error(f"Error getting file size: {e}")
                return False, None

            if size < min_size:
                logger.warning(f"File too small ({size} bytes): {file_path}")
                return False, None

            # Cheap content validation: basic PDF magic-byte check
            try:
                with open(file_path, "rb") as f:
                    header = f.read(5)
                if header and not header.startswith(b"%PDF-"):
                    logger.warning(f"File does not look like a PDF: {file_path}")
                    return False, None
            except OSError as e:
                logger.error(f"Error reading file for validation: {e}")
                return False, None

            # Move to processed directory. If a context is provided, prepend
            # it only when the basename does not already start with that
            # context. This avoids names like
            # \"linkid_linkid.pdf\" when the original basename already
            # includes the link identifier.
            basename = os.path.basename(file_path)
            if context and not basename.startswith(context):
                processed_name = f"{context}_{basename}"
            else:
                processed_name = basename

            processed_path = os.path.join(self.processed_dir, processed_name)
            try:
                shutil.copy2(file_path, processed_path)
                os.remove(file_path)
                return True, processed_path
            except Exception as e:  # noqa: BLE001
                logger.warning(
                    "Failed to move file to processed directory (%s), "
                    "keeping original path. Error: %s",
                    processed_path,
                    e,
                )
                return True, file_path
        except Exception as e:  # noqa: BLE001
            logger.error(f"Error validating file: {str(e)}")
            return False, None

    def log_file_info(self, file_path: str, prefix_message: str = "File information:") -> None:
        """Log detailed information about a file."""
        if not os.path.exists(file_path):
            logger.warning(f"{prefix_message} File not found: {file_path}")
            return

        try:
            size = os.path.getsize(file_path)
            modified = datetime.fromtimestamp(os.path.getmtime(file_path))
            logger.info(
                "%s %s, %d bytes, modified %s",
                prefix_message,
                os.path.basename(file_path),
                size,
                modified,
            )
        except Exception as e:  # noqa: BLE001
            logger.error(f"Error getting file info: {str(e)}")
