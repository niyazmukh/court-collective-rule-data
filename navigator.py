import os
from pathlib import Path

from selenium import webdriver
from selenium.webdriver.chrome.service import Service as ChromeService
from selenium.webdriver.chrome.options import Options as ChromeOptions
from selenium.webdriver.common.by import By
from webdriver_manager.chrome import ChromeDriverManager

from config import CONFIG
from logger import logger
from browser_waits import wait_for_element, wait_for_page_load, wait_for_animation
from constants import (
    NOTEPAD_BUTTON_ID,
    RETURN_FOCUS_BUTTON_ID,
    UNAUTHORIZED_ACTIVITY_HEBREW,
)
import random
from human_behavior import human_delay, random_browsing_behavior, realistic_page_load_wait
from session_manager import SessionManager, simulate_initial_browsing


class CourtNavigator:
    def __init__(self):
        self.driver = self._initialize_driver()
        self.session_manager = SessionManager(self.driver)
        self._court_navigation_count = 0

    def _build_chrome_service(self):
        """
        Resolve a ChromeDriver Service, preferring a configured path when valid.

        Additionally, route ChromeDriver's own verbose log output to
        ``logs/chromedriver.log`` so that "Chrome instance exited" errors can be
        diagnosed from a single place instead of relying only on Selenium's
        generic SessionNotCreatedException message.
        """
        manual_path = CONFIG.get("chromedriver_path")
        driver_path = None

        if manual_path:
            resolved = Path(str(manual_path)).expanduser()
            resolved = Path(os.path.expandvars(str(resolved)))
            if resolved.is_file():
                logger.info(f"Using ChromeDriver from CONFIG: {resolved}")
                driver_path = str(resolved)
            else:
                logger.warning(
                    f"Configured ChromeDriver path '{manual_path}' was not found. "
                    "Falling back to webdriver-manager."
                )

        if not driver_path:
            manager_path = ChromeDriverManager().install()
            logger.info(f"Using webdriver-manager ChromeDriver at {manager_path}")
            driver_path = manager_path

        # Ensure a dedicated ChromeDriver log exists so that low-level
        # launch failures (e.g. missing Chrome binary, version mismatch)
        # can be inspected when Selenium only reports "Chrome instance exited".
        os.makedirs("logs", exist_ok=True)
        chromedriver_log = os.path.join("logs", "chromedriver.log")

        return ChromeService(executable_path=driver_path, log_output=chromedriver_log)

    def _apply_stealth_settings(self, driver):
        """
        Apply best-effort tweaks to reduce obvious automation fingerprints.

        This does not guarantee undetectability, but it masks common signals
        such as navigator.webdriver, missing chrome object, and headless
        user-agent strings.
        """
        # User-Agent override for headless: remove the "Headless" token
        try:
            ua = driver.execute_script("return navigator.userAgent")
            if "Headless" in ua or "headless" in ua:
                clean_ua = ua.replace("Headless", "").replace("headless", "").strip()
                try:
                    driver.execute_cdp_cmd(
                        "Network.setUserAgentOverride",
                        {"userAgent": clean_ua},
                    )
                except Exception:
                    # Older Selenium/Chrome combos may not support this API
                    pass
        except Exception:
            pass

        # Patch common JS-detectable properties
        try:
            driver.execute_script(
                """
                try {
                    // Hide webdriver flag
                    Object.defineProperty(navigator, 'webdriver', {
                        get: () => undefined
                    });
                } catch (e) {}

                try {
                    // Provide realistic languages if none are present
                    if (!navigator.languages || navigator.languages.length === 0) {
                        Object.defineProperty(navigator, 'languages', {
                            get: () => ['he-IL', 'he', 'en-US', 'en']
                        });
                    }
                } catch (e) {}

                try {
                    // Some detection scripts expect window.chrome to exist
                    if (!window.chrome) {
                        window.chrome = { runtime: {} };
                    }
                } catch (e) {}

                try {
                    // Tweak permissions query for notifications to look normal
                    const originalQuery = window.navigator.permissions &&
                        window.navigator.permissions.query;
                    if (originalQuery) {
                        window.navigator.permissions.query = function (parameters) {
                            if (parameters && parameters.name === 'notifications') {
                                return Promise.resolve({ state: Notification.permission });
                            }
                            return originalQuery(parameters);
                        };
                    }
                } catch (e) {}
                """
            )
        except Exception:
            # Stealth tweaks are best-effort; failure should not break scraping
            pass

    def _initialize_driver(self):
        """Initialize Chrome WebDriver with optimized options."""
        options = ChromeOptions()
        if CONFIG['headless']:
            options.add_argument('--headless')

        # Add essential options
        options.add_argument('--start-maximized')
        options.add_argument('--disable-dev-shm-usage')
        options.add_argument('--disable-gpu')
        # NOTE: Excluding "enable-automation" causes Chrome 142 to exit
        # immediately with a SessionNotCreatedException on startup. Keeping
        # only "enable-logging" avoids the crash while still reducing noisy
        # console output.
        options.add_experimental_option('excludeSwitches', ['enable-logging'])
        options.add_experimental_option('useAutomationExtension', False)
        options.add_argument("--disable-popup-blocking")
        options.add_argument("--disable-blink-features=AutomationControlled")

        # Configure download preferences
        prefs = {
            "download.default_directory": CONFIG['downloads_dir'],
            "download.prompt_for_download": False,
            "download.directory_upgrade": True,
            "plugins.always_open_pdf_externally": False,
            "safebrowsing.enabled": True
        }
        options.add_experimental_option("prefs", prefs)

        driver = webdriver.Chrome(
            service=self._build_chrome_service(),
            options=options
        )

        # Best-effort reduction of obvious automation fingerprints
        self._apply_stealth_settings(driver)

        # Start with a normal-looking page instead of the default `data:,`
        # so the session resembles a real user opening the browser.
        warmup_url = CONFIG.get("warmup_url") or ""
        if warmup_url:
            try:
                driver.get(warmup_url)
                realistic_page_load_wait(driver, allow_random_browse=False)
                logger.info("Warm-up page loaded before court navigation")
            except Exception as e:
                logger.warning(f"Warm-up navigation failed: {e}")

        driver.implicitly_wait(CONFIG['timeout'])
        logger.info("WebDriver initialized")
        return driver

    def _handle_error_page(self):
        """Check for and handle error page."""
        if UNAUTHORIZED_ACTIVITY_HEBREW in self.driver.page_source:
            logger.warning("Unauthorized activity page detected, restarting navigation")
            self.driver.get(CONFIG["url"])
            wait_for_animation(1)
            return True
        return False

    def navigate_to_court(self):
        """Navigate to court website main page."""
        try:
            # Start the session and add initial human-like behavior
            self.session_manager.start_session()

            # Human-like delay before navigating
            human_delay()

            self.driver.get(CONFIG['url'])
            # Use realistic page load wait that simulates human behavior
            allow_random = self._court_navigation_count == 0 and CONFIG.get("enable_initial_browsing", True)
            realistic_page_load_wait(self.driver, allow_random_browse=allow_random)
            logger.info("Court website loaded")

            if allow_random:
                simulate_initial_browsing(self.driver)
                random_browsing_behavior(self.driver)

            self._court_navigation_count += 1
            return True
        except Exception as e:
            logger.exception("Navigation failed")
            return False

    def navigate_to_notepad(self):
        """Navigate to class action notepad."""
        human_delay()

        with wait_for_element(self.driver, By.ID, NOTEPAD_BUTTON_ID) as element:
            element.click()
            logger.info("Navigated to class action notepad")

            if self._handle_error_page():
                return self.navigate_to_notepad()

            human_delay()

            with wait_for_element(self.driver, By.ID, RETURN_FOCUS_BUTTON_ID) as button:
                button.click()

            return True

    def close(self):
        """Clean up resources."""
        if hasattr(self, 'driver') and self.driver:
            self.driver.quit()
            logger.info("Browser closed") 
