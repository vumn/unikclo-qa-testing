"""Module 09 - Chi tiết sản phẩm & Thêm vào giỏ hàng"""
import time

import pytest
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait

from common import (
    BASE_URL, TIMEOUT, click, get_toast, is_vnd,
    wait_api, wait_text, wait_url, wait_visible,
)

# Id đúng định dạng nhưng không có trong danh sách đang bán.
# Có thể thay bằng id của một sản phẩm đã bấm "Ngừng bán" bên trang Admin.
DELETED_PRODUCT_ID = "000000000000000000000000"


def open_product(driver, product):
    driver.get(BASE_URL + "/product/" + product["_id"])
    wait_visible(driver, "product-detail-page")


def find_product_with_sizes(products, *sizes):
    """Tìm 1 sản phẩm có đủ các size cần test."""
    for product in products:
        if all(size in product["sizes"] for size in sizes):
            return product
    pytest.skip(f"Không có sản phẩm nào có đủ size {sizes}")


def test_m09_01_product_info(driver, products):
    """TC_M09_01: Hiện đầy đủ thông tin sản phẩm"""
    product = products[0]
    open_product(driver, product)

    assert wait_visible(driver, "product-title").text == product["name"]
    assert is_vnd(wait_visible(driver, "product-price").text)
    assert wait_visible(driver, "product-description").text == product["description"].strip()
    assert wait_visible(driver, "product-review-count").text == "122"

    text = driver.find_element(By.ID, "product-detail-page").text
    assert "Sản phẩm chính hãng 100%" in text
    assert "Mô tả chi tiết" in text
    assert "Hướng dẫn bảo quản" in text


def test_m09_02_change_image(driver, products):
    """TC_M09_02: Bấm ảnh thu nhỏ thứ 2 thì ảnh chính đổi theo"""
    product = next((p for p in products if len(p["image"]) >= 2), None)
    if product is None:
        pytest.skip("Web chưa có sản phẩm nào từ 2 ảnh trở lên")

    open_product(driver, product)
    main_image = wait_visible(driver, "product-main-image")
    assert main_image.get_attribute("src") == product["image"][0]

    click(driver, "product-thumb-1")
    WebDriverWait(driver, TIMEOUT).until(
        lambda d: main_image.get_attribute("src") == product["image"][1]
    )


def test_m09_03_add_without_size(driver, products):
    """TC_M09_03: Chưa chọn size mà thêm vào giỏ thì hiện cảnh báo"""
    open_product(driver, products[0])
    click(driver, "add-to-cart-btn")

    assert get_toast(driver) == (
        "Vui lòng chọn kích cỡ sản phẩm trước khi thêm vào giỏ hàng!"
    )
    assert driver.find_element(By.ID, "nav-cart-count").text == "0"


def test_m09_04_select_size(driver, products):
    """TC_M09_04: Size đang chọn có viền cam, đổi size thì viền đổi theo"""
    open_product(driver, find_product_with_sizes(products, "M", "L"))
    size_m = wait_visible(driver, "size-btn-M")
    size_l = wait_visible(driver, "size-btn-L")

    click(driver, "size-btn-M")
    assert "border-orange-500" in size_m.get_attribute("class")
    assert "border-orange-500" not in size_l.get_attribute("class")

    click(driver, "size-btn-L")
    assert "border-orange-500" in size_l.get_attribute("class")
    assert "border-orange-500" not in size_m.get_attribute("class")


def test_m09_05_guest_add_to_cart(driver, products):
    """TC_M09_05: Khách chưa đăng nhập thêm sản phẩm vào giỏ"""
    open_product(driver, find_product_with_sizes(products, "M"))
    click(driver, "size-btn-M")
    click(driver, "add-to-cart-btn")

    assert get_toast(driver) == "Đã thêm sản phẩm vào giỏ hàng!"
    wait_text(driver, "nav-cart-count", "1")


def test_m09_06_user_add_to_cart(driver, products, user_token):
    """TC_M09_06: Đã đăng nhập, giỏ hàng vẫn giữ nguyên sau khi tải lại trang"""
    product = find_product_with_sizes(products, "M", "L")

    # Đăng nhập nhanh bằng cách lưu token vào localStorage
    driver.get(BASE_URL + "/")
    driver.execute_script("localStorage.setItem('token', arguments[0]);", user_token)
    open_product(driver, product)
    wait_api(driver, "/api/cart/get")  # Chờ giỏ hàng tải xong rồi mới thêm

    # Thêm 2 lần size M và 1 lần size L
    for size in ["M", "M", "L"]:
        click(driver, "size-btn-" + size)
        click(driver, "add-to-cart-btn")
        assert get_toast(driver) == "Đã thêm sản phẩm vào giỏ hàng!"
    wait_text(driver, "nav-cart-count", "3")

    driver.refresh()
    wait_text(driver, "nav-cart-count", "3")

    # Trong giỏ có đúng 2 dòng: size M số lượng 2, size L số lượng 1
    driver.get(BASE_URL + "/cart")
    qty_m = wait_visible(driver, f"cart-qty-{product['_id']}-M")
    qty_l = wait_visible(driver, f"cart-qty-{product['_id']}-L")
    assert qty_m.get_property("value") == "2"
    assert qty_l.get_property("value") == "1"


def test_m09_07_related_products(driver, products):
    """TC_M09_07: Sản phẩm liên quan cùng loại, bấm vào thì mở sản phẩm đó"""
    def same_type(a, b):
        return (a["category"], a["subCategory"]) == (b["category"], b["subCategory"])

    # Tìm 2 sản phẩm khác nhau nhưng cùng danh mục và phân loại
    pairs = [
        (a, b) for a in products for b in products
        if a["_id"] != b["_id"] and same_type(a, b)
    ]
    if not pairs:
        pytest.skip("Không có 2 sản phẩm nào cùng danh mục và phân loại")
    current, related = pairs[0]

    open_product(driver, current)
    wait_visible(driver, "related-products-section")
    wait_visible(driver, "related-product-" + related["_id"])

    cards = driver.find_elements(By.CSS_SELECTOR, "#related-products-grid a")
    same_type_ids = [p["_id"] for p in products if same_type(p, current)]
    assert 1 <= len(cards) <= 5
    for card in cards:
        assert card.get_attribute("id").replace("related-product-", "") in same_type_ids

    click(driver, "related-product-" + related["_id"])
    wait_url(driver, "/product/" + related["_id"])
    wait_text(driver, "product-title", related["name"])


def test_m09_08_deleted_product(driver):
    """TC_M09_08: Sản phẩm không còn bán thì không có nút thêm vào giỏ"""
    driver.get(BASE_URL + "/product/" + DELETED_PRODUCT_ID)
    wait_api(driver, "/api/product/list")
    time.sleep(1)  # Cho giao diện kịp vẽ xong (nếu có) rồi mới kiểm tra

    assert driver.find_elements(By.ID, "product-detail-page") == []
    assert driver.find_elements(By.ID, "add-to-cart-btn") == []


def test_m09_09_related_not_current(driver, products):
    """TC_M09_09: Sản phẩm liên quan không được gồm sản phẩm đang xem"""
    # Tìm 1 sản phẩm có sản phẩm khác cùng danh mục và phân loại
    types = [(p["category"], p["subCategory"]) for p in products]
    current = next((p for p, t in zip(products, types) if types.count(t) >= 2), None)
    if current is None:
        pytest.skip("Không có 2 sản phẩm nào cùng danh mục và phân loại")

    open_product(driver, current)
    wait_visible(driver, "related-products-section")

    cards = driver.find_elements(By.CSS_SELECTOR, "#related-products-grid a")
    card_ids = [card.get_attribute("id") for card in cards]
    assert card_ids, "Không có sản phẩm liên quan nào"
    assert "related-product-" + current["_id"] not in card_ids, (
        "Sản phẩm đang xem bị hiện trong Sản phẩm liên quan"
    )
