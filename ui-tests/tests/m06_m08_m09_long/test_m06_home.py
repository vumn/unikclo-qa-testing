"""Module 06 - Trang chủ, Navbar, Responsive & Trang tĩnh"""
import pytest
import requests
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait

from common import (
    BASE_URL, TIMEOUT, click, get_names, get_prices, get_toast,
    is_vnd, set_mobile, wait_url, wait_visible,
)


def image_loaded(driver, image):
    """Chờ ảnh tải xong (chiều rộng thật > 0)."""
    return WebDriverWait(driver, TIMEOUT).until(
        lambda d: int(image.get_property("naturalWidth")) > 0
    )


def test_m06_01_brand_and_resources(driver):
    """TC_M06_01: Tiêu đề, favicon, logo đúng thương hiệu Unikclo"""
    driver.get(BASE_URL + "/")
    logo = wait_visible(driver, "nav-logo").find_element(By.TAG_NAME, "img")

    assert driver.title == "Unikclo - Thời Trang Hiện Đại"
    assert image_loaded(driver, logo)

    favicon = driver.find_element(By.CSS_SELECTOR, "link[rel='icon']")
    favicon_url = favicon.get_attribute("href")
    assert favicon_url == BASE_URL + "/favicon.svg"
    response = requests.get(favicon_url, timeout=30)
    assert response.status_code == 200
    assert "svg" in response.headers["Content-Type"]

    page_text = driver.find_element(By.TAG_NAME, "body").text.lower()
    assert "forever" not in page_text
    assert "lorem ipsum" not in page_text


def test_m06_02_hero_section(driver):
    """TC_M06_02: Ảnh Hero tải được, nút MUA NGAY chuyển sang /collection"""
    driver.get(BASE_URL + "/")
    wait_visible(driver, "hero-section")
    assert image_loaded(driver, wait_visible(driver, "hero-image"))

    click(driver, "hero-shop-now-btn")
    wait_url(driver, "/collection")


@pytest.mark.parametrize("menu_id, path", [
    ("nav-collection", "/collection"),
    ("nav-about", "/about"),
    ("nav-contact", "/contact"),
    ("nav-home", "/"),
])
def test_m06_03_desktop_menu(driver, menu_id, path):
    """TC_M06_03: Menu Desktop chuyển đúng trang và gạch chân mục đang mở"""
    # Bắt đầu từ trang khác với trang cần kiểm tra
    driver.get(BASE_URL + ("/about" if path == "/" else "/"))
    click(driver, menu_id)
    wait_url(driver, path)

    # Chờ menu đánh dấu mục đang mở (class "active")
    menu = driver.find_element(By.ID, menu_id)
    WebDriverWait(driver, TIMEOUT).until(
        lambda d: "active" in menu.get_attribute("class").split()
    )
    assert menu.find_element(By.TAG_NAME, "hr").is_displayed()


def test_m06_04_mobile_menu(driver):
    """TC_M06_04: Menu Mobile mở, chuyển trang và đóng đúng"""
    set_mobile(driver)
    driver.get(BASE_URL + "/")
    wait = WebDriverWait(driver, TIMEOUT)

    def sidebar_width(d):
        return d.find_element(By.ID, "mobile-sidebar").size["width"]

    wait_visible(driver, "nav-mobile-menu-btn")
    assert not driver.find_element(By.ID, "nav-menu").is_displayed()
    assert sidebar_width(driver) == 0

    # Mở menu -> chọn Về chúng tôi -> menu tự đóng
    click(driver, "nav-mobile-menu-btn")
    wait.until(lambda d: sidebar_width(d) == 375)
    click(driver, "mobile-nav-about")
    wait_url(driver, "/about")
    wait.until(lambda d: sidebar_width(d) == 0)

    # Mở lại menu -> bấm Quay lại -> menu đóng
    click(driver, "nav-mobile-menu-btn")
    wait.until(lambda d: sidebar_width(d) == 375)
    click(driver, "mobile-menu-back-btn")
    wait.until(lambda d: sidebar_width(d) == 0)


def test_m06_05_latest_collection(driver, products):
    """TC_M06_05: Bộ sưu tập mới nhất hiện tối đa 10 sản phẩm, giá VNĐ"""
    driver.get(BASE_URL + "/")
    wait_visible(driver, "latest-product-" + products[0]["_id"])

    names = get_names(driver, "latest-product")
    prices = get_prices(driver, "latest-product")
    images = driver.find_elements(By.CSS_SELECTOR, "#latest-collection-grid img")

    assert names == [p["name"] for p in products[:10]]
    assert len(images) == len(names)
    assert all(is_vnd(price) for price in prices)


def test_m06_06_bestseller(driver, products):
    """TC_M06_06: Khu vực Bán chạy chỉ hiện sản phẩm bestSeller, tối đa 5"""
    expected = [p for p in products if p["bestSeller"]][:5]
    driver.get(BASE_URL + "/")
    wait_visible(driver, "bestseller-section")
    wait_visible(driver, "bestseller-product-" + expected[0]["_id"])

    assert get_names(driver, "bestseller-product") == [p["name"] for p in expected]

    # Không có id nào bị trùng giữa 2 khu vực sản phẩm
    cards = driver.find_elements(
        By.CSS_SELECTOR, "#latest-collection-grid a, #bestseller-grid a"
    )
    ids = [card.get_attribute("id") for card in cards]
    assert len(ids) == len(set(ids))


def test_m06_07_newsletter_success(driver):
    """TC_M06_07: Đăng ký nhận tin với email hợp lệ"""
    driver.get(BASE_URL + "/")
    email = wait_visible(driver, "newsletter-email-input")
    email.send_keys("khachhang@example.com")
    click(driver, "newsletter-submit-btn")

    toast = get_toast(driver)
    assert "Đăng ký nhận tin thành công" in toast
    assert "20%" in toast
    assert email.get_property("value") == ""


@pytest.mark.parametrize("value", ["", "abc"])
def test_m06_08_newsletter_invalid(driver, value):
    """TC_M06_08: Bỏ trống hoặc nhập sai email thì trình duyệt chặn gửi form"""
    driver.get(BASE_URL + "/")
    email = wait_visible(driver, "newsletter-email-input")
    email.send_keys(value)
    click(driver, "newsletter-submit-btn")

    assert driver.execute_script("return arguments[0].checkValidity();", email) is False
    assert email.get_property("validationMessage") != ""
    assert email.get_property("value") == value  # Form không được gửi nên không bị xóa
    assert driver.find_elements(By.CSS_SELECTOR, ".Toastify__toast") == []


def test_m06_09_about_page(driver):
    """TC_M06_09: Trang Về chúng tôi hiện đủ nội dung"""
    driver.get(BASE_URL + "/about")
    text = wait_visible(driver, "about-page").text

    for content in [
        "Unikclo ra đời",
        "Sứ Mệnh Của Chúng Tôi",
        "Đảm Bảo Chất Lượng",
        "Mua Sắm Tiện Lợi",
        "Dịch Vụ Khách Hàng Tận Tâm",
    ]:
        assert content in text
    assert driver.find_element(By.ID, "newsletter-form").is_displayed()


def test_m06_10_contact_page(driver):
    """TC_M06_10: Trang Liên hệ hiện đủ thông tin, nút Tuyển dụng hiện toast"""
    driver.get(BASE_URL + "/contact")
    text = wait_visible(driver, "contact-page").text

    for content in ["123 Phố Lê Lợi", "Hotline", "cskh@unikclo.vn", "Giờ mở cửa"]:
        assert content in text

    click(driver, "explore-jobs-btn")
    assert "gửi CV" in get_toast(driver)
