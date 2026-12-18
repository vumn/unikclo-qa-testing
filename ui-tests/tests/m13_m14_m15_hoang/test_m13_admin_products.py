import time
import uuid

import pytest
import requests
from selenium.common.exceptions import NoAlertPresentException, TimeoutException
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import Select, WebDriverWait

from conftest import (
    ADMIN_URL,
    BACKEND_URL,
    SCREENSHOTS_DIR,
    TEST_ASSETS,
    admin_login_token_via_api,
    admin_login_ui,
    dismiss_toasts,
    inject_empty_api_mock,
    wait_for_toast,
)

pytestmark = pytest.mark.m13


def _open_add_page(driver):
    driver.find_element(By.ID, "sidebar-add-link").click()
    WebDriverWait(driver, 10).until(EC.visibility_of_element_located((By.ID, "admin-add-product-form")))


def _open_list_page(driver):
    driver.find_element(By.ID, "sidebar-list-link").click()
    WebDriverWait(driver, 15).until(EC.visibility_of_element_located((By.ID, "admin-product-list-page")))


def _find_product_by_name(name: str):
    res = requests.get(f"{BACKEND_URL}/api/product/list", timeout=15).json()
    for p in res.get("products", []):
        if p.get("name") == name:
            return p
    return None


def test_TC_M13_001_add_page_ui_and_defaults(admin_driver):
    _open_add_page(admin_driver)
    assert "Thêm Sản Phẩm Mới" in admin_driver.page_source
    for i in range(1, 5):
        img = admin_driver.find_element(By.CSS_SELECTOR, f"#upload-label-{i} img")
        assert img.is_displayed()
    assert Select(admin_driver.find_element(By.ID, "product-category-select")).first_selected_option.get_attribute("value") == "Men"
    assert Select(admin_driver.find_element(By.ID, "product-subcategory-select")).first_selected_option.get_attribute("value") == "Topwear"
    for sz in ["S", "M", "L", "XL", "XXL"]:
        p = admin_driver.find_element(By.CSS_SELECTOR, f"#size-option-{sz} p")
        assert "bg-slate-200" in p.get_attribute("class")
    assert not admin_driver.find_element(By.ID, "product-bestseller-checkbox").is_selected()
    assert admin_driver.find_element(By.ID, "add-product-submit-btn").text.strip() == "THÊM SẢN PHẨM"


def test_TC_M13_002_validation_no_image(admin_driver):
    _open_add_page(admin_driver)
    admin_driver.find_element(By.ID, "product-name-input").send_keys("[AUTO_TEST] No Image")
    admin_driver.find_element(By.ID, "product-description-input").send_keys("Test description")
    admin_driver.find_element(By.ID, "product-price-input").send_keys("250000")
    admin_driver.find_element(By.ID, "size-option-M").click()
    admin_driver.find_element(By.ID, "add-product-submit-btn").click()
    msg = wait_for_toast(admin_driver, "Vui lòng tải lên ít nhất 1 hình ảnh sản phẩm!")
    assert "ít nhất 1 hình ảnh" in msg
    assert admin_driver.find_element(By.ID, "product-name-input").get_attribute("value") == "[AUTO_TEST] No Image"


def test_TC_M13_003_validation_no_size(admin_driver):
    _open_add_page(admin_driver)
    admin_driver.find_element(By.ID, "image1").send_keys(TEST_ASSETS["test_img_1.png"])
    admin_driver.find_element(By.ID, "product-name-input").send_keys("[AUTO_TEST] No Size")
    admin_driver.find_element(By.ID, "product-description-input").send_keys("Test description")
    admin_driver.find_element(By.ID, "product-price-input").send_keys("250000")
    admin_driver.find_element(By.ID, "add-product-submit-btn").click()
    msg = wait_for_toast(admin_driver, "Vui lòng chọn ít nhất 1 kích cỡ cho sản phẩm!")
    assert "ít nhất 1 kích cỡ" in msg
    assert admin_driver.find_element(By.ID, "product-name-input").get_attribute("value") == "[AUTO_TEST] No Size"


def test_TC_M13_004_html5_required_and_negative_price(admin_driver):
    _open_add_page(admin_driver)
    admin_driver.find_element(By.ID, "image1").send_keys(TEST_ASSETS["test_img_1.png"])
    admin_driver.find_element(By.ID, "size-option-M").click()

    # Empty name
    admin_driver.find_element(By.ID, "product-description-input").send_keys("Desc")
    admin_driver.find_element(By.ID, "product-price-input").send_keys("100000")
    admin_driver.find_element(By.ID, "add-product-submit-btn").click()
    assert not admin_driver.execute_script("return document.getElementById('product-name-input').checkValidity();")

    # Negative price
    admin_driver.find_element(By.ID, "product-name-input").send_keys("[AUTO_TEST] Neg Price")
    price_el = admin_driver.find_element(By.ID, "product-price-input")
    price_el.clear()
    price_el.send_keys("-50000")
    admin_driver.find_element(By.ID, "add-product-submit-btn").click()
    assert not admin_driver.execute_script("return document.getElementById('product-price-input').checkValidity();")


def test_TC_M13_005_preview_toggle_size_and_bestseller(admin_driver):
    _open_add_page(admin_driver)
    for i in range(1, 5):
        admin_driver.find_element(By.ID, f"image{i}").send_keys(TEST_ASSETS[f"test_img_{i}.png"])
        src = admin_driver.find_element(By.CSS_SELECTOR, f"#upload-label-{i} img").get_attribute("src")
        assert src.startswith("blob:")

    m_btn = admin_driver.find_element(By.ID, "size-option-M")
    l_btn = admin_driver.find_element(By.ID, "size-option-L")
    m_btn.click()
    l_btn.click()
    assert "bg-pink-100" in admin_driver.find_element(By.CSS_SELECTOR, "#size-option-M p").get_attribute("class")
    assert "bg-pink-100" in admin_driver.find_element(By.CSS_SELECTOR, "#size-option-L p").get_attribute("class")
    m_btn.click()
    assert "bg-slate-200" in admin_driver.find_element(By.CSS_SELECTOR, "#size-option-M p").get_attribute("class")

    bs = admin_driver.find_element(By.ID, "product-bestseller-checkbox")
    bs.click()
    assert bs.is_selected()
    bs.click()
    assert not bs.is_selected()


def test_TC_M13_006_add_product_happy_path_and_reset(admin_driver, created_product_tracker):
    _open_add_page(admin_driver)
    prod_name = f"[AUTO_TEST_M13] Áo Thun {uuid.uuid4().hex[:6]}"
    admin_driver.find_element(By.ID, "image1").send_keys(TEST_ASSETS["test_img_1.png"])
    admin_driver.find_element(By.ID, "product-name-input").send_keys(prod_name)
    admin_driver.find_element(By.ID, "product-description-input").send_keys("Chất liệu cotton thoáng mát")
    admin_driver.find_element(By.ID, "product-price-input").send_keys("250000")
    admin_driver.find_element(By.ID, "size-option-S").click()
    admin_driver.find_element(By.ID, "size-option-M").click()
    admin_driver.find_element(By.ID, "product-bestseller-checkbox").click()
    admin_driver.find_element(By.ID, "add-product-submit-btn").click()

    msg = wait_for_toast(admin_driver, "Đã thêm sản phẩm mới thành công!", timeout=25)
    assert "thành công" in msg
    assert admin_driver.find_element(By.ID, "product-name-input").get_attribute("value") == ""
    assert admin_driver.find_element(By.ID, "product-price-input").get_attribute("value") == ""
    assert not admin_driver.find_element(By.ID, "product-bestseller-checkbox").is_selected()
    assert "bg-slate-200" in admin_driver.find_element(By.CSS_SELECTOR, "#size-option-S p").get_attribute("class")

    prod = _find_product_by_name(prod_name)
    assert prod is not None
    created_product_tracker.append(prod["_id"])
    assert prod["price"] == 250000
    assert prod["sizes"] == ["S", "M"]
    assert prod["bestSeller"] is True
    assert len(prod["image"]) == 1


def test_TC_M13_007_add_4_images_and_non_sequential_images(admin_driver, created_product_tracker):
    _open_add_page(admin_driver)
    uid = uuid.uuid4().hex[:6]

    # Case 1: 4 images, Women + Bottomwear
    name1 = f"[AUTO_TEST_M13] 4Img {uid}"
    for i in range(1, 5):
        admin_driver.find_element(By.ID, f"image{i}").send_keys(TEST_ASSETS[f"test_img_{i}.png"])
    admin_driver.find_element(By.ID, "product-name-input").send_keys(name1)
    admin_driver.find_element(By.ID, "product-description-input").send_keys("4 images test")
    Select(admin_driver.find_element(By.ID, "product-category-select")).select_by_value("Women")
    Select(admin_driver.find_element(By.ID, "product-subcategory-select")).select_by_value("Bottomwear")
    admin_driver.find_element(By.ID, "product-price-input").send_keys("320000")
    admin_driver.find_element(By.ID, "size-option-M").click()
    admin_driver.find_element(By.ID, "add-product-submit-btn").click()
    msg1 = wait_for_toast(admin_driver, timeout=30)
    assert "Đã thêm sản phẩm mới thành công!" in msg1, f"Expected success toast, got: {msg1}"
    dismiss_toasts(admin_driver)

    p1 = _find_product_by_name(name1)
    assert p1 is not None and len(p1["image"]) == 4
    created_product_tracker.append(p1["_id"])
    assert p1["category"] == "Women" and p1["subCategory"] == "Bottomwear"

    # Case 2: Only image2 and image4, Kids + Winterwear (strictly consecutive without refresh)
    name2 = f"[AUTO_TEST_M13] NonSeq {uid}"
    admin_driver.find_element(By.ID, "image2").send_keys(TEST_ASSETS["test_img_1.png"])
    admin_driver.find_element(By.ID, "image4").send_keys(TEST_ASSETS["test_img_3.png"])
    admin_driver.find_element(By.ID, "product-name-input").send_keys(name2)
    admin_driver.find_element(By.ID, "product-description-input").send_keys("Non-sequential images test")
    Select(admin_driver.find_element(By.ID, "product-category-select")).select_by_value("Kids")
    Select(admin_driver.find_element(By.ID, "product-subcategory-select")).select_by_value("Winterwear")
    admin_driver.find_element(By.ID, "product-price-input").send_keys("180000")
    admin_driver.find_element(By.ID, "size-option-S").click()
    admin_driver.find_element(By.ID, "add-product-submit-btn").click()
    msg2 = wait_for_toast(admin_driver, timeout=30)
    assert "Đã thêm sản phẩm mới thành công!" in msg2, f"Expected success toast, got: {msg2}"

    p2 = _find_product_by_name(name2)
    assert p2 is not None and len(p2["image"]) == 2
    created_product_tracker.append(p2["_id"])
    assert p2["category"] == "Kids" and p2["subCategory"] == "Winterwear"


def test_TC_M13_008_price_boundary_0_9999_10000(admin_driver, created_product_tracker):
    uid = uuid.uuid4().hex[:6]
    cases = [
        (f"[AUTO_TEST_M13] P0 {uid}", "0", "0 ₫", "test_img_1.png"),
        (f"[AUTO_TEST_M13] P9999 {uid}", "9999", "9.999.000 ₫", "test_img_2.png"),
        (f"[AUTO_TEST_M13] P10000 {uid}", "10000", "10.000 ₫", "test_img_3.png"),
    ]
    _open_add_page(admin_driver)
    for name, raw_price, _, img_key in cases:
        admin_driver.find_element(By.ID, "image1").send_keys(TEST_ASSETS[img_key])
        admin_driver.find_element(By.ID, "product-name-input").send_keys(name)
        admin_driver.find_element(By.ID, "product-description-input").send_keys("Boundary price test")
        admin_driver.find_element(By.ID, "product-price-input").send_keys(raw_price)
        admin_driver.find_element(By.ID, "size-option-M").click()
        admin_driver.find_element(By.ID, "add-product-submit-btn").click()
        wait_for_toast(admin_driver, "Đã thêm sản phẩm mới thành công!", timeout=25)
        dismiss_toasts(admin_driver)

    _open_list_page(admin_driver)
    WebDriverWait(admin_driver, 15).until(EC.presence_of_element_located((By.ID, "admin-product-table")))
    for name, _, expected_vnd, _ in cases:
        p = _find_product_by_name(name)
        assert p is not None
        created_product_tracker.append(p["_id"])
        price_text = admin_driver.find_element(By.ID, f"admin-product-price-{p['_id']}").text.strip()
        assert price_text == expected_vnd


def test_TC_M13_009_keep_category_and_subcategory_after_reset(admin_driver, created_product_tracker):
    _open_add_page(admin_driver)
    Select(admin_driver.find_element(By.ID, "product-category-select")).select_by_value("Women")
    Select(admin_driver.find_element(By.ID, "product-subcategory-select")).select_by_value("Winterwear")

    name = f"[AUTO_TEST_M13] KeepCat {uuid.uuid4().hex[:6]}"
    admin_driver.find_element(By.ID, "image1").send_keys(TEST_ASSETS["test_img_1.png"])
    admin_driver.find_element(By.ID, "product-name-input").send_keys(name)
    admin_driver.find_element(By.ID, "product-description-input").send_keys("Category persistence check")
    admin_driver.find_element(By.ID, "product-price-input").send_keys("210000")
    admin_driver.find_element(By.ID, "size-option-M").click()
    admin_driver.find_element(By.ID, "add-product-submit-btn").click()
    wait_for_toast(admin_driver, "Đã thêm sản phẩm mới thành công!", timeout=25)

    p = _find_product_by_name(name)
    if p:
        created_product_tracker.append(p["_id"])

    assert Select(admin_driver.find_element(By.ID, "product-category-select")).first_selected_option.get_attribute("value") == "Women"
    assert Select(admin_driver.find_element(By.ID, "product-subcategory-select")).first_selected_option.get_attribute("value") == "Winterwear"


def test_TC_M13_010_list_display_vietnamese_labels_and_vnd(admin_driver):
    _open_list_page(admin_driver)
    prods = requests.get(f"{BACKEND_URL}/api/product/list", timeout=15).json().get("products", [])
    WebDriverWait(admin_driver, 15).until(lambda d: f"({len(prods)} sản phẩm)" in d.page_source)
    assert len(prods) > 0
    first = prods[0]
    cat_map = {"Men": "Nam", "Women": "Nữ", "Kids": "Trẻ em"}
    cat_text = admin_driver.find_element(By.ID, f"admin-product-category-{first['_id']}").text.strip()
    assert cat_text == cat_map.get(first["category"], first["category"])
    price_text = admin_driver.find_element(By.ID, f"admin-product-price-{first['_id']}").text.strip()
    assert price_text.endswith("₫")


def test_TC_M13_011_refresh_products_button(admin_driver):
    _open_list_page(admin_driver)
    dismiss_toasts(admin_driver)
    admin_driver.find_element(By.ID, "refresh-products-btn").click()
    msg = wait_for_toast(admin_driver, "Đã làm mới danh sách sản phẩm!")
    assert "Đã làm mới danh sách sản phẩm!" in msg


def test_TC_M13_012_soft_delete_product(admin_driver):
    # Create a dedicated product via API so we only soft-delete our own test item
    token = admin_login_token_via_api()
    name = f"[AUTO_TEST_M13] SoftDel {uuid.uuid4().hex[:6]}"
    with open(TEST_ASSETS["test_img_1.png"], "rb") as fh:
        res = requests.post(
            f"{BACKEND_URL}/api/product/add",
            headers={"token": token},
            data={
                "name": name,
                "description": "Soft delete test",
                "price": "195000",
                "category": "Men",
                "subCategory": "Topwear",
                "sizes": '["M"]',
                "bestSeller": "false",
            },
            files={"image1": ("test_img_1.png", fh, "image/png")},
            timeout=30,
        ).json()
    assert res.get("success") is True
    prod = _find_product_by_name(name)
    assert prod is not None
    pid = prod["_id"]

    _open_list_page(admin_driver)
    admin_driver.find_element(By.ID, "refresh-products-btn").click()
    dismiss_toasts(admin_driver)
    row = WebDriverWait(admin_driver, 15).until(EC.visibility_of_element_located((By.ID, f"admin-product-row-{pid}")))
    assert row.is_displayed()

    admin_driver.find_element(By.ID, f"remove-product-btn-{pid}").click()
    msg = wait_for_toast(admin_driver, "Đã ngừng kinh doanh sản phẩm")
    assert "ngừng kinh doanh" in msg
    WebDriverWait(admin_driver, 15).until(EC.invisibility_of_element_located((By.ID, f"admin-product-row-{pid}")))
    assert _find_product_by_name(name) is None


def test_TC_M13_013_empty_product_list_ui_intercepted(driver):
    """Uses browser XHR interception for /api/product/list so live shared DB is not wiped."""
    admin_login_ui(driver)
    inject_empty_api_mock(driver, "/api/product/list", {"success": True, "products": []})
    driver.get(f"{ADMIN_URL}/list")
    empty_el = WebDriverWait(driver, 15).until(EC.visibility_of_element_located((By.ID, "product-list-empty")))
    assert "Chưa có sản phẩm nào trong hệ thống." in empty_el.text
    assert "(0 sản phẩm)" in driver.page_source


def test_TC_M13_014_unauthorized_token_cannot_add_or_remove(admin_driver):
    prods = requests.get(f"{BACKEND_URL}/api/product/list", timeout=15).json().get("products", [])
    assert len(prods) > 0
    existing_id = prods[0]["_id"]

    _open_list_page(admin_driver)
    WebDriverWait(admin_driver, 15).until(EC.visibility_of_element_located((By.ID, f"remove-product-btn-{existing_id}")))

    # Replace admin token in localStorage with invalid/user-like token and reload without re-login
    admin_driver.execute_script("localStorage.setItem('token', 'invalid.fake.jwt.token');")
    admin_driver.refresh()
    btn = WebDriverWait(admin_driver, 15).until(EC.element_to_be_clickable((By.ID, f"remove-product-btn-{existing_id}")))
    dismiss_toasts(admin_driver)
    btn.click()
    msg = wait_for_toast(admin_driver, timeout=20)
    assert len(msg) > 0
    # Verify product is still active in DB
    still_there = any(p["_id"] == existing_id for p in requests.get(f"{BACKEND_URL}/api/product/list", timeout=15).json().get("products", []))
    assert still_there is True


def test_TC_M13_015_invalid_file_upload_and_xss_safe_render(admin_driver, created_product_tracker):
    _open_add_page(admin_driver)
    # Case 1: non-image file
    admin_driver.find_element(By.ID, "image1").send_keys(TEST_ASSETS["invalid_file.txt"])
    admin_driver.find_element(By.ID, "product-name-input").send_keys("[AUTO_TEST_M13] InvalidFile")
    admin_driver.find_element(By.ID, "product-description-input").send_keys("Invalid file check")
    admin_driver.find_element(By.ID, "product-price-input").send_keys("150000")
    admin_driver.find_element(By.ID, "size-option-M").click()
    admin_driver.find_element(By.ID, "add-product-submit-btn").click()
    err_msg = wait_for_toast(admin_driver, timeout=25)
    assert "thành công" not in err_msg
    assert admin_driver.find_element(By.ID, "product-name-input").get_attribute("value") == "[AUTO_TEST_M13] InvalidFile"
    dismiss_toasts(admin_driver)

    # Case 2: XSS string in product name
    xss_name = f"<script>alert('xss_{uuid.uuid4().hex[:4]}')</script>"
    admin_driver.find_element(By.ID, "image1").send_keys(TEST_ASSETS["test_img_1.png"])
    name_el = admin_driver.find_element(By.ID, "product-name-input")
    name_el.clear()
    name_el.send_keys(xss_name)
    admin_driver.find_element(By.ID, "add-product-submit-btn").click()
    wait_for_toast(admin_driver, "Đã thêm sản phẩm mới thành công!", timeout=25)

    p = _find_product_by_name(xss_name)
    assert p is not None
    created_product_tracker.append(p["_id"])

    _open_list_page(admin_driver)
    WebDriverWait(admin_driver, 15).until(EC.visibility_of_element_located((By.ID, f"admin-product-name-{p['_id']}")))
    try:
        admin_driver.switch_to.alert
        pytest.fail("Unexpected JS alert executed (XSS vulnerability)!")
    except NoAlertPresentException:
        pass
    assert admin_driver.find_element(By.ID, f"admin-product-name-{p['_id']}").text == xss_name


def test_TC_M13_016_responsive_mobile_add_and_list(admin_driver):
    admin_driver.set_window_size(375, 812)
    _open_add_page(admin_driver)
    overflow_add = admin_driver.execute_script("return document.documentElement.scrollWidth > window.innerWidth + 2;")
    assert overflow_add is False

    _open_list_page(admin_driver)
    overflow_list = admin_driver.execute_script("return document.documentElement.scrollWidth > window.innerWidth + 2;")
    assert overflow_list is False
    btns = admin_driver.find_elements(By.CSS_SELECTOR, "[id^='remove-product-btn-']")
    if btns:
        assert btns[0].is_displayed()
