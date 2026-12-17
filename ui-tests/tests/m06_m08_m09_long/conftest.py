"""Fixture riêng của M06, M08, M09 (driver dùng chung ở ui-tests/conftest.py)"""
import pytest
import requests

from common import API_URL, TEST_EMAIL, TEST_PASSWORD, get_products


@pytest.fixture(scope="session")
def products():
    """Danh sách sản phẩm đang bán (chỉ gọi API 1 lần)."""
    return get_products()


def clear_cart(token):
    """Xóa hết sản phẩm trong giỏ của tài khoản test."""
    headers = {"token": token}
    cart = requests.post(
        API_URL + "/api/cart/get", json={}, headers=headers, timeout=60
    ).json()["cartData"]

    for item_id, sizes in cart.items():
        for size in sizes:
            requests.post(
                API_URL + "/api/cart/update",
                json={"itemId": item_id, "size": size, "quantity": 0},
                headers=headers,
                timeout=60,
            )


@pytest.fixture
def user_token():
    """Đăng nhập tài khoản test, giỏ hàng luôn trống trước và sau test."""
    account = {"email": TEST_EMAIL, "password": TEST_PASSWORD}
    data = requests.post(API_URL + "/api/user/login", json=account, timeout=60).json()

    if not data["success"]:  # Lần chạy đầu tiên: chưa có tài khoản thì đăng ký
        account["name"] = "Auto Test"
        data = requests.post(
            API_URL + "/api/user/register", json=account, timeout=60
        ).json()

    token = data["token"]
    clear_cart(token)
    yield token
    clear_cart(token)
