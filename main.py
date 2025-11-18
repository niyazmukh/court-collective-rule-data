import time
import random
from datetime import date
from logger import logger
from navigator import CourtNavigator
from grid_scroller import GridScroller
from search import CourtSearch
from document_handler import DocumentHandler, SearchContextLost
# from export_xslx import ExportHandler
from export_grid import CourtGridExtractor
from export_links import LinkExtractor
from constants import (
    GRID_ID, MAX_PAGES, MAX_ITERATIONS,
    ANIMATION_WAIT_TIME
)
from browser_waits import wait_for_grid, wait_for_animation
from util_date import format_date_range_for_filename
from pagination import PaginationHandler
from config import CONFIG
from human_behavior import human_delay, random_browsing_behavior, realistic_page_load_wait
from session_manager import SessionManager
from state_manager import PipelineStateManager

class CourtDataProcessor:
    """Main processor class that coordinates navigation, extraction, and document handling."""

    def __init__(self):
        """Initialize all components needed for data processing."""
        self.navigator = CourtNavigator()
        self.driver = self.navigator.driver

        # Initialize other components with the navigator's driver
        self.search = CourtSearch(self.driver, self.navigator)
        self.search.days_back = CONFIG.get('default_days_back', 13)
        self.document_handler = DocumentHandler(self.driver, self.navigator)
        # self.export_handler = ExportHandler(self.driver, self.navigator)
        self.grid_extractor = CourtGridExtractor(self.driver)
        self.grid_scroller = GridScroller(self.driver)
        self.link_extractor = LinkExtractor(self.driver, self.navigator)
        self._pagination_handler = None  # Lazy-initialized

        # Session management
        self.session_start_time = None

        # Use navigator's session manager
        self.session_manager = self.navigator.session_manager
        self.pipeline_state = PipelineStateManager(CONFIG.get("state_file"))
        self.search.days_back = CONFIG.get('default_days_back', 13)

    def get_pagination_handler(self):
        """Lazily initialize pagination handler when needed."""
        if self._pagination_handler is None:
            if wait_for_grid(self.driver, GRID_ID, silent=True):
                logger.info("Initializing pagination handler after grid is available")
                self._pagination_handler = PaginationHandler(self.driver)
            else:
                logger.warning("Cannot initialize pagination handler - grid not available")
                # Return a minimal placeholder that won't cause errors
                self._pagination_handler = PaginationHandler(self.driver)
        return self._pagination_handler

    def start_session(self):
        """Start a new browsing session with human-like behavior."""
        self.session_start_time = time.time()

        # Simulate human-like session behavior
        logger.info("Starting new browsing session")

        # Add some initial random browsing behavior like a human would do
        if random.random() < 0.3:  # 30% chance
            random_browsing_behavior(self.driver)

    def end_session(self):
        """End the current browsing session."""
        if self.session_start_time:
            session_duration = time.time() - self.session_start_time
            logger.info(f"Session ended after {session_duration:.2f} seconds")
        self.session_start_time = None
    
    def export_grid_data(self):
        """Export grid data using only the direct JS method."""
        if not wait_for_grid(self.driver, GRID_ID):
            return False
            
        self.grid_scroller.expand_all_rows()
        
        # Get current date offsets for date range in exports
        start_offset = getattr(self.search, 'start_date_offset', None)
        end_offset = getattr(self.search, 'end_date_offset', None)
        days_back = getattr(self.search, 'days_back', None)
        
        # Only run the direct export, UI export is disabled
        # ui_export = self.export_handler.export_grid_to_excel()
        direct_export = self.grid_extractor.export_grid_data(
            start_offset=start_offset, 
            end_offset=end_offset,
            days_back=days_back
        )
        
        # Return only the direct export result
        return {"direct_export": direct_export}
    
    def process_current_page_documents(self):
        """Process documents on the current page."""
        try:
            human_delay()
            self.grid_scroller.scroll_through_grid()
            self.grid_scroller.scroll_page(50)
            self.grid_scroller.expand_all_rows()
            wait_for_animation(ANIMATION_WAIT_TIME)
            human_delay()
            document_links = self.link_extractor.extract_links()
            if document_links and len(document_links) > 0:
                human_delay()
                return self.document_handler.process_document_links(document_links, self.link_extractor)
            return {"success": 0, "failed": 0, "total": 0}
        except SearchContextLost:
            raise
    
    def navigate_and_search(self):
        """Navigate to the court website and perform search."""
        # Register this request with session manager
        self.session_manager.register_request()

        # Log initial status if there are already processed links
        initial_status = self.link_extractor.get_status_summary()
        if initial_status['total'] > 0:
            logger.info(f"Initial link status: {initial_status['downloaded']} downloaded, " +
                       f"{initial_status['failed']} failed, {initial_status['pending']} pending")

        if not hasattr(self, '_iteration') or self._iteration == 0:
            if not self.navigator.navigate_to_court():
                return False
            self.navigator.navigate_to_notepad()
        else:
            logger.info(f"Iteration {self._iteration+1}: Skipping navigation, proceeding to search")

        if not self._ensure_search_page():
            logger.error("Unable to reach search form")
            return False

        if not self.search.set_date_range():
            logger.warning("Date entry failed; refreshing search page")
            if not self._ensure_search_page(force_refresh=True):
                return False
            human_delay()
            if not self.search.set_date_range():
                logger.error("Failed to populate date range inputs after retry")
                return False

        return self.search.click_search()

    def _ensure_search_page(self, force_refresh=False):
        """Ensure the search form exists; reload navigation when necessary."""
        def on_error_page():
            current_url = (self.driver.current_url or "").lower()
            return "error.aspx" in current_url

        if force_refresh or on_error_page():
            logger.warning("Refreshing court site to recover from error page")
            if not self.navigator.navigate_to_court():
                return False
            self.navigator.navigate_to_notepad()

        if self.search.ensure_form_ready(timeout=CONFIG.get('timeout', 10) * 2):
            return True

        logger.warning("Search form not detected; reloading entry page")
        if not self.navigator.navigate_to_court():
            return False
        self.navigator.navigate_to_notepad()
        return self.search.ensure_form_ready(timeout=CONFIG.get('timeout', 10) * 2)
    
    def process_all_pages(self):
        """Process all pages of search results."""
        total_documents = {"success": 0, "failed": 0, "total": 0}
        processed_pages = 0

        try:
            while True:  # Continue until no more pages
                if not wait_for_grid(self.driver, GRID_ID, silent=True):
                    logger.warning("Grid not found, stopping pagination")
                    break

                logger.info(f"Processing page {processed_pages + 1}")

                # Process current page...
                self.grid_scroller.expand_all_rows()

                # Human-like delay before adding to extraction (like reviewing the page)
                human_delay()

                rows_added = self.grid_extractor.add_current_page_to_extraction()
                if rows_added > 0:
                    logger.info(f"Added {rows_added} rows from current page")

                page_results = self.process_current_page_documents()
                for key in total_documents:
                    total_documents[key] += page_results[key]

                processed_pages += 1

                if processed_pages >= MAX_PAGES:
                    logger.info(f"Reached MAX_PAGES limit ({MAX_PAGES}), stopping pagination")
                    break

                # Human-like delay before going to next page (like reviewing current page)
                human_delay()

                # Register this pagination request
                self.session_manager.register_request()

                # Try to go to next page
                if not self.get_pagination_handler().go_to_next_page():
                    logger.info("No more pages to process")
                    break

        except SearchContextLost:
            raise
        except Exception as e:
            logger.error(f"Error during pagination: {str(e)}")

        finally:
            logger.info(f"Processed {processed_pages} unique pages")
        return processed_pages
    
    def run(self):
        """Main execution method for the processor."""
        try:
            iteration = 0
            window_size = CONFIG.get('default_days_back', 13)
            today_str = date.today().isoformat()

            # Load previous in-progress iteration, but only reuse it when it
            # belongs to the same calendar day. A new day always starts from
            # the top (iteration 0) so we cover today's window first.
            resume_state = self.pipeline_state.load_state()
            if resume_state:
                run_date = resume_state.get("run_date")
                stored_iteration = resume_state.get("iteration", 0)
                stored_window = resume_state.get("window_size") or resume_state.get("days_back")

                if run_date == today_str:
                    iteration = stored_iteration
                    if stored_window:
                        window_size = stored_window
                    logger.info(
                        "Resuming iteration %d for run_date %s with window size %s",
                        iteration + 1,
                        run_date,
                        window_size,
                    )
                else:
                    logger.info(
                        "Previous pipeline state is from %s; starting new run for %s",
                        run_date,
                        today_str,
                    )
                    self.pipeline_state.clear_state()

            self._iteration = iteration

            while iteration < MAX_ITERATIONS:
                self._iteration = iteration

                # Compute date offsets as a pure function of iteration index and
                # window_size, always relative to "today". Iteration 0 uses a
                # simple [today - window_size, today] window; later iterations
                # walk back in weekly steps with overlapping coverage.
                if iteration == 0:
                    self.search.start_date_offset = None
                    self.search.end_date_offset = None
                    self.search.days_back = window_size
                    logger.info(
                        "Iteration %d: searching %d days back from today",
                        iteration + 1,
                        window_size,
                    )
                else:
                    offset_days = iteration * 7
                    self.search.start_date_offset = offset_days + window_size
                    self.search.end_date_offset = offset_days
                    self.search.days_back = window_size
                    logger.info(
                        "Iteration %d: searching %d-day window from %s to %s days ago",
                        iteration + 1,
                        window_size,
                        self.search.start_date_offset,
                        self.search.end_date_offset,
                    )

                # Start a new checkpoint for this iteration
                logger.info(f"Starting search iteration {iteration+1}/{MAX_ITERATIONS}")
                self.pipeline_state.start_iteration(
                    iteration,
                    self.search.start_date_offset,
                    self.search.end_date_offset,
                    self.search.days_back,
                    run_date=today_str,
                )

                self.start_session()
                iteration_successful = False

                try:
                    if not self.navigate_and_search():
                        logger.error(f"Failed to navigate and search in iteration {iteration+1}")
                        break

                    self.grid_extractor.start_multi_page_extraction()
                    pages_processed = self.process_all_pages()

                    date_range = format_date_range_for_filename(
                        start_offset=self.search.start_date_offset,
                        end_offset=self.search.end_date_offset,
                        days_back=self.search.days_back,
                    )
                    grid_path = self.grid_extractor.finalize_multi_page_extraction(
                        save_to_excel=True,
                        date_range=date_range,
                    )
                    if grid_path:
                        logger.info("Grid data saved to %s", grid_path)

                    iteration_status = self.link_extractor.get_status_summary()
                    logger.info(
                        "Iteration %d completed: %d downloaded, %d failed, %d pending links",
                        iteration + 1,
                        iteration_status['downloaded'],
                        iteration_status['failed'],
                        iteration_status['pending'],
                    )
                    iteration_successful = True
                except SearchContextLost as ctx_err:
                    logger.warning("Search context lost during iteration %d: %s", iteration + 1, ctx_err)
                    iteration_successful = False
                finally:
                    if iteration_successful:
                        self.pipeline_state.complete_iteration()
                    self.end_session()

                if not iteration_successful:
                    continue

                iteration += 1
                if iteration >= MAX_ITERATIONS:
                    break

                human_delay()
                if iteration % 5 == 0:
                    time.sleep(random.uniform(10, 30))

            final_status = self.link_extractor.get_status_summary()
            logger.info(
                "Final link status after %d iterations: %d downloaded, %d failed, %d pending out of %d total",
                iteration,
                final_status['downloaded'],
                final_status['failed'],
                final_status['pending'],
                final_status['total'],
            )

            logger.info("Press Enter to close...")
            input()
            return True

        except Exception as e:
            logger.error(f"Execution error: {str(e)}")
            return False

        finally:
            self.close()
    
    def close(self):
        """Close browser and clean up resources."""
        if getattr(self.document_handler, "shutdown", None):
            try:
                self.document_handler.shutdown()
            except Exception:  # noqa: BLE001
                pass
        if self.navigator:
            self.navigator.close()


def main():
    """Main entry point for the application."""
    import argparse
    from logger import set_debug_mode, set_quiet_mode
    
    # Parse command line arguments
    parser = argparse.ArgumentParser(description='Court document scraper')
    parser.add_argument('--debug', action='store_true', help='Enable debug logging')
    parser.add_argument('--quiet', action='store_true', help='Reduce logging output')
    parser.add_argument('--reset-links', action='store_true', help='Reset link status tracking')
    args = parser.parse_args()
    
    # Set log level based on arguments
    if args.debug:
        set_debug_mode()
    elif args.quiet:
        set_quiet_mode()
    
    # Initialize processor
    processor = CourtDataProcessor()
    
    # Reset link tracking if requested
    if args.reset_links:
        processor.link_extractor.reset_processed_links()
        logger.info("Link status tracking has been reset")
    
    # Run the processor
    processor.run()


if __name__ == "__main__":
    main() 
