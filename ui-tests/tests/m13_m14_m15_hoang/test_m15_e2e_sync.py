import uuid

import pytest
import requests
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import Select, WebDriverWait

from conftest import (
    ADMIN_URL,
    BACKEND_URL,
    FRONTEND_URL,
    TEST_ASSETS,
    admin_login_token_via_api,
    admin_login_ui,
    dismiss_toasts,
    frontend_login_with_token,
    register_temp_user,
    set_network_offline,
    wait_for_cart_count,
    wait_for_toast,
)

pytestmark = pytest.mark.m15


def _create_test_product_api(name: str, price: int, category="Men", sub_category="Topwear", sizes='["M","L"]', best_seller="false"):
    token = admin_login_token_via_api()
    with open(TEST_ASSETS["test_img_1.png"], "rb") as fh:
        res = requests.post(
            f"{BACKEND_URL}/api/product/add",
            headers={"token": token},
            data={
                "name": name,
                "description": "E2E test product",
                "price": str(price),
                "category": category,
                "subCategory": sub_category,
                "sizes": sizes,
                "bestSeller": best_seller,
            },
            files={"image1": ("test_img_1.png", fh, "image/png")},
            timeout=30,
        ).json()
    assert res.get("success") is True
    prods = requests.get(f"{BACKEND_URL}/api/product/list", timeout=15).json().get("products", [])
    return next(p for p in prods if p["name"] == name)


def _fill_delivery_form(driver, first="Hoang", last="Ngo"):
    driver.find_element(By.ID, "delivery-first-name").send_keys(first)
    driver.find_element(By.ID, "delivery-last-name").send_keys(last)
    driver.find_element(By.ID, "delivery-email").send_keys("e2e@unikclo.vn")
    driver.find_element(By.ID, "delivery-street").send_keys("100 Nguyen Trai")
    driver.find_element(By.ID, "delivery-city").send_keys("Quan 1")
    driver.find_element(By.ID, "delivery-state").send_keys("TP.HCM")
    driver.find_element(By.ID, "delivery-phone").send_keys("0901112223")


def test_TC_M15_001_full_lifecycle_admin_create_momo_track(admin_driver, second_driver, created_product_tracker):
    uid = uuid.uuid4().hex[:6]
    prod_name = f"[AUTO_TEST_M15] Áo Khoác {uid}"

    # 1. Admin creates product via UI
    admin_driver.find_element(By.ID, "sidebar-add-link").click()
    WebDriverWait(admin_driver, 10).until(EC.visibility_of_element_located((By.ID, "admin-add-product-form")))
    admin_driver.find_element(By.ID, "image1").send_keys(TEST_ASSETS["test_img_1.png"])
    admin_driver.find_element(By.ID, "product-name-input").send_keys(prod_name)
    admin_driver.find_element(By.ID, "product-description-input").send_keys("Áo khoác thu đông E2E")
    Select(admin_driver.find_element(By.ID, "product-category-select")).select_by_value("Men")
    Select(admin_driver.find_element(By.ID, "product-subcategory-select")).select_by_value("Winterwear")
    admin_driver.find_element(By.ID, "product-price-input").send_keys("350000")
    admin_driver.find_element(By.ID, "size-option-M").click()
    admin_driver.find_element(By.ID, "size-option-L").click()
    admin_driver.find_element(By.ID, "product-bestseller-checkbox").click()
    admin_driver.find_element(By.ID, "add-product-submit-btn").click()
    wait_for_toast(admin_driver, "Đã thêm sản phẩm mới thành công!", timeout=25)

    prods = requests.get(f"{BACKEND_URL}/api/product/list", timeout=15).json().get("products", [])
    prod = next((p for p in prods if p["name"] == prod_name), None)
    assert prod is not None
    pid = prod["_id"]
    created_product_tracker.append(pid)

    # 2. Frontend finds product in Collection + filter
    user = register_temp_user("m15_life")
    frontend_login_with_token(second_driver, user["token"], "/collection")
    WebDriverWait(second_driver, 15).until(EC.visibility_of_element_located((By.ID, f"product-card-{pid}")))
    second_driver.find_element(By.ID, "filter-category-men").click()
    second_driver.find_element(By.ID, "filter-type-winterwear").click()
    card = WebDriverWait(second_driver, 15).until(EC.element_to_be_clickable((By.ID, f"product-card-{pid}")))
    assert card.is_displayed()

    # 3. Add qty 2 size M & checkout MoMo Demo (730.000 ₫)
    second_driver.execute_script("arguments[0].click();", card)
    WebDriverWait(second_driver, 15).until(EC.visibility_of_element_located((By.ID, "size-btn-M"))).click()
    second_driver.find_element(By.ID, "add-to-cart-btn").click()
    wait_for_toast(second_driver, "Đã thêm sản phẩm vào giỏ hàng!")
    dismiss_toasts(second_driver)
    second_driver.find_element(By.ID, "add-to-cart-btn").click()
    wait_for_toast(second_driver, "Đã thêm sản phẩm vào giỏ hàng!")
    dismiss_toasts(second_driver)

    second_driver.find_element(By.ID, "nav-cart-link").click()
    WebDriverWait(second_driver, 15).until(EC.visibility_of_element_located((By.ID, "proceed-to-checkout-btn"))).click()
    WebDriverWait(second_driver, 15).until(EC.visibility_of_element_located((By.ID, "place-order-form")))
    _fill_delivery_form(second_driver)
    second_driver.find_element(By.ID, "payment-method-momo").click()
    second_driver.find_element(By.ID, "place-order-submit-btn").click()

    # 4. MoMo Demo confirm
    WebDriverWait(second_driver, 20).until(EC.visibility_of_element_located((By.ID, "momo-demo-page")))
    assert "730.000 ₫" in second_driver.find_element(By.ID, "momo-demo-amount").text
    order_id = second_driver.find_element(By.ID, "momo-demo-order-id").text.strip()
    second_driver.find_element(By.ID, "momo-demo-success-btn").click()
    WebDriverWait(second_driver, 20).until(EC.visibility_of_element_located((By.ID, "orders-page")))
    assert second_driver.find_element(By.ID, "nav-cart-count").text.strip() == "0"

    # 5. Admin refreshes /orders & updates status to Out for delivery
    admin_driver.find_element(By.ID, "sidebar-orders-link").click()
    WebDriverWait(admin_driver, 15).until(EC.visibility_of_element_located((By.ID, "admin-orders-page")))
    row = WebDriverWait(admin_driver, 15).until(EC.visibility_of_element_located((By.ID, f"admin-order-row-{order_id}")))
    assert "Chuyển khoản MoMo" in row.text
    assert "Đã thanh toán" in row.text
    Select(admin_driver.find_element(By.ID, f"order-status-select-{order_id}")).select_by_value("Out for delivery")
    wait_for_toast(admin_driver, "Đã cập nhật trạng thái đơn hàng thành công!")

    # 6. Frontend clicks track order & sees updated status
    dismiss_toasts(second_driver)
    second_driver.find_element(By.ID, "track-order-btn-0").click()
    wait_for_toast(second_driver, "Đã cập nhật trạng thái đơn hàng mới nhất!")
    assert second_driver.find_element(By.ID, "order-status-0").text.strip() == "Đang giao hàng"


def test_TC_M15_002_soft_delete_cleans_cart_and_preserves_order_history(admin_driver, second_driver, created_product_tracker):
    uid = uuid.uuid4().hex[:6]
    px = _create_test_product_api(f"[AUTO_TEST_M15] SPX {uid}", 150000)
    py = _create_test_product_api(f"[AUTO_TEST_M15] SPY {uid}", 200000)
    created_product_tracker.extend([px["_id"], py["_id"]])

    user = register_temp_user("m15_softdel")
    # Place old order with SPX
    res_ord = requests.post(
        f"{BACKEND_URL}/api/order/place",
        headers={"token": user["token"]},
        json={
            "items": [{**px, "size": "M", "quantity": 1}],
            "amount": 180000,
            "address": {"fName": "A", "lName": "B", "email": "a@b.vn", "street": "1", "city": "Q1", "state": "HCM", "phone": "090"},
        },
        timeout=15,
    ).json()
    assert res_ord.get("success") is True
    oid = requests.post(f"{BACKEND_URL}/api/order/userorders", json={}, headers={"token": user["token"]}, timeout=15).json()["orders"][-1]["_id"]

    # Add both SPX & SPY to current cart
    requests.post(f"{BACKEND_URL}/api/cart/add", headers={"token": user["token"]}, json={"itemId": px["_id"], "size": "M"}, timeout=15)
    requests.post(f"{BACKEND_URL}/api/cart/add", headers={"token": user["token"]}, json={"itemId": py["_id"], "size": "L"}, timeout=15)

    # Admin soft-deletes SPX via UI
    admin_driver.find_element(By.ID, "sidebar-list-link").click()
    WebDriverWait(admin_driver, 15).until(EC.visibility_of_element_located((By.ID, f"remove-product-btn-{px['_id']}"))).click()
    wait_for_toast(admin_driver, "Đã ngừng kinh doanh sản phẩm")

    # Frontend checks collection, cart, and orders
    frontend_login_with_token(second_driver, user["token"], "/collection")
    WebDriverWait(second_driver, 15).until(EC.visibility_of_element_located((By.ID, f"product-card-{py['_id']}")))
    assert len(second_driver.find_elements(By.ID, f"product-card-{px['_id']}")) == 0

    second_driver.find_element(By.ID, "nav-cart-link").click()
    WebDriverWait(second_driver, 15).until(EC.visibility_of_element_located((By.ID, f"cart-item-{py['_id']}-L")))
    assert len(second_driver.find_elements(By.ID, f"cart-item-{px['_id']}-M")) == 0
    assert second_driver.find_element(By.ID, "nav-cart-count").text.strip() == "1"
    assert second_driver.find_element(By.ID, "cart-total").text.strip() == "230.000 ₫"

    second_driver.get(f"{FRONTEND_URL}/orders")
    WebDriverWait(second_driver, 15).until(EC.visibility_of_element_located((By.ID, "order-item-discontinued-0")))
    assert second_driver.find_element(By.ID, "order-item-discontinued-0").text.strip() == "Đã ngừng kinh doanh"

    admin_driver.find_element(By.ID, "sidebar-orders-link").click()
    row = WebDriverWait(admin_driver, 15).until(EC.visibility_of_element_located((By.ID, f"admin-order-row-{oid}")))
    assert "Đã ngừng kinh doanh" in row.text
    assert "180.000 ₫" in admin_driver.find_element(By.ID, f"admin-order-amount-{oid}").text


def test_TC_M15_003_race_condition_discontinued_at_place_order(admin_driver, second_driver, created_product_tracker):
    uid = uuid.uuid4().hex[:6]
    pz = _create_test_product_api(f"[AUTO_TEST_M15] SPZ {uid}", 250000)
    created_product_tracker.append(pz["_id"])

    user = register_temp_user("m15_race_checkout")
    requests.post(f"{BACKEND_URL}/api/cart/add", headers={"token": user["token"]}, json={"itemId": pz["_id"], "size": "M"}, timeout=15)

    # Customer opens /place-order with SPZ loaded
    frontend_login_with_token(second_driver, user["token"], "/place-order")
    WebDriverWait(second_driver, 15).until(EC.visibility_of_element_located((By.ID, "place-order-form")))
    wait_for_cart_count(second_driver, "1")
    WebDriverWait(second_driver, 15).until(lambda d: d.find_element(By.ID, "cart-subtotal").text.strip() != "0 ₫")
    _fill_delivery_form(second_driver)

    # Admin soft-deletes SPZ in parallel tab
    admin_driver.find_element(By.ID, "sidebar-list-link").click()
    WebDriverWait(admin_driver, 15).until(EC.visibility_of_element_located((By.ID, f"remove-product-btn-{pz['_id']}"))).click()
    wait_for_toast(admin_driver, "Đã ngừng kinh doanh sản phẩm")

    # Customer tries COD
    second_driver.find_element(By.ID, "payment-method-cod").click()
    second_driver.find_element(By.ID, "place-order-submit-btn").click()
    msg_cod = wait_for_toast(second_driver, "đã ngừng kinh doanh")
    assert "đã ngừng kinh doanh" in msg_cod
    assert "/place-order" in second_driver.current_url

    # Customer tries MoMo
    dismiss_toasts(second_driver)
    second_driver.find_element(By.ID, "payment-method-momo").click()
    second_driver.find_element(By.ID, "place-order-submit-btn").click()
    msg_momo = wait_for_toast(second_driver, "đã ngừng kinh doanh")
    assert "đã ngừng kinh doanh" in msg_momo

    orders = requests.post(f"{BACKEND_URL}/api/order/userorders", json={}, headers={"token": user["token"]}, timeout=15).json().get("orders", [])
    assert len(orders) == 0


def test_TC_M15_004_race_condition_at_product_detail_and_deleted_url(admin_driver, second_driver, created_product_tracker):
    uid = uuid.uuid4().hex[:6]
    pk = _create_test_product_api(f"[AUTO_TEST_M15] SPK {uid}", 190000)
    created_product_tracker.append(pk["_id"])

    user = register_temp_user("m15_race_prod")
    frontend_login_with_token(second_driver, user["token"], f"/product/{pk['_id']}")
    WebDriverWait(second_driver, 15).until(EC.visibility_of_element_located((By.ID, "size-btn-M"))).click()

    # Admin soft-deletes SPK while customer is viewing product detail
    admin_driver.find_element(By.ID, "sidebar-list-link").click()
    WebDriverWait(admin_driver, 15).until(EC.visibility_of_element_located((By.ID, f"remove-product-btn-{pk['_id']}"))).click()
    wait_for_toast(admin_driver, "Đã ngừng kinh doanh sản phẩm")

    # Customer clicks Add to Cart -> backend rejects
    second_driver.find_element(By.ID, "add-to-cart-btn").click()
    msg = wait_for_toast(second_driver, "ngừng kinh doanh")
    assert "ngừng kinh doanh" in msg

    # Reload /product/{id} -> product detail / buy button no longer rendered
    second_driver.refresh()
    WebDriverWait(second_driver, 10).until(lambda d: d.execute_script("return document.readyState") == "complete")
    assert len(second_driver.find_elements(By.ID, "add-to-cart-btn")) == 0

    # Verify DB cart is actually empty
    cart_res = requests.post(f"{BACKEND_URL}/api/cart/get", json={}, headers={"token": user["token"]}, timeout=15).json()
    assert cart_res.get("cartData", {}) == {}


def test_TC_M15_005_sync_short_and_full_vnd_prices(admin_driver, second_driver, created_product_tracker):
    uid = uuid.uuid4().hex[:6]
    p_short = _create_test_product_api(f"[AUTO_TEST_M15] Short100 {uid}", 100)
    p_full = _create_test_product_api(f"[AUTO_TEST_M15] Full250k {uid}", 250000)
    created_product_tracker.extend([p_short["_id"], p_full["_id"]])

    user = register_temp_user("m15_vnd")
    requests.post(f"{BACKEND_URL}/api/cart/add", headers={"token": user["token"]}, json={"itemId": p_short["_id"], "size": "M"}, timeout=15)
    requests.post(f"{BACKEND_URL}/api/cart/add", headers={"token": user["token"]}, json={"itemId": p_full["_id"], "size": "M"}, timeout=15)

    frontend_login_with_token(second_driver, user["token"], "/cart")
    wait_for_cart_count(second_driver, "2")
    WebDriverWait(second_driver, 15).until(EC.visibility_of_element_located((By.ID, "cart-subtotal")))
    assert second_driver.find_element(By.ID, "cart-subtotal").text.strip() == "350.000 ₫"
    assert second_driver.find_element(By.ID, "cart-shipping-fee").text.strip() == "30.000 ₫"
    assert second_driver.find_element(By.ID, "cart-total").text.strip() == "380.000 ₫"

    second_driver.find_element(By.ID, "proceed-to-checkout-btn").click()
    WebDriverWait(second_driver, 15).until(EC.visibility_of_element_located((By.ID, "place-order-form")))
    _fill_delivery_form(second_driver)
    second_driver.find_element(By.ID, "payment-method-momo").click()
    second_driver.find_element(By.ID, "place-order-submit-btn").click()

    WebDriverWait(second_driver, 20).until(EC.visibility_of_element_located((By.ID, "momo-demo-page")))
    assert "380.000 ₫" in second_driver.find_element(By.ID, "momo-demo-amount").text
    oid = second_driver.find_element(By.ID, "momo-demo-order-id").text.strip()
    second_driver.find_element(By.ID, "momo-demo-success-btn").click()
    WebDriverWait(second_driver, 20).until(EC.visibility_of_element_located((By.ID, "orders-page")))

    admin_driver.find_element(By.ID, "sidebar-orders-link").click()
    WebDriverWait(admin_driver, 15).until(EC.visibility_of_element_located((By.ID, f"admin-order-row-{oid}")))
    assert admin_driver.find_element(By.ID, f"admin-order-amount-{oid}").text.strip() == "380.000 ₫"


def test_TC_M15_006_cancel_momo_keeps_cart_then_place_cod(admin_driver, second_driver, created_product_tracker):
    uid = uuid.uuid4().hex[:6]
    prod = _create_test_product_api(f"[AUTO_TEST_M15] CancelMoMo {uid}", 250000)
    created_product_tracker.append(prod["_id"])

    user = register_temp_user("m15_cancel")
    requests.post(f"{BACKEND_URL}/api/cart/add", headers={"token": user["token"]}, json={"itemId": prod["_id"], "size": "M"}, timeout=15)

    frontend_login_with_token(second_driver, user["token"], "/place-order")
    WebDriverWait(second_driver, 15).until(EC.visibility_of_element_located((By.ID, "place-order-form")))
    wait_for_cart_count(second_driver, "1")
    WebDriverWait(second_driver, 15).until(lambda d: d.find_element(By.ID, "cart-subtotal").text.strip() != "0 ₫")
    _fill_delivery_form(second_driver)
    second_driver.find_element(By.ID, "payment-method-momo").click()
    second_driver.find_element(By.ID, "place-order-submit-btn").click()

    WebDriverWait(second_driver, 20).until(EC.visibility_of_element_located((By.ID, "momo-demo-cancel-btn")))
    canceled_oid = second_driver.find_element(By.ID, "momo-demo-order-id").text.strip()
    second_driver.find_element(By.ID, "momo-demo-cancel-btn").click()

    WebDriverWait(second_driver, 20).until(EC.visibility_of_element_located((By.ID, "cart-page")))
    assert second_driver.find_element(By.ID, "nav-cart-count").text.strip() == "1"

    # Now place via COD
    second_driver.find_element(By.ID, "proceed-to-checkout-btn").click()
    WebDriverWait(second_driver, 15).until(EC.visibility_of_element_located((By.ID, "place-order-form")))
    _fill_delivery_form(second_driver)
    second_driver.find_element(By.ID, "payment-method-cod").click()
    second_driver.find_element(By.ID, "place-order-submit-btn").click()
    WebDriverWait(second_driver, 20).until(EC.visibility_of_element_located((By.ID, "orders-page")))

    user_orders = requests.post(f"{BACKEND_URL}/api/order/userorders", json={}, headers={"token": user["token"]}, timeout=15).json()["orders"]
    assert len(user_orders) == 1
    assert user_orders[0]["paymentMethod"] == "COD"
    assert user_orders[0]["_id"] != canceled_oid


def test_TC_M15_007_multi_user_session_isolation(driver, second_driver, created_product_tracker):
    uid = uuid.uuid4().hex[:6]
    p1 = _create_test_product_api(f"[AUTO_TEST_M15] UserA {uid}", 150000)
    p2 = _create_test_product_api(f"[AUTO_TEST_M15] UserB {uid}", 200000)
    created_product_tracker.extend([p1["_id"], p2["_id"]])

    user_a = register_temp_user("m15_ua")
    user_b = register_temp_user("m15_ub")
    requests.post(f"{BACKEND_URL}/api/cart/add", headers={"token": user_a["token"]}, json={"itemId": p1["_id"], "size": "M"}, timeout=15)
    requests.post(f"{BACKEND_URL}/api/cart/add", headers={"token": user_b["token"]}, json={"itemId": p2["_id"], "size": "L"}, timeout=15)
    requests.post(f"{BACKEND_URL}/api/cart/add", headers={"token": user_b["token"]}, json={"itemId": p2["_id"], "size": "L"}, timeout=15)

    frontend_login_with_token(driver, user_a["token"], "/place-order")
    frontend_login_with_token(second_driver, user_b["token"], "/cart")

    wait_for_cart_count(driver, "1")
    wait_for_cart_count(second_driver, "2")
    assert driver.find_element(By.ID, "nav-cart-count").text.strip() == "1"
    assert second_driver.find_element(By.ID, "nav-cart-count").text.strip() == "2"

    # User A places COD
    _fill_delivery_form(driver, "User", "A")
    driver.find_element(By.ID, "payment-method-cod").click()
    driver.find_element(By.ID, "place-order-submit-btn").click()
    WebDriverWait(driver, 20).until(EC.visibility_of_element_located((By.ID, "orders-page")))
    assert driver.find_element(By.ID, "nav-cart-count").text.strip() == "0"

    # User B's cart untouched, places MoMo
    second_driver.refresh()
    wait_for_cart_count(second_driver, "2")
    WebDriverWait(second_driver, 15).until(EC.visibility_of_element_located((By.ID, "proceed-to-checkout-btn"))).click()
    assert second_driver.find_element(By.ID, "nav-cart-count").text.strip() == "2"
    _fill_delivery_form(second_driver, "User", "B")
    second_driver.find_element(By.ID, "payment-method-momo").click()
    second_driver.find_element(By.ID, "place-order-submit-btn").click()
    WebDriverWait(second_driver, 20).until(EC.visibility_of_element_located((By.ID, "momo-demo-success-btn"))).click()
    WebDriverWait(second_driver, 20).until(EC.visibility_of_element_located((By.ID, "orders-page")))

    WebDriverWait(driver, 15).until(EC.visibility_of_element_located((By.ID, "order-item-0")))
    WebDriverWait(second_driver, 15).until(EC.visibility_of_element_located((By.ID, "order-item-0")))
    assert p1["name"] in driver.find_element(By.ID, "orders-list").text
    assert p2["name"] not in driver.find_element(By.ID, "orders-list").text
    assert p2["name"] in second_driver.find_element(By.ID, "orders-list").text
    assert p1["name"] not in second_driver.find_element(By.ID, "orders-list").text


def test_TC_M15_008_idor_momo_verify_cross_account_blocked(driver, second_driver, created_product_tracker):
    uid = uuid.uuid4().hex[:6]
    prod = _create_test_product_api(f"[AUTO_TEST_M15] IDOR {uid}", 250000)
    created_product_tracker.append(prod["_id"])

    user_a = register_temp_user("m15_idor_a")
    user_b = register_temp_user("m15_idor_b")

    res = requests.post(
        f"{BACKEND_URL}/api/order/momo",
        headers={"token": user_a["token"]},
        json={
            "items": [{**prod, "size": "M", "quantity": 1}],
            "amount": 280000,
            "address": {"fName": "A", "lName": "Victim", "email": "a@v.vn", "street": "1", "city": "Q1", "state": "HCM", "phone": "090"},
        },
        timeout=15,
    ).json()
    order_of_a = res["orderId"]

    # User B tries opening /verify?orderId=<orderOfA>&resultCode=0
    frontend_login_with_token(second_driver, user_b["token"], f"/verify?orderId={order_of_a}&resultCode=0")
    msg = wait_for_toast(second_driver, "không có quyền")
    assert "không có quyền" in msg
    WebDriverWait(second_driver, 15).until(EC.visibility_of_element_located((By.ID, "cart-page")))

    # Verify User A's order is still unpaid
    orders_a = requests.post(f"{BACKEND_URL}/api/order/userorders", json={}, headers={"token": user_a["token"]}, timeout=15).json()["orders"]
    assert orders_a[-1]["payment"] is False


def test_TC_M15_009_update_product_syncs_storefront_preserves_old_order_price(admin_driver, second_driver, created_product_tracker):
    uid = uuid.uuid4().hex[:6]
    old_name = f"[AUTO_TEST_M15] OldPrice {uid}"
    new_name = f"[AUTO_TEST_M15] NewPrice {uid}"
    prod = _create_test_product_api(old_name, 200000)
    created_product_tracker.append(prod["_id"])

    user = register_temp_user("m15_upd")
    requests.post(
        f"{BACKEND_URL}/api/order/place",
        headers={"token": user["token"]},
        json={
            "items": [{**prod, "size": "M", "quantity": 1}],
            "amount": 230000,
            "address": {"fName": "U", "lName": "P", "email": "u@p.vn", "street": "1", "city": "Q1", "state": "HCM", "phone": "090"},
        },
        timeout=15,
    )

    token = admin_login_token_via_api()
    upd = requests.put(
        f"{BACKEND_URL}/api/product/single",
        headers={"token": token},
        json={"id": prod["_id"], "name": new_name, "price": 320000},
        timeout=15,
    ).json()
    assert upd.get("success") is True

    frontend_login_with_token(second_driver, user["token"], f"/product/{prod['_id']}")
    WebDriverWait(second_driver, 15).until(EC.visibility_of_element_located((By.ID, "product-title")))
    assert second_driver.find_element(By.ID, "product-title").text.strip() == new_name
    assert second_driver.find_element(By.ID, "product-price").text.strip() == "320.000 ₫"

    second_driver.get(f"{FRONTEND_URL}/orders")
    WebDriverWait(second_driver, 15).until(EC.visibility_of_element_located((By.ID, "order-item-name-0")))
    assert second_driver.find_element(By.ID, "order-item-name-0").text.strip() == old_name
    assert second_driver.find_element(By.ID, "order-item-price-0").text.strip() == "200.000 ₫"


def test_TC_M15_010_multi_size_cart_remove_one_size_and_place_cod(admin_driver, second_driver, created_product_tracker):
    uid = uuid.uuid4().hex[:6]
    prod = _create_test_product_api(f"[AUTO_TEST_M15] MultiSize {uid}", 200000)
    created_product_tracker.append(prod["_id"])

    user = register_temp_user("m15_msize")
    frontend_login_with_token(second_driver, user["token"], f"/product/{prod['_id']}")

    WebDriverWait(second_driver, 15).until(EC.visibility_of_element_located((By.ID, "size-btn-M"))).click()
    for _ in range(2):
        second_driver.find_element(By.ID, "add-to-cart-btn").click()
        wait_for_toast(second_driver, "Đã thêm sản phẩm vào giỏ hàng!")
        dismiss_toasts(second_driver)

    second_driver.find_element(By.ID, "size-btn-L").click()
    second_driver.find_element(By.ID, "add-to-cart-btn").click()
    wait_for_toast(second_driver, "Đã thêm sản phẩm vào giỏ hàng!")
    dismiss_toasts(second_driver)

    second_driver.find_element(By.ID, "nav-cart-link").click()
    WebDriverWait(second_driver, 15).until(EC.visibility_of_element_located((By.ID, f"cart-item-{prod['_id']}-M")))
    assert second_driver.find_element(By.ID, f"cart-item-{prod['_id']}-L").is_displayed()

    dismiss_toasts(second_driver)
    second_driver.find_element(By.ID, f"cart-remove-{prod['_id']}-L").click()
    wait_for_toast(second_driver, "Đã xóa sản phẩm khỏi giỏ hàng.")

    second_driver.refresh()
    WebDriverWait(second_driver, 15).until(EC.visibility_of_element_located((By.ID, f"cart-item-{prod['_id']}-M")))
    assert len(second_driver.find_elements(By.ID, f"cart-item-{prod['_id']}-L")) == 0
    assert second_driver.find_element(By.ID, "nav-cart-count").text.strip() == "2"
    assert second_driver.find_element(By.ID, "cart-total").text.strip() == "430.000 ₫"

    second_driver.find_element(By.ID, "proceed-to-checkout-btn").click()
    WebDriverWait(second_driver, 15).until(EC.visibility_of_element_located((By.ID, "place-order-form")))
    _fill_delivery_form(second_driver)
    second_driver.find_element(By.ID, "payment-method-cod").click()
    second_driver.find_element(By.ID, "place-order-submit-btn").click()
    WebDriverWait(second_driver, 20).until(EC.visibility_of_element_located((By.ID, "orders-page")))
    oid = requests.post(f"{BACKEND_URL}/api/order/userorders", json={}, headers={"token": user["token"]}, timeout=15).json()["orders"][-1]["_id"]

    admin_driver.find_element(By.ID, "sidebar-orders-link").click()
    row = WebDriverWait(admin_driver, 15).until(EC.visibility_of_element_located((By.ID, f"admin-order-row-{oid}")))
    assert "Số mặt hàng: 1" in row.text
    assert f"{prod['name']} x 2 (M)" in row.text
    assert "430.000 ₫" in admin_driver.find_element(By.ID, f"admin-order-amount-{oid}").text


def test_TC_M15_011_invalid_jwt_auto_session_recovery(driver, created_product_tracker):
    prods = requests.get(f"{BACKEND_URL}/api/product/list", timeout=15).json().get("products", [])
    assert len(prods) > 0
    pid = prods[0]["_id"]
    sz = prods[0]["sizes"][0]

    # Put forged JWT in localStorage and reload / -> ShopContext getUserCart auto-clears token cleanly
    frontend_login_with_token(driver, "eyJhbGciOiJIUzI1NiJ9.invalid.signature", "/")
    WebDriverWait(driver, 15).until(lambda d: d.execute_script("return localStorage.getItem('token');") in ("", None))
    assert driver.find_element(By.ID, "hero-section").is_displayed()

    # Verify backend authUser rejects forged JWT with invalidToken=true and guest add-to-cart still works cleanly
    api_res = requests.post(
        f"{BACKEND_URL}/api/cart/add",
        headers={"token": "eyJhbGciOiJIUzI1NiJ9.invalid.signature"},
        json={"itemId": pid, "size": sz},
        timeout=15,
    ).json()
    assert api_res.get("success") is False and api_res.get("invalidToken") is True

    driver.get(f"{FRONTEND_URL}/product/{pid}")
    WebDriverWait(driver, 15).until(EC.visibility_of_element_located((By.ID, f"size-btn-{sz}"))).click()
    driver.find_element(By.ID, "add-to-cart-btn").click()
    msg = wait_for_toast(driver, "Đã thêm sản phẩm vào giỏ hàng!")
    assert "Đã thêm sản phẩm vào giỏ hàng!" in msg
    assert driver.find_element(By.ID, "nav-cart-count").text.strip() == "1"


def test_TC_M15_012_offline_backend_resilience_frontend_and_admin(driver, second_driver):
    """Emulates network offline mode via Chrome DevTools Protocol to safely verify no React crash on Vercel."""
    driver.get(f"{FRONTEND_URL}/login")
    WebDriverWait(driver, 15).until(EC.visibility_of_element_located((By.ID, "auth-form")))
    second_driver.get(f"{ADMIN_URL}/")
    WebDriverWait(second_driver, 15).until(EC.visibility_of_element_located((By.ID, "admin-login-form")))

    set_network_offline(driver, True)
    set_network_offline(second_driver, True)
    try:
        driver.find_element(By.ID, "auth-email-input").send_keys("offline@test.vn")
        driver.find_element(By.ID, "auth-password-input").send_keys("12345678")
        driver.find_element(By.ID, "auth-submit-btn").click()
        fe_toast = wait_for_toast(driver, "Không thể kết nối máy chủ")
        assert "Không thể kết nối máy chủ" in fe_toast
        assert driver.find_element(By.ID, "auth-form").is_displayed()

        second_driver.find_element(By.ID, "admin-email-input").send_keys("offline-admin@test.vn")
        second_driver.find_element(By.ID, "admin-password-input").send_keys("offline-pass-123")
        second_driver.find_element(By.ID, "admin-login-submit-btn").click()
        ad_toast = wait_for_toast(second_driver, "Không thể kết nối máy chủ")
        assert "Không thể kết nối máy chủ" in ad_toast
        assert second_driver.find_element(By.ID, "admin-login-form").is_displayed()
    finally:
        set_network_offline(driver, False)
        set_network_offline(second_driver, False)
