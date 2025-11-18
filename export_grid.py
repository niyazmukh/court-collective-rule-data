import time
import pandas as pd
from datetime import datetime
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

from logger import logger
from config import CONFIG
from constants import (
    GRID_ID,
    DATE_COLUMN_HEBREW,
    DATE_FORMAT_GRID
)
from browser_waits import wait_for_grid
from util_date import format_date_for_filename, generate_filename, format_date_range_for_filename
from grid_excel_handler import GridExcelHandler
from session_manager import SessionManager

class CourtGridExtractor:
    """Extracts data from court document grid using direct JavaScript access."""
    
    def __init__(self, driver):
        """Initialize the extractor with a WebDriver instance."""
        self.driver = driver
        self._all_data = []  # Store data from all pages
        self.excel_handler = GridExcelHandler()
    
    def extract_grid_data(self, grid_id=GRID_ID):
        """Extract data directly from the grid using JavaScript."""
        if not wait_for_grid(self.driver, grid_id, silent=True):
            logger.error("Failed to find grid for data extraction")
            return None

        # Extract data
        data = self._extract_from_registry_grid()
        if not data or len(data) == 0:
            logger.warning("No data extracted from the grid")
            return None

        # Convert to DataFrame and sort
        df = pd.DataFrame(data)
        logger.info(f"Extracted {len(df)} rows, {len(df.columns)} columns")
        return self._sort_dataframe_by_date(df)
    
    def start_multi_page_extraction(self):
        """Start a new multi-page extraction process."""
        self._all_data = []
        logger.info("Starting multi-page data extraction")
    
    def add_current_page_to_extraction(self, grid_id=GRID_ID):
        """
        Extract data from current page and add to the multi-page collection.
        
        Returns:
            int: Number of rows extracted from this page, or 0 if none
        """
        try:
            data = self._extract_from_registry_grid()
            if not data or len(data) == 0:
                return 0
                
            self._all_data.extend(data)
            return len(data)
        except Exception as e:
            logger.error(f"Error adding current page to extraction: {str(e)}")
            return 0
    
    def finalize_multi_page_extraction(self, save_to_excel=True, date_range=None):
        """Finalize multi-page extraction by converting collected data to DataFrame."""
        if not self._all_data:
            logger.warning("No data to finalize in multi-page extraction")
            return None
            
        # Convert to DataFrame and sort
        df = self._sort_dataframe_by_date(pd.DataFrame(self._all_data))
        logger.info(f"Multi-page extraction complete: {len(df)} total rows from all pages")
        
        # Save to Excel if requested
        if save_to_excel:
            date_range = date_range or format_date_range_for_filename()
            df['Search Date Range'] = date_range.replace('_to_', ' to ')
            return self.excel_handler.save_to_excel(df, date_range=date_range)
            
        return df
    
    def _extract_from_registry_grid(self):
        """Extract data from representativeRegistryGrid variable.

        This implementation walks the DOM rows for the *current page* of the
        ag-Grid and then uses the grid API to read structured row data. For
        each visible row we also capture the document link IDs present in that
        row, so the resulting DataFrame can be joined to the document download
        pipeline via link_id.
        """
        script = """
        try {
            if (typeof representativeRegistryGrid === 'undefined' ||
                !representativeRegistryGrid.gridOptions ||
                !representativeRegistryGrid.gridOptions.api) {
                return null;
            }

            const gridRoot = document.getElementById(arguments[0]) || document;

            // Get the displayed columns to know what to extract
            const columnDefs = representativeRegistryGrid.gridOptions.columnApi
                .getAllDisplayedColumns()
                .map(col => ({
                    colId: col.colId,
                    headerName: col.colDef.headerName || col.colId
                }));

            const rowData = [];

            // Iterate over visible DOM rows for the current page. We rely on
            // ag-Grid's row-index attribute and then ask the grid API for the
            // corresponding row node, so we don't have to parse cell text.
            const rowEls = gridRoot.querySelectorAll('.ag-center-cols-container .ag-row');
            rowEls.forEach(rowEl => {
                const rowIndexAttr = rowEl.getAttribute('row-index');
                if (rowIndexAttr === null || rowIndexAttr === undefined) {
                    return;
                }
                const rowIndex = parseInt(rowIndexAttr, 10);
                if (isNaN(rowIndex)) {
                    return;
                }

                const node = representativeRegistryGrid.gridOptions.api.getDisplayedRowAtIndex(rowIndex);
                if (!node || !node.data) {
                    return;
                }

                const row = {};
                columnDefs.forEach(col => {
                    const value = node.data[col.colId];
                    row[col.headerName] = value !== undefined ? value : '';
                });

                // Collect document link IDs present in this row so we can
                // associate downloaded PDFs with grid metadata later.
                const linkEls = rowEl.querySelectorAll(
                    \"a[href*='CaseSearchViewGeneral1:btnDocument']\"
                );
                const linkIds = [];
                linkEls.forEach(a => {
                    const href = a.getAttribute('href') || '';
                    let match = href.match(/__doPostBack\\(\"([^\\\"]+)\",\"([^\\\"]+)\"\\)/);
                    if (!match || match.length < 3) {
                        match = href.match(/__doPostBack\\('([^']+)','([^']+)'\\)/);
                    }
                    if (!match || match.length < 3) {
                        return;
                    }
                    const args = match[2].replace(/&amp;/g, '&');
                    linkIds.push(args);
                });

                if (linkIds.length > 0) {
                    row['DocumentLinkIds'] = linkIds.join(';');
                } else {
                    row['DocumentLinkIds'] = '';
                }

                rowData.push(row);
            });

            return rowData;
        } catch (e) {
            console.error('Error extracting grid data:', e);
            return null;
        }
        """
        return self.driver.execute_script(script, GRID_ID)
    
    def _sort_dataframe_by_date(self, df):
        """Sort the DataFrame by date column if available."""
        if df is None or df.empty:
            return df
            
        # Try to sort by Hebrew date column
        date_column = DATE_COLUMN_HEBREW
        
        if date_column in df.columns:
            try:
                df[date_column] = pd.to_datetime(df[date_column], format=DATE_FORMAT_GRID, errors='coerce')
                return df.sort_values(by=date_column, ascending=False)
            except Exception as e:
                logger.debug(f"Failed to sort by {date_column}: {e}")
        
        return df
    
    def save_to_excel(self, df, date_range=None):
        """Save extracted data to Excel format."""
        return self.excel_handler.save_to_excel(df, date_range)
        
    def export_grid_data(self, grid_id=GRID_ID, start_offset=None, end_offset=None, days_back=None):
        """Extract and save grid data directly."""
        # Extract data from grid
        df = self.extract_grid_data(grid_id)
        if df is None:
            return None
            
        # Generate date range string for filename and tracking
        date_range = format_date_range_for_filename(
            start_offset=start_offset,
            end_offset=end_offset,
            days_back=days_back
        )
        
        # Save to Excel
        return self.excel_handler.save_to_excel(df, date_range=date_range) 
