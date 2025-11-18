import base64
import io
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor, Future
from typing import Dict, List, Optional, Tuple
from urllib.parse import urljoin, urlparse, parse_qs

import img2pdf
import requests
from logger import logger
from constants import (
    GRID_ID,
    SAVE_BUTTON_ID,
    UNAUTHORIZED_ACTIVITY_HEBREW,
    LINK_STATUS_DOWNLOADED,
    LINK_STATUS_FAILED,
)
from browser_waits import wait_for_grid, wait_for_new_window
from browser_utils import switch_to_new_tab, close_tab_and_return
from js_snippets import TRIGGER_POSTBACK
from human_behavior import human_delay
from session_manager import SessionManager
from config import CONFIG


# Match src='...' or src="..." robustly for both data URIs and URLs.
SRC_ATTR_PATTERN = re.compile(
    r"""src\s*=\s*(['"])(?P<src>.+?)\1""",
    re.IGNORECASE,
)


class SearchContextLost(Exception):
    """Raised when the main search tab is no longer usable for postbacks."""


class DocumentHandler:
    def __init__(self, driver, navigator):
        self.driver = driver
        self.navigator = navigator
        # The download_manager will be provided by the link_extractor when processing
        self.download_manager = None
        self.render_executor: Optional[ThreadPoolExecutor] = None
        self.render_futures: List[Tuple[str, Future]] = []

    def _get_render_executor(self) -> ThreadPoolExecutor:
        if self.render_executor is None:
            max_workers = max(1, CONFIG.get("print_worker_count", 1))
            self.render_executor = ThreadPoolExecutor(max_workers=max_workers)
        return self.render_executor

    def shutdown(self) -> None:
        if self.render_executor:
            self.render_executor.shutdown(wait=True)
            self.render_executor = None

    def process_document_links(self, link_data, link_extractor):
        """Process multiple document links in sequence."""
        if not link_data:
            logger.warning("No document links provided to process")
            return {"success": 0, "failed": 0, "total": 0}

        logger.info(f"Starting to process {len(link_data)} document links")

        # Use the link_extractor's download_manager
        self.download_manager = link_extractor.download_manager

        # Ensure grid is available
        if not wait_for_grid(self.driver, GRID_ID, silent=True):
            logger.error("Grid not found, cannot proceed with document downloads")
            return {"success": 0, "failed": 0, "total": len(link_data)}

        # Process each link (queue renders; final status is resolved after all tasks complete)
        original_window = self.driver.current_window_handle
        results = {"success": 0, "failed": 0, "total": len(link_data)}
        pending_links = list(link_data)
        retry_rounds = max(0, CONFIG.get("document_retry_rounds", 0))
        current_round = 0

        try:
            while pending_links:
                round_failures = []

                for idx, link in enumerate(pending_links, start=1):
                    link_id = link["id"]
                    logger.info(
                        "Processing document link %d/%d (round %d): %s",
                        idx,
                        len(pending_links),
                        current_round,
                        link_id,
                    )

                    if hasattr(self.navigator, 'session_manager'):
                        self.navigator.session_manager.register_request()

                    try:
                        success = self._process_single_link(link, link_id, link_extractor, original_window)
                        if not success:
                            round_failures.append(link)
                    except SearchContextLost:
                        raise
                    except Exception as e:  # noqa: BLE001
                        logger.error("Unexpected error processing link %s: %s", link_id, str(e))
                        round_failures.append(link)
                        try:
                            link_extractor.mark_as_failed(link_id, str(e))
                        except Exception:  # noqa: BLE001
                            pass
                        try:
                            close_tab_and_return(self.driver, original_window)
                        except Exception:  # noqa: BLE001
                            pass

                if not round_failures:
                    break

                if current_round >= retry_rounds:
                    results["failed"] += len(round_failures)
                    break

                current_round += 1
                logger.info(
                    "Retrying %d failed links (round %d/%d)",
                    len(round_failures),
                    current_round,
                    retry_rounds,
                )
                pending_links = round_failures
                human_delay()
        except SearchContextLost:
            # Even if we lose the search context, finalize any queued renders
            self._finalize_render_tasks(link_extractor)
            raise

        # Wait for all queued render tasks to complete and update link statuses
        self._finalize_render_tasks(link_extractor)

        # Recompute success/failed counts for just this batch based on link status
        success_count = 0
        failed_count = 0
        try:
            status_tracker = link_extractor.status_tracker
        except Exception:  # noqa: BLE001
            status_tracker = None

        if status_tracker:
            for link in link_data:
                link_id = link.get("id")
                if not link_id:
                    continue
                try:
                    status = status_tracker.get_link_status(link_id)
                except Exception:  # noqa: BLE001
                    continue
                if status == LINK_STATUS_DOWNLOADED:
                    success_count += 1
                elif status == LINK_STATUS_FAILED:
                    failed_count += 1

        results["success"] = success_count
        results["failed"] = failed_count

        logger.info(
            "Document processing completed: %d successful, %d failed out of %d total",
            results["success"],
            results["failed"],
            results["total"],
        )
        return results

    def _process_single_link(self, link, link_id, link_extractor, original_window):
        """Process a single document link."""
        # Extract control and args
        postback_parts = link["postback_args"].split(",", 1)
        if len(postback_parts) != 2:
            logger.error("Invalid postback args format for link %s: %s", link_id, link["postback_args"])
            try:
                link_extractor.mark_as_failed(link_id, "invalid_postback_args")
            except Exception:  # noqa: BLE001
                pass
            return False

        control, args = postback_parts

        try:
            self._ensure_main_context_available()
            # Human-like delay before triggering postback
            human_delay()

            # Trigger the postback to open the document
            self.driver.execute_script(TRIGGER_POSTBACK, control, args)

            # Wait for new window to open with human-like behavior
            if not wait_for_new_window(self.driver, original_window, timeout=5):
                logger.error("No new window opened for link %s", link_id)
                try:
                    link_extractor.mark_as_failed(link_id, "no_viewer_window")
                except Exception:  # noqa: BLE001
                    pass
                return False

            # Switch to the new window
            if not switch_to_new_tab(self.driver, original_window):
                logger.error("Failed to switch to new window for link %s", link_id)
                try:
                    link_extractor.mark_as_failed(link_id, "switch_to_viewer_failed")
                except Exception:  # noqa: BLE001
                    pass
                return False

            # Human-like delay after switching to new tab (like reading title/first page)
            human_delay()

            # Download the document
            success = self._download_current_document(link_id, link_extractor)

            # Close tab and return to original window
            close_tab_and_return(self.driver, original_window)

            return success

        except SearchContextLost:
            raise
        except Exception as e:  # noqa: BLE001
            logger.error("Error processing link %s: %s", link_id, str(e))
            try:
                link_extractor.mark_as_failed(link_id, str(e))
            except Exception:  # noqa: BLE001
                pass
            close_tab_and_return(self.driver, original_window)
            return False

    def _download_current_document(self, link_id, link_extractor):
        """Download the document in the current window by rendering all pages to PDF."""
        try:
            page_source = self.driver.page_source or ""
        except Exception:  # noqa: BLE001
            page_source = ""

        if page_source and UNAUTHORIZED_ACTIVITY_HEBREW in page_source:
            logger.warning(
                "Unauthorized activity page detected in viewer for link %s; skipping print",
                link_id,
            )
            try:
                link_extractor.mark_as_failed(link_id, "unauthorized_activity_detected")
            except Exception:  # noqa: BLE001
                pass
            return False

        try:
            has_captcha = self.driver.execute_script(
                """
                var p = document.getElementById('captchaMessagePanel');
                if (!p) return false;
                var s = window.getComputedStyle(p);
                return s.display !== 'none' && s.visibility !== 'hidden' && p.offsetParent !== null;
                """
            )
        except Exception:  # noqa: BLE001
            has_captcha = False

        if has_captcha:
            logger.warning("Captcha panel detected in viewer for link %s; skipping automated download", link_id)
            try:
                link_extractor.mark_as_failed(link_id, "captcha_required")
            except Exception:  # noqa: BLE001
                pass
            return False

        # Collect minimal viewer context (URL + cookies) and hand off the heavy
        # GetAllImages + image download + PDF render work to a background
        # thread. Each document is identified by the viewer's DocumentNumber
        # query parameter, which is passed directly to the NGCS GetAllImages
        # endpoint just like the btnPrint flow does.
        try:
            viewer_url = self.driver.current_url or ""
        except Exception:  # noqa: BLE001
            viewer_url = ""

        # Resolve the NGCS documentNumber in the same way the viewer does.
        # Prefer the in-page NGCSViewer API when available; fall back to the
        # DocumentNumber query parameter as a legacy path.
        document_number: Optional[str] = None
        try:
            document_number = self.driver.execute_script(
                """
                try {
                    if (window.NGCSViewer && typeof window.NGCSViewer.getCurrentDocumentNumber === 'function') {
                        var dn = window.NGCSViewer.getCurrentDocumentNumber();
                        if (dn) { return String(dn); }
                    }
                } catch (e) {}
                return null;
                """
            )
        except Exception:  # noqa: BLE001
            document_number = None

        if not document_number and viewer_url:
            try:
                parsed = urlparse(viewer_url)
                qs = parse_qs(parsed.query)
                doc_vals = qs.get("DocumentNumber") or qs.get("documentNumber")
                if doc_vals:
                    document_number = doc_vals[0]
            except Exception:  # noqa: BLE001
                document_number = None

        if not document_number:
            logger.warning("Unable to determine document number for link %s from URL %s", link_id, viewer_url)
            try:
                link_extractor.mark_as_failed(link_id, "missing_document_number_from_url")
            except Exception:  # noqa: BLE001
                pass
            return False

        try:
            cookies = self.driver.get_cookies()
        except Exception:  # noqa: BLE001
            cookies = []

        # Compute base URL for subsequent image downloads and build the
        # GetAllImages endpoint exactly as the viewer does when clicking the
        # \"הדפס מסמך\" (btnPrint) button.
        base_url = CONFIG["url"]
        endpoint = None
        if viewer_url:
            try:
                parsed = urlparse(viewer_url)
                if parsed.scheme and parsed.netloc:
                    base_url = f"{parsed.scheme}://{parsed.netloc}"
                # /NGCS.Web.Site/Viewer/NGCSViewerPage.aspx?DocumentNumber=...
                # → /NGCS.Web.Site/Viewer/NGCSViewerPage.aspx/GetAllImages
                endpoint = urljoin(viewer_url, "NGCSViewerPage.aspx/GetAllImages")
            except Exception:  # noqa: BLE001
                endpoint = None
        if not endpoint:
            endpoint = urljoin(CONFIG["url"], "Viewer/NGCSViewerPage.aspx/GetAllImages")

        # Capture the current User-Agent while we're still in the viewer tab so
        # worker threads don't have to touch Selenium at all.
        try:
            user_agent = self.driver.execute_script("return navigator.userAgent || ''")
        except Exception:  # noqa: BLE001
            user_agent = ""

        # Mark as in-progress and queue the asynchronous render task.
        try:
            link_extractor.mark_as_downloading(link_id, download_id=None)
        except Exception:  # noqa: BLE001
            pass

        self._queue_render_task(
            link_id=link_id,
            viewer_url=viewer_url,
            endpoint=endpoint,
            base_url=base_url,
            document_number=document_number,
            cookies=cookies,
            user_agent=user_agent,
        )
        logger.info("Queued asynchronous render for link %s", link_id)
        return True

    def _ensure_main_context_available(self):
        """Make sure the grid/search tab is still healthy before triggering postbacks."""
        try:
            current_url = (self.driver.current_url or "").lower()
        except Exception:  # noqa: BLE001
            current_url = ""
        if "error.aspx" in current_url:
            raise SearchContextLost("search_tab_error")
        try:
            has_postback = self.driver.execute_script(
                "return typeof window.__doPostBack === 'function';"
            )
        except Exception:  # noqa: BLE001
            has_postback = False
        if not has_postback:
            raise SearchContextLost("postback_missing")

    def _queue_render_task(
        self,
        link_id: str,
        viewer_url: str,
        endpoint: str,
        base_url: str,
        document_number: str,
        cookies: List[Dict],
        user_agent: str,
    ) -> None:
        executor = self._get_render_executor()
        future = executor.submit(
            self._render_pdf_task,
            link_id,
            viewer_url,
            endpoint,
            base_url,
            document_number,
            cookies,
            user_agent,
        )
        self.render_futures.append((link_id, future))

    def _finalize_render_tasks(self, link_extractor):
        stats = {"success": 0, "failed": 0}
        futures = self.render_futures
        self.render_futures = []
        for link_id, future in futures:
            try:
                result = future.result()
            except Exception as exc:  # noqa: BLE001
                result = {"success": False, "error": str(exc), "path": None}
            if result.get("success"):
                try:
                    link_extractor.mark_as_downloaded(link_id, result.get("path"))
                    stats["success"] += 1
                except Exception:  # noqa: BLE001
                    logger.error("Failed to mark link %s as downloaded after render", link_id)
                    stats["failed"] += 1
            else:
                error_msg = result.get("error") or "render_failed"
                try:
                    link_extractor.mark_as_failed(link_id, error_msg)
                except Exception:  # noqa: BLE001
                    pass
                stats["failed"] += 1
        return stats

    def _render_pdf_task(
        self,
        link_id: str,
        viewer_url: str,
        endpoint: str,
        base_url: str,
        document_number: str,
        cookies: List[Dict],
        user_agent: str,
    ):
        try:
            if not self.download_manager:
                raise RuntimeError("download_manager_unavailable")
            # Build a session that mirrors the browser's cookies so the
            # NGCSViewer GetAllImages endpoint sees the same authenticated
            # context.
            session = requests.Session()
            for cookie in cookies or []:
                try:
                    session.cookies.set(cookie["name"], cookie["value"])
                except Exception:  # noqa: BLE001
                    continue

            # Fetch all page segments for this document via HTTP, mirroring the
            # XHR call fired when clicking the viewer's \"הדפס מסמך\" button.
            timeout = max(CONFIG.get("timeout", 10) * 12, 60)
            ua = user_agent or ""
            origin = base_url
            headers = {
                "Content-Type": "application/json; charset=UTF-8",
                "Origin": origin,
                "Referer": viewer_url or origin,
                "User-Agent": ua or "Mozilla/5.0",
                "Accept": "application/json, text/javascript, */*; q=0.01",
                "X-Requested-With": "XMLHttpRequest",
            }
            response = session.post(
                endpoint,
                headers=headers,
                json={"documentNumber": document_number},
                timeout=timeout,
            )
            if response.status_code >= 400:
                raise RuntimeError(f"GetAllImages HTTP {response.status_code}")

            try:
                payload = response.json()
            except Exception as exc:  # noqa: BLE001
                raise RuntimeError(f"GetAllImages JSON parse failed: {exc}") from exc

            segments: List[str] = []
            if isinstance(payload, dict):
                data = payload.get("d")
                if isinstance(data, list):
                    segments = data
            if not segments:
                raise RuntimeError("empty_segments_payload")

            downloads_dir = self.download_manager.downloads_dir
            images = self._download_image_bytes(segments, base_url, cookies)
            if not images:
                raise RuntimeError("no_images_extracted")

            expected_pages = len(segments)
            if expected_pages and len(images) < expected_pages:
                logger.warning(
                    "Link %s has %d extracted images but expected %d pages",
                    link_id,
                    len(images),
                    expected_pages,
                )

            pdf_bytes = img2pdf.convert([io.BytesIO(img) for img in images])
            output_path = os.path.join(downloads_dir, f"{link_id}.pdf")
            with open(output_path, "wb") as handle:
                handle.write(pdf_bytes)
            self.download_manager.log_file_info(output_path, "Rendered PDF file:")
            is_valid, validated_path = self.download_manager.validate_downloaded_file(
                output_path,
                context=link_id,
            )
            if not is_valid or not validated_path:
                raise RuntimeError("validation_failed")
            self.download_manager.wait_between_downloads()
            return {"success": True, "path": validated_path}
        except Exception as exc:  # noqa: BLE001
            logger.error("Render failed for link %s: %s", link_id, exc)
            return {"success": False, "error": str(exc), "path": None}

    def _download_image_bytes(self, segments: List[str], base_url: str, cookies: List[Dict]) -> List[bytes]:
        """
        Resolve image bytes from the viewer's HTML segments.

        The NGCS viewer returns an array of <img> HTML fragments, typically using
        single-quoted data URIs such as:
            <img ... src='data:image/.png;base64,AAAA...'>

        The previous implementation only handled double-quoted src attributes
        with a very specific MIME pattern, which meant we never extracted any
        images in practice and every render failed with ``no_images_extracted``.

        This implementation:
        - Accepts both single and double quotes around src.
        - Accepts any image/* MIME subtype.
        - Handles data URIs generically by splitting on ``base64,``.
        - Falls back to HTTP requests for non-data image URLs.
        """
        images: List[bytes] = []

        session = requests.Session()
        for cookie in cookies or []:
            try:
                # Domain/path are not strictly required for court.gov.il here,
                # we only need the name/value to replay the session to origin.
                session.cookies.set(cookie["name"], cookie["value"])
            except Exception:  # noqa: BLE001
                continue

        for segment in segments or []:
            if not segment:
                continue

            # Ensure we always operate on a string representation.
            if not isinstance(segment, str):
                segment = str(segment)

            match = SRC_ATTR_PATTERN.search(segment)
            if not match:
                continue

            src = match.group("src").strip()
            if not src:
                continue

            # Inline data URI: decode base64 portion.
            if src.lower().startswith("data:image/"):
                # Accept any subtype and robustness to unexpected tokens like "/.png".
                try:
                    _, b64_part = src.split("base64,", 1)
                except ValueError:
                    logger.warning("Malformed data URI in image segment; skipping")
                    continue
                try:
                    images.append(base64.b64decode(b64_part))
                except Exception as exc:  # noqa: BLE001
                    logger.warning("Failed to decode inline image data: %s", exc)
                continue

            # Regular URL: resolve against viewer origin and fetch bytes.
            absolute_url = urljoin(base_url, src)
            try:
                response = session.get(absolute_url, timeout=30)
                response.raise_for_status()
                images.append(response.content)
            except Exception as exc:  # noqa: BLE001
                logger.warning("Failed to download page image %s: %s", absolute_url, exc)
                continue

        return images

        # ------------------------------------------------------------------
        # Legacy save-button-based path (kept for reference, not executed)
        # ------------------------------------------------------------------
        # The previous implementation relied on clicking the in-page Save
        # button (ID=SAVE_BUTTON_ID) inside the court viewer and then using
        # DownloadManager.wait_for_download_completion to detect the new PDF
        # on disk. This path has proven unreliable because the Save button
        # behavior on the site is inconsistent. The code has been replaced by
        # the CDP printToPDF flow above and is intentionally not executed.

