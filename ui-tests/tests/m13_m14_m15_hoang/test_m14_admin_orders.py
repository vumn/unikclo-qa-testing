import uuid

import pytest
import requests
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import Select, WebDriverWait

from conftest import (
    ADMIN_URL,
    BACKEND_URL,
    TEST_ASSETS,
    admin_login_token_via_api,
    admin_login_ui,
    dismiss_toasts,
    inject_empty_api_mock,
    register_temp_user,
    set_network_offline,
    wait_for_toast,
)

pytestmark = pytest.mark.m14


def _open_orders_page(driver):
    driver.find_element(By.ID, "sidebar-orders-link").click()
    WebDriverWait(driver, 15).until(EC.visibility_of_element_located((By.ID, "admin-orders-page")))


def _create_test_product(name: str, price: int = 250000):
    token = admin_login_token_via_api()
    with open(TEST_ASSETS["test_img_1.png"], "rb") as fh:
        res = requests.post(
            f"{BACKEND_URL}/api/product/add",
            headers={"token": token},
            data={
                "name": name,
                "description": "M14 test product",
                "price": str(price),
                "category": "Men",
                "subCategory": "Topwear",
                "sizes": '["M","L"]',
                "bestSeller": "false",
            },
            files={"image1": ("test_img_1.png", fh, "image/png")},
            timeout=30,
        ).json()
    assert res.get("success") is True
    prods = requests.get(f"{BACKEND_URL}/api/product/list", timeout=15).json().get("products", [])
    return next(p for p in prods if p["name"] == name)


def _get_latest_user_order(user_token: str):
    orders = requests.post(f"{BACKEND_URL}/api/order/userorders", json={}, headers={"token": user_token}, timeout=15).json().get("orders", [])
    return orders[-1] if orders else None


def _place_cod_order(user_token: str, items: list, amount: int, f_name="Nguyen", l_name="AutoTest", phone="0901234567"):
    res = requests.post(
        f"{BACKEND_URL}/api/order/place",
        headers={"token": user_token},
        json={
            "items": items,
            "amount": amount,
            "address": {
                "fName": f_name,
                "lName": l_name,
                "email": "autotest@unikclo.vn",
                "street": "123 Le Loi",
                "city": "Quan 1",
                "state": "TP.HCM",
                "phone": phone,
            },
        },
        timeout=15,
    ).json()
    assert res.get("success") is True
    return _get_latest_user_order(user_token)


def _place_momo_order(user_token: str, items: list, amount: int, verify_paid: bool):
    res = requests.post(
        f"{BACKEND_URL}/api/order/momo",
        headers={"token": user_token},
        json={
            "items": items,
            "amount": amount,
            "address": {
                "fName": "Tran",
                "lName": "MoMoTest",
                "email": "momo@unikclo.vn",
                "street": "456 Nguyen Hue",
                "city": "Quan 1",
                "state": "TP.HCM",
                "phone": "0909888777",
            },
        },
        timeout=15,
    ).json()
    assert res.get("success") is True
    order_id = res["orderId"]
    if verify_paid:
        v = requests.post(
            f"{BACKEND_URL}/api/order/verifyMoMo",
            headers={"token": user_token},
            json={"orderId": order_id, "resultCode": "0"},
            timeout=15,
        ).json()
        assert v.get("success") is True
    return order_id


def test_TC_M14_001_empty_orders_ui_intercepted(driver):
    """Uses browser XHR interception for /api/order/list so live shared DB is not wiped."""
    admin_login_ui(driver)
    inject_empty_api_mock(driver, "/api/order/list", {"success": True, "orders": []})
    driver.get(f"{ADMIN_URL}/orders")
    empty_el = WebDriverWait(driver, 15).until(EC.visibility_of_element_located((By.ID, "admin-orders-empty")))
    assert "Hiện chưa có đơn đặt hàng nào." in empty_el.text
    assert "(0 đơn hàng)" in driver.page_source


def test_TC_M14_002_display_cod_order_details(admin_driver, created_product_tracker):
    user = register_temp_user("m14_cod")
    prod = _create_test_product(f"[AUTO_TEST_M14] COD {uuid.uuid4().hex[:6]}", 250000)
    created_product_tracker.append(prod["_id"])
    item = {**prod, "size": "M", "quantity": 1}
    order = _place_cod_order(user["token"], [item], 280000, f_name="Hoang", l_name="COD", phone="0912345678")
    oid = order["_id"]

    _open_orders_page(admin_driver)
    row = WebDriverWait(admin_driver, 15).until(EC.visibility_of_element_located((By.ID, f"admin-order-row-{oid}")))
    row_text = row.text
    assert f"{prod['name']} x 1 (M)" in row_text
    assert "Hoang COD" in admin_driver.find_element(By.ID, f"admin-order-customer-{oid}").text
    assert "SĐT: 0912345678" in admin_driver.find_element(By.ID, f"admin-order-phone-{oid}").text
    assert "Phương thức: COD" in row_text
    assert "Thanh toán: Chờ thanh toán" in row_text
    assert "280.000 ₫" in admin_driver.find_element(By.ID, f"admin-order-amount-{oid}").text
    assert Select(admin_driver.find_element(By.ID, f"order-status-select-{oid}")).first_selected_option.get_attribute("value") == "Order Placed"


def test_TC_M14_003_display_momo_paid_order(admin_driver, created_product_tracker):
    user = register_temp_user("m14_momo_paid")
    prod = _create_test_product(f"[AUTO_TEST_M14] MoMoPaid {uuid.uuid4().hex[:6]}", 350000)
    created_product_tracker.append(prod["_id"])
    oid = _place_momo_order(user["token"], [{**prod, "size": "L", "quantity": 2}], 730000, verify_paid=True)

    _open_orders_page(admin_driver)
    row = WebDriverWait(admin_driver, 15).until(EC.visibility_of_element_located((By.ID, f"admin-order-row-{oid}")))
    assert "Phương thức: Chuyển khoản MoMo" in row.text
    assert "Thanh toán: Đã thanh toán" in row.text
    assert "730.000 ₫" in admin_driver.find_element(By.ID, f"admin-order-amount-{oid}").text


def test_TC_M14_004_display_momo_pending_order(admin_driver, created_product_tracker):
    user = register_temp_user("m14_momo_wait")
    prod = _create_test_product(f"[AUTO_TEST_M14] MoMoWait {uuid.uuid4().hex[:6]}", 200000)
    created_product_tracker.append(prod["_id"])
    oid = _place_momo_order(user["token"], [{**prod, "size": "M", "quantity": 1}], 230000, verify_paid=False)

    _open_orders_page(admin_driver)
    row = WebDriverWait(admin_driver, 15).until(EC.visibility_of_element_located((By.ID, f"admin-order-row-{oid}")))
    assert "Phương thức: Chuyển khoản MoMo" in row.text
    assert "Thanh toán: Chờ thanh toán" in row.text


def test_TC_M14_005_newest_first_and_multi_item_formatting(admin_driver, created_product_tracker):
    user = register_temp_user("m14_multi")
    p1 = _create_test_product(f"[AUTO_TEST_M14] ItemA {uuid.uuid4().hex[:5]}", 150000)
    p2 = _create_test_product(f"[AUTO_TEST_M14] ItemB {uuid.uuid4().hex[:5]}", 200000)
    created_product_tracker.extend([p1["_id"], p2["_id"]])

    order = _place_cod_order(
        user["token"],
        [{**p1, "size": "M", "quantity": 2}, {**p2, "size": "L", "quantity": 1}],
        530000,
    )
    oid = order["_id"]

    _open_orders_page(admin_driver)
    rows = WebDriverWait(admin_driver, 15).until(EC.presence_of_all_elements_located((By.CSS_SELECTOR, "[id^='admin-order-row-']")))
    assert rows[0].get_attribute("id") == f"admin-order-row-{oid}"
    assert "Số mặt hàng: 2" in rows[0].text
    assert f"{p1['name']} x 2 (M)," in rows[0].text
    assert f"{p2['name']} x 1 (L)" in rows[0].text


def test_TC_M14_006_discontinued_badge_on_soft_deleted_item(admin_driver, created_product_tracker):
    user = register_temp_user("m14_disc")
    p_del = _create_test_product(f"[AUTO_TEST_M14] DelItem {uuid.uuid4().hex[:5]}", 180000)
    p_act = _create_test_product(f"[AUTO_TEST_M14] ActItem {uuid.uuid4().hex[:5]}", 220000)
    created_product_tracker.extend([p_del["_id"], p_act["_id"]])

    order = _place_cod_order(
        user["token"],
        [{**p_del, "size": "M", "quantity": 1}, {**p_act, "size": "L", "quantity": 1}],
        430000,
    )
    oid = order["_id"]

    # Soft delete p_del
    token = admin_login_token_via_api()
    requests.post(f"{BACKEND_URL}/api/product/remove", json={"id": p_del["_id"]}, headers={"token": token}, timeout=15)

    _open_orders_page(admin_driver)
    row = WebDriverWait(admin_driver, 15).until(EC.visibility_of_element_located((By.ID, f"admin-order-row-{oid}")))
    assert "Đã ngừng kinh doanh" in row.text
    assert "430.000 ₫" in admin_driver.find_element(By.ID, f"admin-order-amount-{oid}").text


def test_TC_M14_007_sequential_status_update(admin_driver, created_product_tracker):
    user = register_temp_user("m14_status")
    prod = _create_test_product(f"[AUTO_TEST_M14] Status {uuid.uuid4().hex[:5]}", 250000)
    created_product_tracker.append(prod["_id"])
    order = _place_cod_order(user["token"], [{**prod, "size": "M", "quantity": 1}], 280000)
    oid = order["_id"]

    _open_orders_page(admin_driver)
    for st in ["Packing", "Shipped", "Out for delivery", "Delivered"]:
        dismiss_toasts(admin_driver)
        sel = Select(WebDriverWait(admin_driver, 15).until(EC.visibility_of_element_located((By.ID, f"order-status-select-{oid}"))))
        sel.select_by_value(st)
        msg = wait_for_toast(admin_driver, "Đã cập nhật trạng thái đơn hàng thành công!")
        assert "cập nhật trạng thái" in msg


def test_TC_M14_008_status_persists_after_reload(admin_driver, created_product_tracker):
    user = register_temp_user("m14_persist")
    prod = _create_test_product(f"[AUTO_TEST_M14] Persist {uuid.uuid4().hex[:5]}", 250000)
    created_product_tracker.append(prod["_id"])
    order = _place_cod_order(user["token"], [{**prod, "size": "M", "quantity": 1}], 280000)
    oid = order["_id"]

    _open_orders_page(admin_driver)
    sel = Select(WebDriverWait(admin_driver, 15).until(EC.visibility_of_element_located((By.ID, f"order-status-select-{oid}"))))
    sel.select_by_value("Out for delivery")
    wait_for_toast(admin_driver, "Đã cập nhật trạng thái đơn hàng thành công!")

    admin_driver.refresh()
    sel_after = Select(WebDriverWait(admin_driver, 15).until(EC.visibility_of_element_located((By.ID, f"order-status-select-{oid}"))))
    assert sel_after.first_selected_option.get_attribute("value") == "Out for delivery"


def test_TC_M14_009_non_sequential_and_reverse_status_transition(admin_driver, created_product_tracker):
    user = register_temp_user("m14_jump")
    prod = _create_test_product(f"[AUTO_TEST_M14] Jump {uuid.uuid4().hex[:5]}", 250000)
    created_product_tracker.append(prod["_id"])
    order = _place_cod_order(user["token"], [{**prod, "size": "M", "quantity": 1}], 280000)
    oid = order["_id"]

    _open_orders_page(admin_driver)
    Select(WebDriverWait(admin_driver, 15).until(EC.visibility_of_element_located((By.ID, f"order-status-select-{oid}")))).select_by_value("Delivered")
    wait_for_toast(admin_driver, "Đã cập nhật trạng thái đơn hàng thành công!")
    dismiss_toasts(admin_driver)

    Select(admin_driver.find_element(By.ID, f"order-status-select-{oid}")).select_by_value("Packing")
    wait_for_toast(admin_driver, "Đã cập nhật trạng thái đơn hàng thành công!")
    admin_driver.refresh()
    val = Select(WebDriverWait(admin_driver, 15).until(EC.visibility_of_element_located((By.ID, f"order-status-select-{oid}")))).first_selected_option.get_attribute("value")
    assert val == "Packing"


def test_TC_M14_010_refresh_orders_button(admin_driver, created_product_tracker):
    _open_orders_page(admin_driver)
    user = register_temp_user("m14_ref")
    prod = _create_test_product(f"[AUTO_TEST_M14] Refresh {uuid.uuid4().hex[:5]}", 250000)
    created_product_tracker.append(prod["_id"])
    order = _place_cod_order(user["token"], [{**prod, "size": "M", "quantity": 1}], 280000)
    oid = order["_id"]

    dismiss_toasts(admin_driver)
    admin_driver.find_element(By.ID, "refresh-orders-btn").click()
    msg = wait_for_toast(admin_driver, "Đã cập nhật danh sách đơn hàng mới nhất!")
    assert "mới nhất" in msg
    WebDriverWait(admin_driver, 15).until(EC.visibility_of_element_located((By.ID, f"admin-order-row-{oid}")))


def test_TC_M14_011_unauthorized_token_blocked_on_orders(admin_driver, created_product_tracker):
    user = register_temp_user("m14_unauth")
    prod = _create_test_product(f"[AUTO_TEST_M14] Unauth {uuid.uuid4().hex[:5]}", 250000)
    created_product_tracker.append(prod["_id"])
    order = _place_cod_order(user["token"], [{**prod, "size": "M", "quantity": 1}], 280000)
    oid = order["_id"]

    _open_orders_page(admin_driver)
    WebDriverWait(admin_driver, 15).until(EC.visibility_of_element_located((By.ID, f"order-status-select-{oid}")))

    # Swap token to user's token (non-admin)
    admin_driver.execute_script("localStorage.setItem('token', arguments[0]);", user["token"])
    dismiss_toasts(admin_driver)
    admin_driver.find_element(By.ID, "refresh-orders-btn").click()
    msg = wait_for_toast(admin_driver)
    assert len(msg) > 0

    # Ensure status update is blocked via API as well
    res = requests.post(
        f"{BACKEND_URL}/api/order/status",
        headers={"token": user["token"]},
        json={"orderId": oid, "status": "Delivered"},
        timeout=15,
    ).json()
    assert res.get("success") is False


def test_TC_M14_012_offline_error_handling_on_status_update(admin_driver, created_product_tracker):
    """Emulates browser offline mode via Chrome DevTools Protocol to safely test network error handling."""
    user = register_temp_user("m14_off")
    prod = _create_test_product(f"[AUTO_TEST_M14] Offline {uuid.uuid4().hex[:5]}", 250000)
    created_product_tracker.append(prod["_id"])
    order = _place_cod_order(user["token"], [{**prod, "size": "M", "quantity": 1}], 280000)
    oid = order["_id"]

    _open_orders_page(admin_driver)
    WebDriverWait(admin_driver, 15).until(EC.visibility_of_element_located((By.ID, f"order-status-select-{oid}")))
    dismiss_toasts(admin_driver)

    set_network_offline(admin_driver, True)
    try:
        Select(admin_driver.find_element(By.ID, f"order-status-select-{oid}")).select_by_value("Packing")
        msg = wait_for_toast(admin_driver, "Lỗi cập nhật trạng thái")
        assert "Lỗi cập nhật trạng thái" in msg
    finally:
        set_network_offline(admin_driver, False)

    dismiss_toasts(admin_driver)
    admin_driver.find_element(By.ID, "refresh-orders-btn").click()
    wait_for_toast(admin_driver, "Đã cập nhật danh sách đơn hàng mới nhất!")
    val = Select(admin_driver.find_element(By.ID, f"order-status-select-{oid}")).first_selected_option.get_attribute("value")
    assert val == "Order Placed"


def test_TC_M14_013_responsive_tablet_and_mobile(admin_driver):
    _open_orders_page(admin_driver)
    for w, h in [(768, 1024), (375, 812)]:
        admin_driver.set_window_size(w, h)
        overflow = admin_driver.execute_script("return document.documentElement.scrollWidth > window.innerWidth + 2;")
        assert overflow is False, f"Horizontal overflow detected at {w}x{h}"
        assert admin_driver.find_element(By.ID, "refresh-orders-btn").is_displayed()
