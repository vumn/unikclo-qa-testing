"""Các hằng số và hàm dùng chung cho tất cả file test."""
import os
import re

import requests
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

# Link web lấy từ file .env của nhóm, nếu không có thì dùng link mặc định
BASE_URL = os.getenv(
    "FRONTEND_URL", "https://ecommerce-frontend-one-kappa.vercel.app"
).rstrip("/")
API_URL = os.getenv(
    "TEST_BASE_URL", "https://ecommerce-backend-ten-gold.vercel.app"
).rstrip("/")
TIMEOUT = 20

# Tài khoản khách hàng dành riêng cho test (tự đăng ký nếu chưa có)
TEST_EMAIL = "auto.test.m09@example.com"
TEST_PASSWORD = "Test@12345"


def get_products():
    """Lấy danh sách sản phẩm đang bán từ API để so sánh với giao diện."""
    response = requests.get(API_URL + "/api/product/list", timeout=60)
    return response.json()["products"]


def wait_visible(driver, element_id):
    """Chờ phần tử có id này hiển thị rồi trả về phần tử đó."""
    return WebDriverWait(driver, TIMEOUT).until(
        EC.visibility_of_element_located((By.ID, element_id))
    )


def click(driver, element_id):
    """Chờ phần tử bấm được, cuộn tới giữa màn hình rồi bấm."""
    element = WebDriverWait(driver, TIMEOUT).until(
        EC.element_to_be_clickable((By.ID, element_id))
    )
    driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", element)
    element.click()


def wait_url(driver, path):
    """Chờ trình duyệt chuyển tới đúng đường dẫn."""
    WebDriverWait(driver, TIMEOUT).until(EC.url_to_be(BASE_URL + path))


def wait_text(driver, element_id, text):
    """Chờ phần tử có đúng nội dung text."""
    WebDriverWait(driver, TIMEOUT).until(
        lambda d: d.find_element(By.ID, element_id).text == text,
        f"#{element_id} không có nội dung '{text}'",
    )


def get_toast(driver):
    """Chờ toast hiện ra, lấy nội dung rồi bấm nút X để đóng toast."""
    wait = WebDriverWait(driver, TIMEOUT)
    toast = wait.until(
        EC.element_to_be_clickable((By.CSS_SELECTOR, ".Toastify__toast"))
    )
    text = toast.text
    # Chờ hiệu ứng hiện toast chạy xong thì mới bấm đóng được
    wait.until(lambda d: "Toastify--animate" not in toast.get_attribute("class"))
    toast.find_element(By.CSS_SELECTOR, ".Toastify__close-button").click()
    wait.until(EC.staleness_of(toast))
    return text


def set_mobile(driver):
    """Giả lập màn hình điện thoại 375 x 812."""
    driver.execute_cdp_cmd(
        "Emulation.setDeviceMetricsOverride",
        {"width": 375, "height": 812, "deviceScaleFactor": 1, "mobile": True},
    )


def get_texts(driver, css):
    """Lấy nội dung của tất cả phần tử khớp CSS trong 1 lệnh.

    Dùng JavaScript để không bị lỗi khi danh sách đang được vẽ lại.
    """
    return driver.execute_script(
        "return [...document.querySelectorAll(arguments[0])].map(e => e.textContent);",
        css,
    )


def get_names(driver, prefix):
    """Lấy tên các sản phẩm đang hiện. VD prefix: product-card, latest-product."""
    return get_texts(driver, f"p[id^='{prefix}-name-']")


def get_prices(driver, prefix):
    """Lấy giá dạng chữ của các sản phẩm đang hiện."""
    return get_texts(driver, f"p[id^='{prefix}-price-']")


def wait_api(driver, path):
    """Chờ trang web gọi xong một API. VD path: /api/product/list"""
    WebDriverWait(driver, TIMEOUT).until(
        lambda d: d.execute_script(
            "return performance.getEntriesByType('resource')"
            ".some(r => r.name.includes(arguments[0]));",
            path,
        ),
        f"Trang web chưa gọi xong API {path}",
    )


def is_vnd(text):
    """Kiểm tra định dạng tiền VNĐ, ví dụ: 599.000 ₫"""
    return re.fullmatch(r"\d{1,3}(\.\d{3})+ ₫", text) is not None
