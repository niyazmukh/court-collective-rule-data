"""
Excel export handler for grid data.
"""

import os
import pandas as pd
from logger import logger
from constants import (
    FILE_PREFIX_GRID,
    FILE_EXTENSION_EXCEL
)

class GridExcelHandler:
    """Handles exporting grid data to Excel format."""
    
    def __init__(self):
        """Initialize the Excel handler."""
        self.grid_data_filename = f"{FILE_PREFIX_GRID}{FILE_EXTENSION_EXCEL}"
    
    def save_to_excel(self, df, date_range=None):
        """
        Save DataFrame to Excel file, appending to existing data if the file exists.
        
        Args:
            df: DataFrame with extracted data
            date_range: Date range string for the 'Search Date Range' column
            
        Returns:
            str: Path to the saved file
        """
        filepath = self.grid_data_filename
        
        # Add date range column if needed
        if date_range and 'Search Date Range' not in df.columns:
            df['Search Date Range'] = date_range.replace('_to_', ' to ')
        
        # Remove duplicates in the new data
        df = df.drop_duplicates()
        
        # Append to existing file if it exists
        if os.path.exists(filepath):
            try:
                existing_df = pd.read_excel(filepath)
                logger.info(f"Found existing grid data file with {len(existing_df)} rows")
                
                # Identify common columns for deduplication
                common_cols = list(set(df.columns) & set(existing_df.columns))
                if 'Search Date Range' in common_cols:
                    common_cols.remove('Search Date Range')
                
                # Convert common columns to string for comparison
                for col in common_cols:
                    df[col] = df[col].astype("string").fillna("")
                    existing_df[col] = existing_df[col].astype("string").fillna("")
                
                # Combine and deduplicate
                combined_df = pd.concat([existing_df, df], ignore_index=True)
                before_count = len(combined_df)
                if common_cols:
                    combined_df = combined_df.drop_duplicates(subset=common_cols, keep='first')
                else:
                    combined_df = combined_df.drop_duplicates(keep='first')
                
                logger.info(f"Removed {before_count - len(combined_df)} duplicate rows")
                combined_df.to_excel(filepath, index=False)
                logger.info(f"Updated grid data file now contains {len(combined_df)} rows")
                return filepath
                
            except Exception as e:
                logger.error(f"Error updating existing file: {str(e)}")
        
        # Save as new file if append fails or file doesn't exist
        df.to_excel(filepath, index=False)
        logger.info(f"Created new grid data file with {len(df)} rows")
        return filepath 
