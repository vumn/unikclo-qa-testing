import time
import pytest
import requests

# URL Backend deploy trên Vercel
BACKEND_URL = "https://ecommerce-backend-ten-gold.vercel.app"

ENDPOINTS = {
    "login": f"{BACKEND_URL}/api/user/login",
    "register": f"{BACKEND_URL}/api/user/register",
    "admin_login": f"{BACKEND_URL}/api/user/admin",
    "product_list": f"{BACKEND_URL}/api/product/list",
    "place_cod": f"{BACKEND_URL}/api/order/place",
    "place_momo": f"{BACKEND_URL}/api/order/momo",
    "user_orders": f"{BACKEND_URL}/api/order/userorders",
    "all_orders": f"{BACKEND_URL}/api/order/list",
    "update_status": f"{BACKEND_URL}/api/order/status"
}

USER_A = {
    "email": "hoangthaosl05@gmail.com",
    "password": "thao2005"
}

USER_B = {
    "email": "user_b_idor_test@gmail.com",
    "password": "Password@123"
}

# Tài khoản Admin trên Vercel
ADMIN_ACCOUNT = {
    "email": "admin@account.main",
    "password": "12345678"
}


def get_or_create_user_token(email, password, name="Auto Test User"):
    res = requests.post(ENDPOINTS["login"], json={"email": email, "password": password}).json()
    if res.get("success"):
        return res.get("token")
    reg = requests.post(ENDPOINTS["register"], json={"name": name, "email": email, "password": password}).json()
    assert reg.get("success") is True, f"Không thể đăng nhập/đăng ký {email}: {reg}"
    return reg.get("token")


@pytest.fixture(scope="module")
def setup_order_env():
    """Chuẩn bị Token User A, Token User B, Token Admin và 1 sản phẩm hợp lệ trên Vercel"""
    token_a = get_or_create_user_token(USER_A["email"], USER_A["password"], "User A")
    token_b = get_or_create_user_token(USER_B["email"], USER_B["password"], "User B")

    # Lấy Token Admin
    admin_res = requests.post(ENDPOINTS["admin_login"], json=ADMIN_ACCOUNT).json()
    assert admin_res.get("success") is True, f"Đăng nhập Admin thất bại: {admin_res}"
    admin_token = admin_res.get("token")

    # Lấy 1 sản phẩm đang kinh doanh từ server Vercel
    prod_res = requests.get(ENDPOINTS["product_list"]).json()
    products = prod_res.get("products", [])
    assert len(products) > 0, "Không lấy được danh sách sản phẩm từ Vercel!"
    active_products = [p for p in products if p.get("isAvailable", True) is not False]
    product = active_products[0] if active_products else products[0]
    size = product["sizes"][0] if product.get("sizes") else "M"

    sample_item = {
        "_id": product["_id"],
        "name": product["name"],
        "price": product["price"],
        "size": size,
        "quantity": 1
    }
    sample_address = {
        "firstName": "Thao",
        "lastName": "Hoang",
        "email": USER_A["email"],
        "street": "Nghia Do, Cau Giay",
        "city": "Ha Noi",
        "phone": "0987654321"
    }

    return {
        "token_a": token_a,
        "token_b": token_b,
        "admin_token": admin_token,
        "item": sample_item,
        "amount": product["price"] + 10000,
        "address": sample_address
    }


# ==============================================================================
# UW-TC-240: Đặt đơn COD thành công
# ==============================================================================
def test_uw_tc_240_place_cod_order_success(setup_order_env):
    headers_a = {"token": setup_order_env["token_a"]}
    payload = {
        "items": [setup_order_env["item"]],
        "amount": setup_order_env["amount"],
        "address": setup_order_env["address"]
    }

    res = requests.post(ENDPOINTS["place_cod"], json=payload, headers=headers_a)
    data = res.json()

    assert res.status_code == 200
    assert data.get("success") is True, f"Đặt đơn COD hợp lệ thất bại: {data}"


# ==============================================================================
# UW-TC-242: Chặn đặt COD khi chưa đăng nhập
# ==============================================================================
def test_uw_tc_242_block_cod_order_when_unauthenticated(setup_order_env):
    payload = {
        "items": [setup_order_env["item"]],
        "amount": setup_order_env["amount"],
        "address": setup_order_env["address"]
    }

    # Gửi request KHÔNG kèm header token
    res = requests.post(ENDPOINTS["place_cod"], json=payload)
    data = res.json()

    assert res.status_code in [401, 403] or data.get("success") is False, \
        f"Chưa đăng nhập nhưng hệ thống vẫn cho đặt đơn COD! Response: {data}"


# ==============================================================================
# UW-TC-243: Cô lập dữ liệu đơn hàng giữa các khách hàng
# ==============================================================================
def test_uw_tc_243_isolate_orders_between_customers(setup_order_env):
    headers_a = {"token": setup_order_env["token_a"]}
    headers_b = {"token": setup_order_env["token_b"]}

    # Lấy danh sách đơn hàng của User A
    orders_a = requests.post(ENDPOINTS["user_orders"], json={}, headers=headers_a).json().get("orders", [])
    assert len(orders_a) > 0, "User A chưa có đơn hàng để kiểm tra cô lập dữ liệu"
    ids_of_a = {o["_id"] for o in orders_a}

    # Lấy danh sách đơn hàng của User B
    orders_b = requests.post(ENDPOINTS["user_orders"], json={}, headers=headers_b).json().get("orders", [])
    ids_of_b = {o["_id"] for o in orders_b}

    # Đảm bảo không có đơn hàng nào của User A lọt sang danh sách của User B
    assert ids_of_a.isdisjoint(ids_of_b), \
        f"Lỗi cô lập dữ liệu: Đơn hàng của User A xuất hiện trong danh sách của User B!"


# ==============================================================================
# UW-TC-245: User chưa từng đặt đơn nào
# ==============================================================================
def test_uw_tc_245_user_with_no_orders():
    # Tạo nhanh một user mới tinh chưa từng đặt hàng
    brand_new_email = f"empty_order_{int(time.time())}@gmail.com"
    new_token = get_or_create_user_token(brand_new_email, "Password@123", "New Empty User")

    res = requests.post(ENDPOINTS["user_orders"], json={}, headers={"token": new_token}).json()

    assert res.get("success") is True
    assert res.get("orders") == [], f"User mới chưa đặt đơn nhưng danh sách orders không rỗng: {res.get('orders')}"


# ==============================================================================
# UW-TC-247: Admin cập nhật trạng thái đơn hàng qua từng bước
# ==============================================================================
def test_uw_tc_247_admin_update_order_status_steps(setup_order_env):
    headers_a = {"token": setup_order_env["token_a"]}
    headers_admin = {"token": setup_order_env["admin_token"]}

    # Lấy 1 đơn hàng của User A để Admin cập nhật
    orders_a = requests.post(ENDPOINTS["user_orders"], json={}, headers=headers_a).json().get("orders", [])
    assert len(orders_a) > 0
    target_order_id = orders_a[-1]["_id"]

    statuses = ["Packing", "Shipped", "Out for delivery", "Delivered"]
    for st in statuses:
        res = requests.post(
            ENDPOINTS["update_status"],
            json={"orderId": target_order_id, "status": st},
            headers=headers_admin
        ).json()
        assert res.get("success") is True, f"Admin cập nhật trạng thái '{st}' thất bại: {res}"


# ==============================================================================
# UW-TC-248: Chặn User thường gọi API quản lý đơn của Admin
# ==============================================================================
def test_uw_tc_248_block_normal_user_calling_admin_order_api(setup_order_env):
    # Dùng token của User A (khách hàng thường) gọi vào API quản lý toàn bộ đơn của Admin
    headers_a = {"token": setup_order_env["token_a"]}

    res = requests.post(ENDPOINTS["all_orders"], json={}, headers=headers_a)
    data = res.json()

    assert res.status_code in [401, 403] or data.get("success") is False, \
        f"Lỗ hổng phân quyền: User thường gọi được API lấy toàn bộ đơn của Admin! Response: {data}"


# ==============================================================================
# UW-TC-249: Khởi tạo giao dịch MoMo Demo hợp lệ
# ==============================================================================
def test_uw_tc_249_init_valid_momo_transaction(setup_order_env):
    headers_a = {"token": setup_order_env["token_a"]}
    payload = {
        "items": [setup_order_env["item"]],
        "amount": setup_order_env["amount"],
        "address": setup_order_env["address"]
    }

    res = requests.post(ENDPOINTS["place_momo"], json=payload, headers=headers_a)
    data = res.json()

    assert res.status_code == 200
    assert data.get("success") is True, f"Khởi tạo giao dịch MoMo hợp lệ thất bại: {data}"


# ==============================================================================
# UW-TC-250: Chặn số tiền không hợp lệ (< 1000 đ, 0, số âm, NaN)
# ==============================================================================
@pytest.mark.parametrize("invalid_amount", [500, 0, -10000, "NaN"])
def test_uw_tc_250_block_invalid_momo_amount(setup_order_env, invalid_amount):
    headers_a = {"token": setup_order_env["token_a"]}
    payload = {
        "items": [setup_order_env["item"]],
        "amount": invalid_amount,
        "address": setup_order_env["address"]
    }

    res = requests.post(ENDPOINTS["place_momo"], json=payload, headers=headers_a)

    # Server không được sập 500 và phải từ chối số tiền không hợp lệ
    assert res.status_code != 500, f"Server bị crash 500 khi nhận amount={invalid_amount}"
    assert res.status_code in [400, 422] or res.json().get("success") is False, \
        f"Hệ thống chấp nhận giao dịch MoMo với số tiền không hợp lệ ({invalid_amount})! Response: {res.text}"