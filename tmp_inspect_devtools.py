import os, re, time
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

from config import CONFIG
from logger import logger, set_info_mode
from webdriver_manager.chrome import ChromeDriverManager
from selenium import webdriver
from selenium.webdriver.chrome.service import Service as ChromeService
from selenium.webdriver.chrome.options import Options as ChromeOptions

# We'll still reuse helpers for waits and js
from search import CourtSearch
from browser_waits import wait_for_grid, wait_for_new_window, wait_for_page_load
from browser_utils import switch_to_new_tab, close_tab_and_return
from js_snippets import EXTRACT_DOCUMENT_LINKS, TRIGGER_POSTBACK
from download_manager import DownloadManager
from constants import GRID_ID, SAVE_BUTTON_ID, NOTEPAD_BUTTON_ID, RETURN_FOCUS_BUTTON_ID

set_info_mode()
# Force non-headless for network stability per site behavior
CONFIG['headless'] = False
CONFIG['downloads_dir'] = os.path.abspath(os.path.join(os.getcwd(), 'downloads'))
os.makedirs(CONFIG['downloads_dir'], exist_ok=True)

# Prepare Chrome with matching driver via webdriver-manager
chromedriver_path = ChromeDriverManager().install()
CONFIG['chromedriver_path'] = chromedriver_path

options = ChromeOptions()
if CONFIG.get('headless'):
    options.add_argument('--headless=new')
options.add_argument('--start-maximized')
options.add_argument('--disable-dev-shm-usage')
options.add_argument('--disable-gpu')
options.add_experimental_option('excludeSwitches', ['enable-logging'])
options.add_argument('--disable-popup-blocking')

prefs = {
    "download.default_directory": CONFIG['downloads_dir'],
    "download.prompt_for_download": False,
    "download.directory_upgrade": True,
    "plugins.always_open_pdf_externally": False,
    "safebrowsing.enabled": True
}
options.add_experimental_option("prefs", prefs)

service = ChromeService(executable_path=chromedriver_path)
driver = webdriver.Chrome(service=service, options=options)
driver.implicitly_wait(CONFIG.get('timeout', 10))

class _DummyNav:
    def _handle_error_page(self):
        return False

try:
    # Navigate
    url = CONFIG['url']
    driver.get(url)
    wait_for_page_load(driver)

    # Click into notepad
    def click_by_id(el_id):
        el = WebDriverWait(driver, CONFIG.get('timeout', 10)).until(EC.element_to_be_clickable((By.ID, el_id)))
        try:
            el.click()
        except Exception:
            driver.execute_script('arguments[0].scrollIntoView({block:"center"});', el)
            driver.execute_script('arguments[0].click();', el)

    click_by_id(NOTEPAD_BUTTON_ID)
    try:
        click_by_id(RETURN_FOCUS_BUTTON_ID)
    except Exception:
        pass

    # Search
    search = CourtSearch(driver, _DummyNav())
    search.set_date_range()
    search.click_search()
    wait_for_page_load(driver)

    # Save search results page source
    insp_dir = os.path.join('docs', 'inspections')
    os.makedirs(insp_dir, exist_ok=True)
    with open(os.path.join(insp_dir, 'page_search_results.html'), 'w', encoding='utf-8') as f:
        f.write(driver.page_source)

    if not wait_for_grid(driver, GRID_ID, silent=True):
        raise SystemExit('Grid not found after search')

    # Extract document links via JS
    js_links = driver.execute_script(EXTRACT_DOCUMENT_LINKS, GRID_ID)
    if not js_links:
        print('No document links found via JS')
        raise SystemExit(0)

    print(f'Found {len(js_links)} document links; trying first 2...')
    to_try = js_links[:2]

    dlm = DownloadManager()
    original_window = driver.current_window_handle

    for i, link in enumerate(to_try, 1):
        link_id = link.get('id') or 'unknown'
        control, _, args = (link.get('postback_args') or ',,').partition(',')
        print(f'Opening doc {i}: {link_id}')
        try:
            driver.execute_script(TRIGGER_POSTBACK, control, args)
            if not wait_for_new_window(driver, original_window, timeout=10):
                print('No new window opened')
                continue
            if not switch_to_new_tab(driver, original_window):
                print('Switch to new tab failed')
                continue

            # Save doc page source
            safe_id = re.sub(r'[^A-Za-z0-9_.-]+', '_', link_id)
            with open(os.path.join(insp_dir, f'doc_{safe_id}_page.html'), 'w', encoding='utf-8') as f:
                f.write(driver.page_source)

            # Click save button
            try:
                btn = WebDriverWait(driver, 8).until(EC.element_to_be_clickable((By.ID, SAVE_BUTTON_ID)))
                try:
                    btn.click()
                except Exception:
                    driver.execute_script('arguments[0].scrollIntoView({block:"center"});', btn)
                    driver.execute_script('arguments[0].click();', btn)
            except Exception as e:
                print(f'Save button not clickable: {e}')
                continue

            # Snapshot directory and wait for a completed download using the
            # same logic as the main pipeline.
            initial_files = dlm.get_directory_files()
            success, file_path, reason = dlm.wait_for_download_completion(
                initial_files=initial_files,
                timeout=60.0,
                check_interval=0.5,
            )

            if success and file_path:
                dlm.log_file_info(file_path, prefix_message='Downloaded file:')
                ok, validated = dlm.validate_downloaded_file(file_path, context=safe_id)
                print(f'Validation: {ok}, path: {validated}')
            else:
                print(f'No completed file found after waiting (reason={reason})')

        except Exception as e:
            print(f'Error processing link {link_id}: {e}')
            try:
                alert = driver.switch_to.alert
                alert.accept()
            except Exception:
                pass
        finally:
            try:
                close_tab_and_return(driver, original_window)
            except Exception:
                pass
finally:
    driver.quit()
