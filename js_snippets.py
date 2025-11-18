"""
JavaScript code snippets used across the application.
This file centralizes all JavaScript code used for DOM manipulation and data extraction.
"""

# JavaScript to extract document links from the grid
EXTRACT_DOCUMENT_LINKS = """
try {
    // Find all link elements with '__doPostBack' in the grid
    const grid = document.getElementById(arguments[0]);
    if (!grid) return [];
    
    const links = grid.querySelectorAll('a[href*="__doPostBack"]');
    const results = [];
    
    for (let i = 0; i < links.length; i++) {
        const href = links[i].getAttribute('href');
        if (!href) continue;
        
        // Extract parts from href like: javascript:__doPostBack("Control","Args")
        let match;
        
        // Try double quotes pattern first
        match = href.match(/__doPostBack\\("([^"]+)","([^"]+)"\\)/);
        
        // If no match, try single quotes pattern
        if (!match || match.length < 3) {
            match = href.match(/__doPostBack\\('([^']+)','([^']+)'\\)/);
        }
        
        if (!match || match.length < 3) continue;
        
        // Focus primarily on document-related links
        const control = match[1];
        // Primary selector match - align with Python-side selector
        if (control.includes('btnDocument')) {
            results.push({
                id: match[2],
                postback_args: match[1] + ',' + match[2]
            });
        }
        
        /* Commented out to match Python-side logic
        // Secondary selectors (decisions, etc.)
        else if (control.includes('btnDecision')) {
            results.push({
                id: match[2],
                postback_args: match[1] + ',' + match[2]
            });
        }
        */
    }
    
    console.log('Found ' + results.length + ' document links via JavaScript');
    return results;
} catch(e) {
    console.error('Error extracting links via JS:', e);
    return [];
}
"""

# JavaScript to trigger a postback
TRIGGER_POSTBACK = """
__doPostBack(arguments[0], arguments[1]);
"""

# JavaScript to expand all rows in the grid
EXPAND_ALL_GRID_ROWS = """
function expandedAllRow(isExpand) {
  const gridDiv = document.querySelector('#' + arguments[0]);
  if (gridDiv && gridDiv.__ngContext__ && gridDiv.__ngContext__[1] && gridDiv.__ngContext__[1].api){
      const gridApi = gridDiv.__ngContext__[1].api
      gridApi.forEachNode(function (node) {
        node.setExpanded(isExpand);
      });
      gridApi.onGroupExpandedOrCollapsed();
  }
}
expandedAllRow(true); // Expand all
""" 