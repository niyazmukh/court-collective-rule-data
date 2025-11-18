from selenium import webdriver
from selenium.webdriver.chrome.service import Service as ChromeService
from webdriver_manager.chrome import ChromeDriverManager

from config import CONFIG


def run_with_options(label: str, configure) -> None:
    """Helper to run Chrome with a given options configurator."""
    options = webdriver.ChromeOptions()
    configure(options)

    driver = webdriver.Chrome(
        service=ChromeService(ChromeDriverManager().install()),
        options=options,
    )
    try:
        driver.get("https://www.google.com")
        print(f"{label}:", driver.title)
    finally:
        driver.quit()


def try_case(label: str, configure) -> None:
    """Run a case but don't abort on failure."""
    from selenium.common.exceptions import WebDriverException

    try:
        run_with_options(label, configure)
    except WebDriverException as e:
        print(f"{label} FAILED: {e.__class__.__name__}: {e}")


def basic_ok() -> None:
    """Sanity check: minimal options should work."""
    run_with_options("basic_ok", lambda o: None)


def with_project_switches_only() -> None:
    """Only the command-line switches, no prefs."""

    def _configure(options: webdriver.ChromeOptions) -> None:
        if CONFIG["headless"]:
            options.add_argument("--headless")
        options.add_argument("--start-maximized")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--disable-gpu")
        options.add_experimental_option("excludeSwitches", ["enable-logging"])
        options.add_experimental_option("useAutomationExtension", False)
        options.add_argument("--disable-popup-blocking")
        options.add_argument("--disable-blink-features=AutomationControlled")

    run_with_options("with_project_switches_only", _configure)


def with_download_prefs_only() -> None:
    """Only the download prefs, no extra switches."""

    def _configure(options: webdriver.ChromeOptions) -> None:
        prefs = {
            "download.default_directory": CONFIG["downloads_dir"],
            "download.prompt_for_download": False,
            "download.directory_upgrade": True,
            "plugins.always_open_pdf_externally": False,
            "safebrowsing.enabled": True,
        }
        options.add_experimental_option("prefs", prefs)

    run_with_options("with_download_prefs_only", _configure)


def with_full_project_options() -> None:
    """Replicate navigator.py options to see which combination fails."""

    def _configure(options: webdriver.ChromeOptions) -> None:
        if CONFIG["headless"]:
            options.add_argument("--headless")

        options.add_argument("--start-maximized")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--disable-gpu")
        options.add_experimental_option("excludeSwitches", ["enable-logging"])
        options.add_experimental_option("useAutomationExtension", False)
        options.add_argument("--disable-popup-blocking")
        options.add_argument("--disable-blink-features=AutomationControlled")

        prefs = {
            "download.default_directory": CONFIG["downloads_dir"],
            "download.prompt_for_download": False,
            "download.directory_upgrade": True,
            "plugins.always_open_pdf_externally": False,
            "safebrowsing.enabled": True,
        }
        options.add_experimental_option("prefs", prefs)

    run_with_options("with_full_project_options", _configure)


def main() -> None:
    # First confirm the minimal case still works
    basic_ok()

    # Now exercise each switch individually to find the culprit(s)
    try_case("only_start_maximized", lambda o: o.add_argument("--start-maximized"))
    try_case(
        "only_disable_dev_shm",
        lambda o: o.add_argument("--disable-dev-shm-usage"),
    )
    try_case("only_disable_gpu", lambda o: o.add_argument("--disable-gpu"))
    try_case(
        "only_exclude_switches",
        lambda o: o.add_experimental_option(
            "excludeSwitches", ["enable-logging", "enable-automation"]
        ),
    )
    try_case(
        "exclude_enable_logging_only",
        lambda o: o.add_experimental_option("excludeSwitches", ["enable-logging"]),
    )
    try_case(
        "exclude_enable_automation_only",
        lambda o: o.add_experimental_option("excludeSwitches", ["enable-automation"]),
    )
    try_case(
        "only_use_automation_extension",
        lambda o: o.add_experimental_option("useAutomationExtension", False),
    )
    try_case(
        "only_disable_popup_blocking",
        lambda o: o.add_argument("--disable-popup-blocking"),
    )
    try_case(
        "only_disable_blink_automation",
        lambda o: o.add_argument("--disable-blink-features=AutomationControlled"),
    )

    # Combined cases can be invoked manually if needed:
    # with_project_switches_only()
    # with_download_prefs_only()
    # with_full_project_options()


if __name__ == "__main__":
    main()
