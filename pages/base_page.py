from __future__ import annotations

import warnings
from pathlib import Path
from typing import Iterable
from uuid import uuid4

from selenium.common.exceptions import TimeoutException, WebDriverException
from selenium.webdriver import ActionChains, Keys, Remote
from selenium.webdriver.common.by import By
from selenium.webdriver.remote.webelement import WebElement
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.select import Select
from selenium.webdriver.support.ui import WebDriverWait


class BasePage:
    """Shared Selenium primitives with explicit waits and readable assertions."""

    def __init__(self, driver: Remote, base_url: str, timeout: int = 12) -> None:
        self.driver = driver
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def open(self, path: str = "") -> None:
        self.driver.get(f"{self.base_url}/{path.lstrip('/')}")

    @property
    def current_url(self) -> str:
        return self.driver.current_url

    @property
    def title(self) -> str:
        return self.driver.title

    def wait_visible(self, locator: tuple[str, str]) -> WebElement:
        return WebDriverWait(self.driver, self.timeout).until(EC.visibility_of_element_located(locator))

    def wait_present(self, locator: tuple[str, str]) -> WebElement:
        return WebDriverWait(self.driver, self.timeout).until(EC.presence_of_element_located(locator))

    def wait_clickable(self, locator: tuple[str, str]) -> WebElement:
        return WebDriverWait(self.driver, self.timeout).until(EC.element_to_be_clickable(locator))

    def wait_invisible(self, locator: tuple[str, str]) -> bool:
        return WebDriverWait(self.driver, self.timeout).until(EC.invisibility_of_element_located(locator))

    def wait_text(self, locator: tuple[str, str], expected_text: str) -> bool:
        return WebDriverWait(self.driver, self.timeout).until(
            EC.text_to_be_present_in_element(locator, expected_text)
        )

    def wait_url_contains(self, fragment: str) -> bool:
        return WebDriverWait(self.driver, self.timeout).until(EC.url_contains(fragment))

    def click(self, locator: tuple[str, str]) -> None:
        self.wait_clickable(locator).click()

    def click_to_load_page(self, locator: tuple[str, str], fallback_after: float = 5) -> None:
        """Click a control that loads a new page, and wait until the old page is gone.

        Two problems made the login, logout and upload checks fail intermittently.
        Reading the URL or a heading straight after the click could still see the
        page being left, so this waits for the old document to be replaced.

        On the site under test, a real mouse click on the Logout link sometimes
        starts no navigation at all. Measured on 2026-12-09 in fresh Chrome
        sessions at this suite's 1440x1000 window: 7 of 40 clicks did nothing, while
        the link was in place, uncovered and pointing at /logout, and a JavaScript
        click on the same link navigated every time. That is a defect in the demo
        site, not in the code under test here, so the check falls back to a
        JavaScript click and says so in a warning rather than failing or hiding it.
        """
        token = uuid4().hex
        self.driver.execute_script("window.__beforeClick = arguments[0];", token)

        def page_replaced(driver: Remote) -> bool:
            return driver.execute_script("return window.__beforeClick;") != token

        element = self.wait_clickable(locator)
        element.click()
        try:
            WebDriverWait(self.driver, fallback_after, ignored_exceptions=(WebDriverException,)).until(page_replaced)
            return
        except TimeoutException:
            warnings.warn(
                f"A real click on {locator[1]!r} started no navigation within {fallback_after}s; "
                "used a JavaScript click instead (known intermittent defect on the site under test).",
                stacklevel=2,
            )
            self.driver.execute_script("arguments[0].click();", element)
        WebDriverWait(self.driver, self.timeout, ignored_exceptions=(WebDriverException,)).until(page_replaced)

    def type(self, locator: tuple[str, str], value: str, clear: bool = True) -> None:
        element = self.wait_visible(locator)
        if clear:
            element.clear()
        element.send_keys(value)

    def press(self, locator: tuple[str, str], key: str | Keys) -> None:
        self.wait_visible(locator).send_keys(key)

    def text_of(self, locator: tuple[str, str]) -> str:
        return self.wait_visible(locator).text.strip()

    def value_of(self, locator: tuple[str, str]) -> str:
        return self.wait_visible(locator).get_attribute("value") or ""

    def find_all(self, locator: tuple[str, str]) -> list[WebElement]:
        self.wait_present(locator)
        return list(self.driver.find_elements(*locator))

    def is_visible(self, locator: tuple[str, str]) -> bool:
        try:
            return self.wait_visible(locator).is_displayed()
        except TimeoutException:
            return False

    def select_by_visible_text(self, locator: tuple[str, str], text: str) -> None:
        Select(self.wait_visible(locator)).select_by_visible_text(text)

    def selected_text(self, locator: tuple[str, str]) -> str:
        return Select(self.wait_visible(locator)).first_selected_option.text.strip()

    def select_options(self, locator: tuple[str, str]) -> list[str]:
        return [option.text.strip() for option in Select(self.wait_visible(locator)).options]

    def hover(self, element: WebElement) -> None:
        ActionChains(self.driver).move_to_element(element).perform()

    def upload_file(self, locator: tuple[str, str], file_path: Path) -> None:
        self.wait_present(locator).send_keys(str(file_path.resolve()))

    def switch_to_newest_window(self, existing_handles: Iterable[str]) -> None:
        WebDriverWait(self.driver, self.timeout).until(
            lambda d: len(set(d.window_handles) - set(existing_handles)) == 1
        )
        new_handle = (set(self.driver.window_handles) - set(existing_handles)).pop()
        self.driver.switch_to.window(new_handle)

    def body_text(self) -> str:
        return self.wait_visible((By.TAG_NAME, "body")).text
