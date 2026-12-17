"""Module 08 - Bộ sưu tập, Tìm kiếm, Lọc & Sắp xếp giá"""
import time

import pytest
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import Select, WebDriverWait

from common import (
    BASE_URL, TIMEOUT, click, get_names, get_prices,
    is_vnd, set_mobile, wait_url, wait_visible,
)


def open_collection(driver):
    driver.get(BASE_URL + "/collection")
    wait_visible(driver, "collection-products-grid")


def check_products(driver, expected):
    """Kiểm tra trang đang hiện đúng các sản phẩm mong đợi (không xét thứ tự)."""
    expected_names = sorted(p["name"] for p in expected)
    WebDriverWait(driver, TIMEOUT).until(
        lambda d: sorted(get_names(d, "product-card")) == expected_names,
        f"Danh sách sản phẩm không đúng, mong đợi: {expected_names}",
    )


def price_to_number(text):
    """'599.000 ₫' -> 599000"""
    return int(text.replace(".", "").replace("₫", "").strip())


def test_m08_01_default_collection(driver, products):
    """TC_M08_01: Hiện tất cả sản phẩm đang bán, giá định dạng VNĐ"""
    open_collection(driver)
    check_products(driver, products)
    assert all(is_vnd(price) for price in get_prices(driver, "product-card"))


def test_m08_02_search_found(driver, products):
    """TC_M08_02: Tìm kiếm theo tên, không phân biệt hoa thường"""
    driver.get(BASE_URL + "/")
    click(driver, "nav-search-btn")
    wait_url(driver, "/collection")
    wait_visible(driver, "search-bar-container")

    expected = [p for p in products if "áo thun" in p["name"].lower()]
    assert expected, "Cần có ít nhất 1 sản phẩm tên 'áo thun'"

    search = wait_visible(driver, "search-input")
    search.send_keys("áo thun")
    check_products(driver, expected)

    search.clear()
    search.send_keys("ÁO THUN")
    check_products(driver, expected)


def test_m08_03_search_not_found(driver):
    """TC_M08_03: Từ khóa không khớp thì hiện thông báo không tìm thấy"""
    open_collection(driver)
    click(driver, "nav-search-btn")
    wait_visible(driver, "search-input").send_keys("zzzz_khong_ton_tai")

    message = wait_visible(driver, "collection-empty-message")
    assert "Không tìm thấy sản phẩm" in message.text
    assert driver.find_elements(By.ID, "collection-products-grid") == []


def test_m08_04_close_search(driver, products):
    """TC_M08_04: Đóng thanh tìm kiếm và tự ẩn khi sang trang khác"""
    open_collection(driver)
    click(driver, "nav-search-btn")
    wait_visible(driver, "search-input").send_keys("zzzz_khong_ton_tai")
    wait_visible(driver, "collection-empty-message")

    # Đóng thanh tìm kiếm -> hiện lại đầy đủ sản phẩm
    click(driver, "search-close-btn")
    WebDriverWait(driver, TIMEOUT).until(
        EC.invisibility_of_element_located((By.ID, "search-bar-container"))
    )
    check_products(driver, products)

    # Mở lại rồi sang trang khác -> thanh tìm kiếm không còn hiện
    click(driver, "nav-search-btn")
    wait_visible(driver, "search-bar-container")
    click(driver, "nav-about")
    wait_visible(driver, "about-page")
    WebDriverWait(driver, TIMEOUT).until(
        EC.invisibility_of_element_located((By.ID, "search-bar-container"))
    )


def test_m08_05_filter_category(driver, products):
    """TC_M08_05: Lọc theo 1 và nhiều danh mục (điều kiện HOẶC)"""
    open_collection(driver)

    click(driver, "filter-category-men")
    check_products(driver, [p for p in products if p["category"] == "Men"])

    click(driver, "filter-category-women")
    check_products(driver, [p for p in products if p["category"] in ("Men", "Women")])

    click(driver, "filter-category-men")
    click(driver, "filter-category-women")
    check_products(driver, products)


@pytest.mark.parametrize("filter_id, value", [
    ("filter-type-topwear", "Topwear"),
    ("filter-type-bottomwear", "Bottomwear"),
    ("filter-type-winterwear", "Winterwear"),
])
def test_m08_06_filter_type(driver, products, filter_id, value):
    """TC_M08_06: Lọc theo từng phân loại"""
    open_collection(driver)
    click(driver, filter_id)
    check_products(driver, [p for p in products if p["subCategory"] == value])


def test_m08_07_combined_filter(driver, products):
    """TC_M08_07: Kết hợp Danh mục + Phân loại + Từ khóa (điều kiện VÀ)"""
    expected = [
        p for p in products
        if p["category"] == "Men"
        and p["subCategory"] == "Topwear"
        and "polo" in p["name"].lower()
    ]
    assert expected, "Cần có ít nhất 1 áo polo nam"

    open_collection(driver)
    click(driver, "filter-category-men")
    click(driver, "filter-type-topwear")
    click(driver, "nav-search-btn")
    wait_visible(driver, "search-input").send_keys("polo")
    check_products(driver, expected)


def test_m08_08_sort_price(driver):
    """TC_M08_08: Sắp xếp giá tăng dần, giảm dần và trở về mặc định"""
    open_collection(driver)
    default_names = get_names(driver, "product-card")
    prices = [price_to_number(p) for p in get_prices(driver, "product-card")]
    sort_select = Select(driver.find_element(By.ID, "product-sort-select"))

    def shown_prices():
        return [price_to_number(p) for p in get_prices(driver, "product-card")]

    sort_select.select_by_value("low-high")
    assert shown_prices() == sorted(prices)

    sort_select.select_by_value("high-low")
    assert shown_prices() == sorted(prices, reverse=True)

    sort_select.select_by_value("relevant")
    assert get_names(driver, "product-card") == default_names


def test_m08_09_mobile_filter(driver):
    """TC_M08_09: Trên mobile, nút BỘ LỌC dùng để ẩn/hiện bộ lọc"""
    set_mobile(driver)
    open_collection(driver)
    category_box = driver.find_element(By.ID, "category-filter-box")
    type_box = driver.find_element(By.ID, "subcategory-filter-box")

    assert not category_box.is_displayed()
    assert not type_box.is_displayed()

    click(driver, "filter-toggle-btn")
    assert category_box.is_displayed()
    assert type_box.is_displayed()

    click(driver, "filter-toggle-btn")
    assert not category_box.is_displayed()
    assert not type_box.is_displayed()


def test_m08_10_open_product(driver, products):
    """TC_M08_10: Bấm vào sản phẩm thì mở đúng trang chi tiết"""
    product = products[0]
    open_collection(driver)
    click(driver, "product-card-" + product["_id"])

    wait_url(driver, "/product/" + product["_id"])
    assert wait_visible(driver, "product-title").text == product["name"]


def test_m08_11_keep_sort_after_filter(driver, products):
    """TC_M08_11: Sắp xếp giá trước rồi mới lọc thì giá vẫn phải tăng dần"""
    open_collection(driver)
    Select(driver.find_element(By.ID, "product-sort-select")).select_by_value("low-high")

    click(driver, "filter-category-men")
    check_products(driver, [p for p in products if p["category"] == "Men"])
    time.sleep(1)  # Cho giao diện kịp sắp xếp lại (nếu có) rồi mới kiểm tra

    # Ô sắp xếp vẫn đang chọn "Giá thấp đến cao"
    sort_select = Select(driver.find_element(By.ID, "product-sort-select"))
    assert sort_select.first_selected_option.get_attribute("value") == "low-high"

    prices = [price_to_number(p) for p in get_prices(driver, "product-card")]
    assert prices == sorted(prices), "Giá không còn tăng dần sau khi lọc"
