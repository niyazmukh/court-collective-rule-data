"""
Human-like behavior utilities for web automation.
This module provides functions that simulate human-like browsing patterns.
"""
import random
import time
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC


def human_sleep(min_time=0.5, max_time=2.0):
    """
    Sleep for a human-like amount of time.
    """
    sleep_time = random.uniform(min_time, max_time)
    time.sleep(sleep_time)


def human_delay():
    """
    Add a human-like delay with some variation to mimic thinking time.
    """
    # Mimic different types of human behavior:
    # 30% of the time: short delay
    # 50% of the time: medium delay
    # 20% of the time: longer delay
    choice = random.random()
    if choice < 0.3:
        time.sleep(random.uniform(0.3, 0.8))
    elif choice < 0.8:
        time.sleep(random.uniform(0.8, 1.5))
    else:
        time.sleep(random.uniform(1.5, 3.0))


def human_like_scroll(driver, min_pixels=50, max_pixels=300):
    """
    Perform human-like scrolling with random speed and pauses.
    """
    pixels = random.randint(min_pixels, max_pixels)
    current_position = driver.execute_script("return window.pageYOffset;")
    target_position = current_position + pixels

    # Scroll in chunks with random pauses
    steps = random.randint(3, 8)
    for i in range(steps):
        partial_scroll = pixels * (i + 1) // steps - pixels * i // steps
        driver.execute_script(f"window.scrollBy(0, {partial_scroll});")
        time.sleep(random.uniform(0.05, 0.2))

    # Final adjustment to exact position
    current = driver.execute_script("return window.pageYOffset;")
    if current != target_position:
        driver.execute_script(f"window.scrollTo(0, {target_position});")


def human_like_mouse_move(driver, element):
    """
    Move mouse to element with human-like motion.
    """
    try:
        # Move mouse to random points around the element first
        actions = ActionChains(driver)

        # Get element location
        location = element.location_once_scrolled_into_view
        size = element.size

        # Add some random movement around the element
        random_offset_x = random.randint(-10, 10)
        random_offset_y = random.randint(-10, 10)

        # Move to element with some human imprecision
        actions.move_to_element_with_offset(element,
                                         size['width'] // 2 + random_offset_x,
                                         size['height'] // 2 + random_offset_y)
        actions.perform()

        # Small pause after moving
        time.sleep(random.uniform(0.1, 0.3))
    except:
        # If the advanced movement fails, use simple mouse move
        ActionChains(driver).move_to_element(element).perform()


def random_browsing_behavior(driver):
    """
    Perform random browsing-like actions to appear more human-like.
    """
    actions = ActionChains(driver)

    # Sometimes scroll randomly
    if random.random() < 0.3:  # 30% chance
        human_like_scroll(driver, min_pixels=20, max_pixels=150)

    # Sometimes move mouse around (like looking at the page)
    if random.random() < 0.2:  # 20% chance
        try:
            # Move to random position on the page
            actions.move_by_offset(random.randint(-100, 100), random.randint(-100, 100))
            actions.perform()
            time.sleep(random.uniform(0.1, 0.4))
        except:
            pass

    # Sometimes pause longer (like reading)
    if random.random() < 0.15:  # 15% chance
        time.sleep(random.uniform(1.0, 3.0))


def human_typing(element, text, min_delay=0.05, max_delay=0.2):
    """
    Type text with human-like delays between keystrokes.
    """
    for char in text:
        element.send_keys(char)
        time.sleep(random.uniform(min_delay, max_delay))


def realistic_page_load_wait(driver, timeout=10, allow_random_browse=True):
    """
    Wait for page to load with realistic human behavior.
    """
    try:
        WebDriverWait(driver, timeout).until(
            lambda d: d.execute_script('return document.readyState') == 'complete'
        )
        # After page loads, maybe do some random browsing behavior
        if allow_random_browse and random.random() < 0.4:  # 40% chance
            random_browsing_behavior(driver)
    except:
        # If the long wait fails, just wait for a moment
        time.sleep(random.uniform(0.5, 1.5))


def random_error_simulation():
    """
    Sometimes make 'mistakes' like humans do (e.g., miss-click).
    Returns True if a mistake should be simulated.
    """
    # 5% chance of making a small mistake before correcting it
    return random.random() < 0.05


def simulate_typing_mistakes(element, text, error_rate=0.1):
    """
    Simulate human-like typing with occasional mistakes and corrections.
    """
    for i, char in enumerate(text):
        # Occasionally make a mistake
        if random.random() < error_rate:
            # Type a wrong character
            wrong_char = random.choice('abcdefghijklmnopqrstuvwxyz')
            element.send_keys(wrong_char)
            time.sleep(random.uniform(0.1, 0.3))  # Pause like noticing the mistake

            # Backspace to correct
            element.send_keys('\b')  # Backspace
            time.sleep(random.uniform(0.1, 0.2))  # Pause before typing correct char

        element.send_keys(char)
        time.sleep(random.uniform(0.05, 0.15))


def simulate_reading_behavior(driver, min_time=1.0, max_time=5.0):
    """
    Simulate human reading behavior by pausing and occasionally scrolling.
    """
    total_pause = random.uniform(min_time, max_time)
    elapsed = 0

    while elapsed < total_pause:
        pause_chunk = min(random.uniform(0.5, 1.5), total_pause - elapsed)
        time.sleep(pause_chunk)
        elapsed += pause_chunk

        # Occasionally scroll while "reading"
        if random.random() < 0.3:  # 30% chance
            human_like_scroll(driver, min_pixels=20, max_pixels=100)
