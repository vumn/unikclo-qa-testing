import pytest
import requests

# URL Backend deploy trên Vercel
BACKEND_URL = "https://ecommerce-backend-ten-gold.vercel.app"

ENDPOINTS = {
    "login": f"{BACKEND_URL}/api/user/login",
    "register": f"{BACKEND_URL}/api/user/register",
    "product_list": f"{BACKEND_URL}/api/product/list",
    "place_momo": f"{BACKEND_URL}/api/order/momo",
    "user_orders": f"{BACKEND_URL}/api/order/userorders",
    "verify_momo": f"{BACKEND_URL}/api/order/verifyMoMo",
    "momo_ipn": f"{BACKEND_URL}/api/order/momo-ipn"
}

USER_A = {
    "email": "hoangthaosl05@gmail.com",
    "password": "thao2005"
}

USER_B = {
    "email": "user_b_idor_test@gmail.com",
    "password": "Password@123"
}


def get_or_create_user_token(email, password, name="Auto Test User"):
    """Đăng nhập lấy token; nếu tài khoản chưa có trên Vercel thì tự động đăng ký mới"""
    res = requests.post(ENDPOINTS["login"], json={"email": email, "password": password}).json()
    if res.get("success"):
        return res.get("token")
    
    reg = requests.post(ENDPOINTS["register"], json={"name": name, "email": email, "password": password}).json()
    assert reg.get("success") is True, f"Không thể đăng nhập hoặc tạo tài khoản {email}: {reg}"
    return reg.get("token")


@pytest.fixture(scope="module")
def setup_test_data():
    """Tự động chuẩn bị Token User A, Token User B và tạo 1 đơn hàng MoMo thật trên Vercel"""
    token_a = get_or_create_user_token(USER_A["email"], USER_A["password"], "User A")
    token_b = get_or_create_user_token(USER_B["email"], USER_B["password"], "User B")
    headers_a = {"token": token_a}

    # 1. Lấy danh sách sản phẩm thật có sẵn trên server Vercel
    prod_res = requests.get(ENDPOINTS["product_list"]).json()
    products = prod_res.get("products", [])
    assert len(products) > 0, f"Không lấy được danh sách sản phẩm từ {ENDPOINTS['product_list']}: {prod_res}"
    
    # Chọn 1 sản phẩm đang kinh doanh (không bị đánh dấu ngừng bán nếu có trường trạng thái)
    active_products = [p for p in products if p.get("isAvailable", True) is not False]
    real_product = active_products[0] if active_products else products[0]
    size = real_product["sizes"][0] if real_product.get("sizes") else "M"

    # 2. Tạo một đơn hàng MoMo bằng sản phẩm thật cho User A
    order_payload = {
        "items": [{
            "_id": real_product["_id"],
            "name": real_product["name"],
            "price": real_product["price"],
            "size": size,
            "quantity": 1
        }],
        "amount": real_product["price"] + 10000,
        "address": {
            "firstName": "Thao",
            "lastName": "Hoang",
            "email": USER_A["email"],
            "street": "Nghia Do, Cau Giay",
            "city": "Ha Noi",
            "phone": "0987654321"
        }
    }
    place_res = requests.post(ENDPOINTS["place_momo"], json=order_payload, headers=headers_a).json()

    # 3. Lấy danh sách đơn hàng của User A để lấy _id đơn hàng mới nhất
    orders_res = requests.post(ENDPOINTS["user_orders"], json={}, headers=headers_a).json()
    orders = orders_res.get("orders", [])
    assert len(orders) > 0, f"Không tạo được đơn hàng MoMo cho User A! API trả về: {place_res}"
    
    order_id_a = orders[-1]["_id"]
    return {
        "token_a": token_a,
        "token_b": token_b,
        "order_id_a": order_id_a,
        "amount": order_payload["amount"]
    }


# ==============================================================================
# UW-TC-253: Tính bất biến (Idempotency) khi gọi xác thực lặp lại 2 lần
# ==============================================================================
def test_uw_tc_253_momo_verify_idempotency(setup_test_data):
    headers = {"token": setup_test_data["token_a"]}
    payload = {
        "orderId": setup_test_data["order_id_a"],
        "resultCode": "0"
    }

    res1 = requests.post(ENDPOINTS["verify_momo"], json=payload, headers=headers)
    res2 = requests.post(ENDPOINTS["verify_momo"], json=payload, headers=headers)

    assert res1.status_code == 200
    assert res2.status_code == 200
    assert res2.json().get("success") is not None


# ==============================================================================
# UW-TC-254: Xác thực MoMo Demo khi khách hủy giao dịch (resultCode = "1006")
# ==============================================================================
def test_uw_tc_254_momo_verify_cancelled(setup_test_data):
    headers = {"token": setup_test_data["token_a"]}
    payload = {
        "orderId": setup_test_data["order_id_a"],
        "resultCode": "1006"
    }

    res = requests.post(ENDPOINTS["verify_momo"], json=payload, headers=headers)
    data = res.json()

    assert data.get("success") is False, f"Khách hủy giao dịch (1006) nhưng hệ thống vẫn báo thành công: {data}"


# ==============================================================================
# UW-TC-255: Bảo mật chéo tài khoản (IDOR): User B xác thực đơn của User A
# ==============================================================================
def test_uw_tc_255_momo_verify_idor_cross_account(setup_test_data):
    headers_b = {"token": setup_test_data["token_b"]}
    payload = {
        "orderId": setup_test_data["order_id_a"],
        "resultCode": "0"
    }

    res = requests.post(ENDPOINTS["verify_momo"], json=payload, headers=headers_b)
    data = res.json()

    assert res.status_code in [401, 403] or data.get("success") is False, \
        f"Lỗ hổng IDOR: User B xác thực được đơn hàng của User A! Response: {data}"


# ==============================================================================
# UW-TC-256: Gửi orderId sai định dạng hoặc không tồn tại
# ==============================================================================
@pytest.mark.parametrize("invalid_order_id", [
    "order_id_sai_dinh_dang_123",
    "000000000000000000000000"
])
def test_uw_tc_256_momo_verify_invalid_order_id(setup_test_data, invalid_order_id):
    headers = {"token": setup_test_data["token_a"]}
    payload = {
        "orderId": invalid_order_id,
        "resultCode": "0"
    }

    res = requests.post(ENDPOINTS["verify_momo"], json=payload, headers=headers)
    
    assert res.status_code != 500, f"Server bị crash 500 khi nhận orderId={invalid_order_id}"
    assert res.status_code in [400, 404] or res.json().get("success") is False


# ==============================================================================
# UW-TC-258: IPN callback sai chữ ký giả mạo
# ==============================================================================
def test_uw_tc_258_momo_ipn_invalid_signature(setup_test_data):
    fake_ipn_payload = {
        "partnerCode": "MOMO",
        "orderId": setup_test_data["order_id_a"],
        "requestId": "req_123456",
        "amount": setup_test_data["amount"],
        "orderInfo": "Thanh toan don hang",
        "orderType": "momo_wallet",
        "transId": 123456789,
        "resultCode": 0,
        "message": "Successful.",
        "payType": "qr",
        "responseTime": 1700000000000,
        "extraData": "",
        "signature": "chu_ky_gia_mao_khong_hop_le_123456789"
    }

    res = requests.post(ENDPOINTS["momo_ipn"], json=fake_ipn_payload)
    
    assert res.status_code in [400, 401, 403] or res.json().get("success") is False, \
        f"Hệ thống chấp nhận IPN callback có chữ ký giả mạo! Response: {res.text}"