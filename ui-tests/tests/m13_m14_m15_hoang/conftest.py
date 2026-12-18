import base64
import json
import os
import struct
import time
import uuid
import zlib
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv
import pytest
from pytest_html import extras as html_extras
import requests
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait
from webdriver_manager.chrome import ChromeDriverManager

REPO_ROOT = Path(__file__).resolve().parents[3]
load_dotenv(REPO_ROOT / ".env")

FRONTEND_URL = os.getenv("FRONTEND_URL", "https://ecommerce-frontend-one-kappa.vercel.app").rstrip("/")
ADMIN_URL = os.getenv("ADMIN_URL", "https://admin-panel-chi-sepia.vercel.app").rstrip("/")
BACKEND_URL = (os.getenv("BACKEND_URL") or os.getenv("TEST_BASE_URL") or "https://ecommerce-backend-ten-gold.vercel.app").rstrip("/")
ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "")

BASE_DIR = Path(__file__).resolve().parent
ASSETS_DIR = BASE_DIR / "assets"
REPORTS_DIR = BASE_DIR / "reports"
SCREENSHOTS_DIR = REPORTS_DIR / "screenshots"

ASSETS_DIR.mkdir(parents=True, exist_ok=True)
SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)


def _make_png(path: Path, rgba=(220, 80, 120, 255), width=64, height=64) -> Path:
    """Create a minimal valid RGBA PNG file using stdlib only."""
    if path.exists():
        return path

    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack("!I", len(data)) + tag + data + struct.pack("!I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    raw_row = b"\x00" + bytes(rgba) * width
    raw_data = raw_row * height
    ihdr = struct.pack("!IIBBBBB", width, height, 8, 6, 0, 0, 0)
    idat = zlib.compress(raw_data, 9)
    png_bytes = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", idat) + chunk(b"IEND", b"")
    path.write_bytes(png_bytes)
    return path


def ensure_test_assets():
    colors = [
        ("test_img_1.png", (215, 70, 110, 255)),
        ("test_img_2.png", (70, 140, 215, 255)),
        ("test_img_3.png", (70, 180, 120, 255)),
        ("test_img_4.png", (230, 165, 60, 255)),
    ]
    paths = {}
    for name, rgba in colors:
        paths[name] = str(_make_png(ASSETS_DIR / name, rgba=rgba))
    txt_path = ASSETS_DIR / "invalid_file.txt"
    if not txt_path.exists():
        txt_path.write_text("This is not an image file.", encoding="utf-8")
    paths["invalid_file.txt"] = str(txt_path)
    return paths


TEST_ASSETS = ensure_test_assets()
_CHROMEDRIVER_PATH = None


def _get_chromedriver_path() -> str:
    global _CHROMEDRIVER_PATH
    if _CHROMEDRIVER_PATH is None:
        cached = sorted(Path.home().glob(".wdm/drivers/chromedriver/**/chromedriver"))
        if cached:
            _CHROMEDRIVER_PATH = str(cached[-1])
        else:
            _CHROMEDRIVER_PATH = ChromeDriverManager().install()
    return _CHROMEDRIVER_PATH


def create_chrome_driver(width=1440, height=900, mobile=False) -> webdriver.Chrome:
    opts = Options()
    opts.add_argument("--headless=new")
    opts.add_argument("--no-sandbox")
    opts.add_argument("--disable-dev-shm-usage")
    opts.add_argument("--disable-gpu")
    opts.add_argument(f"--window-size={width},{height}")
    opts.set_capability("goog:loggingPrefs", {"browser": "ALL"})
    service = Service(executable_path=_get_chromedriver_path())
    driver = webdriver.Chrome(service=service, options=opts)
    driver.set_page_load_timeout(30)
    driver.implicitly_wait(2)
    return driver


def wait_for_toast(driver, text_substring=None, timeout=15):
    wait = WebDriverWait(driver, timeout, poll_frequency=0.15)
    toast_el = wait.until(EC.visibility_of_element_located((By.CSS_SELECTOR, ".Toastify__toast")))
    if text_substring:
        wait.until(
            lambda d: any(
                text_substring in el.text
                for el in d.find_elements(By.CSS_SELECTOR, ".Toastify__toast")
                if el.is_displayed()
            )
        )
    all_toasts = [el.text for el in driver.find_elements(By.CSS_SELECTOR, ".Toastify__toast") if el.is_displayed()]
    return " | ".join(all_toasts) or toast_el.text


def dismiss_toasts(driver):
    driver.execute_script(
        "document.querySelectorAll('.Toastify__toast').forEach(el => el.remove());"
    )


def admin_login_ui(driver):
    driver.get(ADMIN_URL)
    wait = WebDriverWait(driver, 15)
    email_el = wait.until(EC.visibility_of_element_located((By.ID, "admin-email-input")))
    email_el.clear()
    email_el.send_keys(ADMIN_EMAIL)
    pw_el = driver.find_element(By.ID, "admin-password-input")
    pw_el.clear()
    pw_el.send_keys(ADMIN_PASSWORD)
    driver.find_element(By.ID, "admin-login-submit-btn").click()
    wait.until(EC.visibility_of_element_located((By.ID, "admin-home-overview")))
    dismiss_toasts(driver)


def admin_login_token_via_api() -> str:
    res = requests.post(
        f"{BACKEND_URL}/api/user/admin",
        json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD},
        timeout=15,
    )
    data = res.json()
    assert data.get("success") is True, f"Admin API login failed: {data}"
    return data["token"]


def register_temp_user(prefix="autotest"):
    uid = uuid.uuid4().hex[:8]
    email = f"{prefix}_{uid}@unikclo-test.vn"
    password = "TestPassword123!"
    name = f"Auto Tester {uid}"
    res = requests.post(
        f"{BACKEND_URL}/api/user/register",
        json={"name": name, "email": email, "password": password},
        timeout=15,
    )
    data = res.json()
    assert data.get("success") is True, f"Temp user register failed: {data}"
    return {"name": name, "email": email, "password": password, "token": data["token"]}


def frontend_login_with_token(driver, token: str, path: str = "/"):
    driver.get(f"{FRONTEND_URL}/")
    WebDriverWait(driver, 15).until(lambda d: d.execute_script("return document.readyState") == "complete")
    driver.execute_script("localStorage.setItem('token', arguments[0]);", token)
    driver.get(f"{FRONTEND_URL}{path}")
    WebDriverWait(driver, 15).until(lambda d: d.execute_script("return document.readyState") == "complete")


def wait_for_cart_count(driver, expected_count: str, timeout: int = 20):
    WebDriverWait(driver, timeout).until(
        lambda d: d.find_element(By.ID, "nav-cart-count").text.strip() == str(expected_count)
    )


def inject_empty_api_mock(driver, url_substring: str, json_payload: dict):
    """Intercept matching XHR requests in browser before navigation so live DB is untouched."""
    payload_str = json.dumps(json_payload)
    script = f"""
    (function() {{
        const origOpen = XMLHttpRequest.prototype.open;
        const origSend = XMLHttpRequest.prototype.send;
        XMLHttpRequest.prototype.open = function(method, url) {{
            this.__mockUrl = url;
            return origOpen.apply(this, arguments);
        }};
        XMLHttpRequest.prototype.send = function() {{
            if (this.__mockUrl && this.__mockUrl.includes({json.dumps(url_substring)})) {{
                const xhr = this;
                setTimeout(() => {{
                    Object.defineProperty(xhr, 'readyState', {{ value: 4, configurable: true }});
                    Object.defineProperty(xhr, 'status', {{ value: 200, configurable: true }});
                    Object.defineProperty(xhr, 'responseText', {{ value: {json.dumps(payload_str)}, configurable: true }});
                    Object.defineProperty(xhr, 'response', {{ value: {json.dumps(payload_str)}, configurable: true }});
                    if (typeof xhr.onreadystatechange === 'function') xhr.onreadystatechange();
                    xhr.dispatchEvent(new Event('load'));
                    xhr.dispatchEvent(new Event('loadend'));
                }}, 30);
                return;
            }}
            return origSend.apply(this, arguments);
        }};
    }})();
    """
    driver.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument", {"source": script})


def set_network_offline(driver, offline: bool):
    driver.execute_cdp_cmd("Network.enable", {})
    driver.execute_cdp_cmd(
        "Network.emulateNetworkConditions",
        {
            "offline": offline,
            "latency": 0,
            "downloadThroughput": 0 if offline else -1,
            "uploadThroughput": 0 if offline else -1,
        },
    )


@pytest.fixture(scope="session")
def created_product_tracker():
    """Tracks [AUTO_TEST] product IDs created during the run and soft-deletes them at session end."""
    product_ids = []
    yield product_ids
    if not product_ids:
        return
    try:
        token = admin_login_token_via_api()
        for pid in set(product_ids):
            requests.post(
                f"{BACKEND_URL}/api/product/remove",
                json={"id": pid},
                headers={"token": token},
                timeout=15,
            )
    except Exception as exc:
        print(f"[Cleanup warning] Could not clean up test products: {exc}")


@pytest.fixture
def driver():
    drv = create_chrome_driver()
    yield drv
    drv.quit()


@pytest.fixture
def admin_driver():
    drv = create_chrome_driver()
    admin_login_ui(drv)
    yield drv
    drv.quit()


@pytest.fixture
def second_driver():
    drv = create_chrome_driver()
    yield drv
    drv.quit()


@pytest.hookimpl(tryfirst=True, hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()

    if report.when == "call" and report.failed:
        extra = getattr(report, "extras", [])
        driver_fixtures = []
        for fname in ("driver", "admin_driver", "second_driver"):
            drv = item.funcargs.get(fname)
            if drv is not None:
                driver_fixtures.append((fname, drv))

        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_name = item.name.replace("[", "_").replace("]", "").replace("/", "_")

        for fname, drv in driver_fixtures:
            shot_name = f"FAIL_{safe_name}_{fname}_{ts}.png"
            shot_path = SCREENSHOTS_DIR / shot_name
            try:
                drv.save_screenshot(str(shot_path))
                img_b64 = base64.b64encode(shot_path.read_bytes()).decode("ascii")
                extra.append(html_extras.image(img_b64, mime_type="image/png"))
                extra.append(html_extras.text(f"[{fname}] URL: {drv.current_url}\nSaved: {shot_path}"))
            except Exception as exc:
                extra.append(html_extras.text(f"[{fname}] Screenshot failed: {exc}"))

        report.extras = extra
