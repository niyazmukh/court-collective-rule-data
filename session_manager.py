"""
Session management utilities for human-like browsing.
This module manages realistic browser sessions, cookies, and navigation patterns.
"""
import time
import random
import json
from datetime import datetime, timedelta
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

from logger import logger
from config import CONFIG

class SessionManager:
    """Manages realistic browser sessions to mimic human behavior."""
    
    def __init__(self, driver):
        self.driver = driver
        self.session_start_time = None
        self.session_id = None
        self.request_count = 0
        self.last_request_time = None
        self.visited_pages = []
        
    def start_session(self):
        """Start a new realistic browsing session."""
        self.session_start_time = time.time()
        self.request_count = 0
        self.last_request_time = time.time()
        self.visited_pages = []
        
        # Add realistic session initialization
        self._realistic_page_load_behavior()
        
        # Add some initial navigation to make it look like a real user
        self._add_realistic_navigation()
        
        logger.info("New realistic session started")
        
    def _realistic_page_load_behavior(self):
        """Simulate realistic page load behavior with JavaScript execution."""
        try:
            # Simulate that JavaScript has run and loaded content
            self.driver.execute_script("""
                // Simulate window.performance timing data
                if (!window.performance) {
                    window.performance = {
                        timing: {
                            navigationStart: Date.now() - Math.random() * 5000,
                            loadEventEnd: Date.now() - Math.random() * 3000,
                            domContentLoadedEventEnd: Date.now() - Math.random() * 2000
                        }
                    };
                }
                
                // Simulate mouse movement and user interaction tracking
                window.hasInteracted = true;
                window.lastInteraction = Date.now();
            """)
        except:
            pass  # If script fails, continue without error
    
    def _add_realistic_navigation(self):
        """Add realistic navigation elements like a human would do."""
        # Sometimes wait on the main page before navigating to search
        if random.random() < 0.4:  # 40% chance
            # Wait on main page as if browsing
            duration = random.uniform(2, 8)
            time.sleep(duration)
            
        # Sometimes scroll or perform other actions before the main task
        if random.random() < 0.3:  # 30% chance
            try:
                body = self.driver.find_element(By.TAG_NAME, "body")
                self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", body)
                time.sleep(random.uniform(0.5, 1.5))
            except:
                pass
    
    def register_request(self):
        """Register a request and add realistic delays."""
        current_time = time.time()
        self.request_count += 1
        
        # Add realistic request spacing based on user behavior
        if self.last_request_time:
            elapsed = current_time - self.last_request_time
            
            # Ensure realistic timing between requests
            min_wait = random.uniform(1, 4)  # At least 1-4 seconds between requests
            
            if elapsed < min_wait:
                # Wait to make it realistic
                time.sleep(min_wait - elapsed)
        
        self.last_request_time = time.time()
        
        # Add some random behavior occasionally during session
        if self.request_count % random.randint(5, 15) == 0:  # Every 5-15 requests
            self._add_session_variety()
    
    def _add_session_variety(self):
        """Add variety to the session to make it more human-like."""
        try:
            # Sometimes scroll the page
            if random.random() < 0.5:
                self.driver.execute_script(f"window.scrollTo(0, {random.randint(100, 500)});")
                time.sleep(random.uniform(0.1, 0.5))
                
            # Sometimes move mouse (if possible)
            if random.random() < 0.3:
                try:
                    from selenium.webdriver.common.action_chains import ActionChains
                    actions = ActionChains(self.driver)
                    actions.move_by_offset(random.randint(-50, 50), random.randint(-50, 50))
                    actions.perform()
                    time.sleep(random.uniform(0.1, 0.3))
                except:
                    pass
        except:
            pass  # Continue if session variety fails
    
    def should_refresh_session(self):
        """Check if session should be refreshed based on duration."""
        if self.session_start_time:
            session_duration = time.time() - self.session_start_time
            # Sessions typically last 15-60 minutes for human users
            max_duration = random.uniform(900, 3600)  # 15-60 minutes
            return session_duration > max_duration
        return False

def simulate_initial_browsing(driver):
    """Simulate initial browsing behavior before main task."""
    try:
        # Wait random time on initial page (like a real user would)
        initial_wait = random.uniform(3, 10)
        time.sleep(initial_wait)
        
        # Sometimes scroll or interact with the page initially
        if random.random() < 0.4:
            # Scroll down a bit
            driver.execute_script("window.scrollTo(0, 300);")
            time.sleep(random.uniform(0.5, 1.5))
        
        # Sometimes move mouse around (like looking at the page)
        if random.random() < 0.2:
            try:
                from selenium.webdriver.common.action_chains import ActionChains
                actions = ActionChains(driver)
                actions.move_by_offset(random.randint(-100, 100), random.randint(-100, 100))
                actions.perform()
            except:
                pass
                
    except Exception as e:
        logger.debug(f"Initial browsing simulation error: {e}")