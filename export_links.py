import random
import re

from selenium.webdriver.common.by import By

from logger import logger
from constants import GRID_ID, MAX_SCROLLS, NO_CHANGE_THRESHOLD
from browser_waits import wait_for_grid
from js_snippets import EXTRACT_DOCUMENT_LINKS
from link_status import LinkStatusTracker
from download_manager import DownloadManager
from human_behavior import human_delay
from session_manager import SessionManager

class LinkExtractor:
    """Extract document links from the court grid."""
    
    def __init__(self, driver, navigator, links_file='links_status.json'):
        """
        Initialize the link extractor.

        Args:
            driver: Selenium WebDriver instance
            navigator: CourtNavigator instance
            links_file: Path to store links with their status (saved in root directory)
        """
        self.driver = driver
        self.navigator = navigator
        self.status_tracker = LinkStatusTracker(links_file)
        self.download_manager = DownloadManager(self.status_tracker)
    
    def extract_links(self, grid_id=GRID_ID):
        """
        Extract all document links from the current grid view.

        Returns:
            list: List of link data dictionaries with 'id' and 'postback_args'
        """
        try:
            logger.info("Extracting document links...")

            # Register this link extraction request
            if hasattr(self.navigator, 'session_manager'):
                self.navigator.session_manager.register_request()

            # Human-like delay before starting to extract links (like reviewing the grid)
            human_delay()

            # Make sure grid is available
            if not wait_for_grid(self.driver, grid_id, silent=True):
                logger.error("Grid not found, cannot extract links")
                return []

            # Collect all document links across the entire virtualized grid page
            # by scrolling the viewport and aggregating unique link IDs.
            raw_links = self._collect_links_with_scrolling(grid_id)

            # As a safety net, if scrolling-based collection fails, fall back
            # to the original one-shot extraction methods.
            if not raw_links:
                links = self._find_links_with_selectors(grid_id)
                raw_links = self._raw_links_from_elements(links)
                if not raw_links:
                    human_delay()
                    js_links = self.driver.execute_script(EXTRACT_DOCUMENT_LINKS, grid_id)
                    if js_links and len(js_links) > 0:
                        raw_links = js_links

            # Process and filter to only include links that need processing
            extracted_links = self._process_link_data(raw_links)
            filtered_links = self.status_tracker.filter_links_for_processing(extracted_links)

            logger.info(f"Found {len(extracted_links)} links, {len(filtered_links)} need processing")
            return filtered_links

        except Exception as e:
            logger.error(f"Error extracting document links: {str(e)}")
            return []
    
    def _raw_links_from_elements(self, link_elements):
        """Extract raw link data (without status filtering) from WebElements."""
        raw_links = []
        if not link_elements:
            return raw_links

        for i, link in enumerate(link_elements):
            try:
                href = link.get_attribute("href")
                if not href or "__doPostBack" not in href:
                    continue

                control, args = self._parse_postback_args(href)
                if not control or not args:
                    continue

                raw_links.append({"id": args, "postback_args": f"{control},{args}"})
            except Exception as e:  # noqa: BLE001
                logger.debug(f"Error processing link {i}: {str(e)}")
        return raw_links

    def _collect_links_with_scrolling(self, grid_id):
        """
        Collect all document links across the current grid page while
        accounting for ag-Grid virtualization.

        We scroll the grid viewport in small steps, aggregating all
        CaseSearchViewGeneral1:btnDocument links we see at each position.
        """
        viewport_selector = ".ag-body-viewport"
        seen_links = {}
        last_seen_count = 0
        no_change_count = 0

        for scroll_count in range(MAX_SCROLLS):
            # Collect links from the current DOM slice
            elements = self._find_links_with_selectors(grid_id)
            for link in self._raw_links_from_elements(elements):
                seen_links[link["id"]] = link

            current_seen = len(seen_links)
            if current_seen == last_seen_count:
                no_change_count += 1
            else:
                no_change_count = 0
                last_seen_count = current_seen

            # Check scroll position to see if we're at the bottom
            scroll_state = self.driver.execute_script(
                """
                var viewport = document.querySelector(arguments[0]);
                if (!viewport) return null;
                return {
                    scrollTop: viewport.scrollTop,
                    scrollHeight: viewport.scrollHeight,
                    clientHeight: viewport.clientHeight
                };
                """,
                viewport_selector,
            )
            if scroll_state is None:
                break

            at_bottom = (
                scroll_state["scrollTop"] + scroll_state["clientHeight"]
                >= scroll_state["scrollHeight"]
            )
            if at_bottom and no_change_count >= NO_CHANGE_THRESHOLD:
                break

            # Scroll down a bit more
            scroll_amount = random.randint(50, 200)
            self.driver.execute_script(
                """
                var viewport = document.querySelector(arguments[0]);
                if (viewport) { viewport.scrollTop += arguments[1]; }
                """,
                viewport_selector,
                scroll_amount,
            )
            human_delay()

        # Scroll back to top to leave grid in a stable state
        self.driver.execute_script(
            """
            var viewport = document.querySelector(arguments[0]);
            if (viewport) { viewport.scrollTop = 0; }
            """,
            viewport_selector,
        )

        return list(seen_links.values())
    
    def _process_link_data(self, raw_links):
        """Process raw link data and add to status tracker."""
        if not raw_links:
            return []
            
        processed_links = []
        skipped_links_count = 0
        links_to_add = []
        
        for link in raw_links:
            link_id = link['id']
            
            # Check if link should be processed
            if not self.status_tracker.should_process_link(link_id):
                skipped_links_count += 1
                continue
            
            # Add to extraction results and batch for status tracking
            processed_links.append(link)
            links_to_add.append(link)
        
        # Add links in batch for better performance
        if links_to_add:
            self.status_tracker.add_links_batch(links_to_add)
        
        return processed_links
    
    def _find_links_with_selectors(self, grid_id):
        """Find document links using selectors in order of specificity."""
        # Primary selector - document links
        selector = "//a[contains(@href, 'CaseSearchViewGeneral1:btnDocument')]"
        links = self.driver.find_elements(By.XPATH, selector)
        
        # Alternative selectors could be added here if primary fails
        return links
    
    def _parse_postback_args(self, href):
        """Parse postback arguments from href attribute using regex."""
        # Try double quotes pattern: __doPostBack("Control","Args")
        double_quote_match = re.search(r'__doPostBack\("([^"]+)","([^"]+)"\)', href)
        if double_quote_match:
            control = double_quote_match.group(1)
            args = double_quote_match.group(2).replace("&amp;", "&")
            return control, args
            
        # Try single quotes pattern: __doPostBack('Control','Args')
        single_quote_match = re.search(r"__doPostBack\('([^']+)','([^']+)'\)", href)
        if single_quote_match:
            control = single_quote_match.group(1)
            args = single_quote_match.group(2).replace("&amp;", "&")
            return control, args
        
        # No match found with regex
        return None, None
    
    # Delegated methods that forward to the status tracker
    
    def mark_as_downloaded(self, link_id, file_path=None):
        """Mark a link as successfully downloaded."""
        return self.status_tracker.mark_as_downloaded(link_id, file_path)
    
    def mark_as_failed(self, link_id, error=None):
        """Mark a link as failed to download."""
        return self.status_tracker.mark_as_failed(link_id, error)
    
    def get_status_summary(self):
        """Get a summary of link statuses."""
        return self.status_tracker.get_status_summary()
    
    def reset_processed_links(self):
        """Reset the links status tracking by clearing the set and removing the file."""
        return self.status_tracker.reset_processed_links()
    
    def mark_as_downloading(self, link_id, download_id):
        """Mark a link as currently downloading."""
        return self.status_tracker.mark_as_downloading(link_id, download_id)
