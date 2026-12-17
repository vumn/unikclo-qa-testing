import os
from pathlib import Path
import pytest
from dotenv import load_dotenv
from selenium import webdriver
from selenium.webdriver.chrome.options import Options

REPO_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(REPO_ROOT / ".env")


@pytest.fixture(scope="session")
def frontend_url():
    return os.getenv("FRONTEND_URL", "https://ecommerce-frontend-one-kappa.vercel.app").rstrip("/")


@pytest.fixture(scope="session")
def admin_url():
    return os.getenv("ADMIN_URL", "").rstrip("/")


@pytest.fixture(scope="session")
def api_base_url():
    return os.getenv("TEST_BASE_URL", "https://ecommerce-backend-ten-gold.vercel.app").rstrip("/")


@pytest.fixture(scope="function")
def driver():
    options = Options()
    if os.getenv("HEADLESS", "false").lower() == "true":
        options.add_argument("--headless=new")
    options.add_argument("--window-size=1440,900")
    browser = webdriver.Chrome(options=options)
    browser.implicitly_wait(5)
    yield browser
    browser.quit()

