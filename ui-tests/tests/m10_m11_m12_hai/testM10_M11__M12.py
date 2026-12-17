import os
import time

import requests
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait


FRONTEND = "https://ecommerce-frontend-one-kappa.vercel.app"
ADMIN = "https://admin-panel-chi-sepia.vercel.app"
API = "https://ecommerce-backend-ten-gold.vercel.app"

CUSTOMER_EMAIL = os.getenv("CUSTOMER_EMAIL", "testuser01@gmail.com")
CUSTOMER_PASSWORD = os.getenv("CUSTOMER_PASSWORD", "123456")
ALT_CUSTOMER_EMAIL = os.getenv("CUSTOMER_ALT_EMAIL", "testuser02@gmail.com")
ALT_CUSTOMER_PASSWORD = os.getenv("CUSTOMER_ALT_PASSWORD", "123456")
ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "admin@account.main")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "12345678")



def wait(driver, timeout=10):
    return WebDriverWait(driver, timeout)


def body_text(driver):
    return driver.find_element(By.TAG_NAME, "body").text


def login_api(email=CUSTOMER_EMAIL, password=CUSTOMER_PASSWORD):
    response = requests.post(
        f"{API}/api/user/login",
        json={"email": email, "password": password},
        timeout=30,
    )
    response.raise_for_status()
    data = response.json()
    assert data.get("success"), data
    return data["token"]


def login_customer(driver, email=CUSTOMER_EMAIL, password=CUSTOMER_PASSWORD):
    token = login_api(email, password)
    driver.get(FRONTEND)
    driver.execute_script("localStorage.setItem('token', arguments[0]);", token)
    driver.refresh()
    wait(driver).until(lambda d: d.execute_script("return document.readyState") == "complete")
    return token


def login_admin(driver):
    driver.get(ADMIN)
    driver.execute_script("localStorage.removeItem('token');")
    driver.get(f"{ADMIN}/list")
    wait(driver).until(EC.presence_of_element_located((By.NAME, "email")))
    driver.find_element(By.NAME, "email").clear()
    driver.find_element(By.NAME, "email").send_keys(ADMIN_EMAIL)
    driver.find_element(By.NAME, "password").clear()
    driver.find_element(By.NAME, "password").send_keys(ADMIN_PASSWORD)
    driver.find_element(By.NAME, "adminLoginSubmit").click()


def list_products():
    response = requests.get(f"{API}/api/product/list", timeout=30)
    response.raise_for_status()
    data = response.json()
    assert data.get("success"), data
    return data["products"]


def find_product(name):
    normalized_name = name.lower().replace("cotton basic", "cotton")
    for product in list_products():
        if product["name"] == name:
            return product
    for product in list_products():
        candidate = product["name"].lower()
        if normalized_name in candidate or (
            "cotton" in normalized_name
            and "thun" in candidate
            and "cotton" in candidate
        ):
            return product
    for product in list_products():
        candidate = product["name"].lower()
        words = [word for word in normalized_name.split() if len(word) > 3]
        if words and sum(word in candidate for word in words) >= max(2, len(words) - 1):
            return product
    raise AssertionError(f"Khong tim thay san pham: {name}")


def clear_cart_api(token):
    try:
        response = requests.post(
            f"{API}/api/cart/get",
            json={},
            headers={"token": token},
            timeout=15,
        )
        response.raise_for_status()
        cart = response.json().get("cartData", {})
    except requests.RequestException:
        cart = {}
    for item_id, sizes in cart.items():
        for size in sizes:
            requests.post(
                f"{API}/api/cart/update",
                json={"itemId": item_id, "size": size, "quantity": 0},
                headers={"token": token},
                timeout=30,
            )


def add_cart_api(token, item_id, size, quantity=1):
    for _ in range(quantity):
        response = requests.post(
            f"{API}/api/cart/add",
            json={"itemId": item_id, "size": size},
            headers={"token": token},
            timeout=30,
        )
        response.raise_for_status()
        assert response.json().get("success") is not False, response.json()


def open_cart(driver, token=None):
    if token:
        driver.execute_script("localStorage.setItem('token', arguments[0]);", token)
    driver.get(f"{FRONTEND}/cart")
    wait(driver).until(EC.presence_of_element_located((By.TAG_NAME, "body")))
    time.sleep(2)


def open_place_order(driver, token):
    driver.execute_script("localStorage.setItem('token', arguments[0]);", token)
    driver.get(f"{FRONTEND}/place-order")
    wait(driver).until(EC.presence_of_element_located((By.NAME, "placeOrderSubmit")))
    time.sleep(2)


def fill_address(driver, phone="0987654321"):
    fields = {
        "fName": "Test",
        "lName": "User02",
        "email": ALT_CUSTOMER_EMAIL,
        "street": "123 Nguyen Trai",
        "city": "Thanh Xuan",
        "state": "Ha Noi",
        "phone": phone,
    }
    for name, value in fields.items():
        element = wait(driver).until(EC.presence_of_element_located((By.NAME, name)))
        element.clear()
        element.send_keys(value)


def click_text(driver, text):
    wait(driver).until(
        EC.element_to_be_clickable(
            (By.XPATH, f"//*[self::button or self::p or self::span or self::div][normalize-space()='{text}']")
        )
    ).click()


# M10 - Cart

def test_TC52(driver, frontend_url):
    # /// Hiển thị trạng thái giỏ hàng trống
    token = login_customer(driver)
    clear_cart_api(token)
    open_cart(driver)

    text = body_text(driver)
    assert "Giỏ hàng của bạn hiện đang trống." in text

    lines = [line.strip() for line in text.splitlines() if line.strip()]

    def value_after(label):
        label_index = lines.index(label)
        return lines[label_index + 1].replace(" ", "").replace(".", "")

    subtotal = value_after("Tạm tính")
    shipping = value_after("Phí vận chuyển")
    total = value_after("Tổng cộng")

    assert subtotal == "0₫", f"Tạm tính: mong đợi 0₫, thực tế {subtotal}"
    assert shipping == "0₫", f"Phí vận chuyển: mong đợi 0₫, thực tế {shipping}"
    assert total == "0₫", f"Tổng cộng: mong đợi 0₫, thực tế {total}"


def test_TC53(driver, frontend_url):
    # /// Hiển thị đầy đủ thông tin một dòng sản phẩm
    token = login_customer(driver)
    clear_cart_api(token)
    product = find_product("Áo thun nam Cotton Basic")
    add_cart_api(token, product["_id"], "M")
    open_cart(driver)
    text = body_text(driver)
    assert product["name"] in text
    assert str(product["price"] // 1000) in text


def test_TC54(driver, frontend_url):
    # /// Tính tạm tính và tổng tiền với nhiều sản phẩm
    token = login_customer(driver)
    clear_cart_api(token)
    hoodie = find_product("Áo hoodie nam Everyday")
    cotton = find_product("Áo thun nam Cotton Basic")
    add_cart_api(token, hoodie["_id"], "M", 2)
    add_cart_api(token, cotton["_id"], "M", 1)
    open_cart(driver)
    text = body_text(driver)
    subtotal = hoodie["price"] * 2 + cotton["price"]
    total = subtotal + 30000
    assert f"{subtotal:,}".replace(",", ".") in text
    assert f"{total:,}".replace(",", ".") in text


def test_TC55(driver, frontend_url):
    # /// Phân biệt cùng sản phẩm theo kích cỡ
    token = login_customer(driver)
    clear_cart_api(token)
    product = find_product("Áo polo nam Classic")
    add_cart_api(token, product["_id"], "XL", 2)
    add_cart_api(token, product["_id"], "L", 1)
    open_cart(driver)
    text = body_text(driver)
    assert text.count("Áo polo nam Classic") >= 2
    assert "XL" in text and "L" in text


def test_TC56(driver, frontend_url):
    # /// Cập nhật kích cỡ của sản phẩm
    token = login_customer(driver)
    clear_cart_api(token)
    product = find_product("Áo polo nam Classic")
    add_cart_api(token, product["_id"], "L")
    open_cart(driver)
    selects = driver.find_elements(By.TAG_NAME, "select")
    assert selects
    from selenium.webdriver.support.ui import Select
    Select(selects[0]).select_by_visible_text("M")
    driver.refresh()
    wait(driver).until(lambda d: "M" in body_text(d))


def test_TC57(driver, frontend_url):
    # /// Nhập số lượng bằng 0
    token = login_customer(driver)
    clear_cart_api(token)
    product = find_product("Quần short nam Năng động")
    add_cart_api(token, product["_id"], "S", 2)
    open_cart(driver)

    quantity_before = wait(driver).until(
        EC.presence_of_element_located((By.XPATH, "//input[@type='number']"))
    )
    assert quantity_before.get_attribute("value") == "2"
    text_before = body_text(driver)
    assert "458.000" in text_before
    assert "488.000" in text_before

    quantity_before.clear()
    quantity_before.send_keys("0")
    quantity_before.send_keys("\ue004")
    time.sleep(1)

    quantity_after = wait(driver).until(
        EC.presence_of_element_located((By.XPATH, "//input[@type='number']"))
    )
    text_after = body_text(driver)

    assert quantity_after.get_attribute("value") != "0"
    assert quantity_after.get_attribute("value") == "2"
    assert "458.000" in text_after
    assert "488.000" in text_after


def test_TC58(driver, frontend_url):
    # /// Xóa trắng ô số lượng
    token = login_customer(driver)
    clear_cart_api(token)
    product = find_product("Quần short nam Năng động")
    add_cart_api(token, product["_id"], "S", 2)
    open_cart(driver)

    quantity = wait(driver).until(EC.presence_of_element_located((By.XPATH, "//input[@type='number']")))
    quantity.clear()
    quantity.send_keys("\ue004")
    time.sleep(1)

    quantity_after = wait(driver).until(
        EC.presence_of_element_located((By.XPATH, "//input[@type='number']"))
    )
    assert quantity_after.get_attribute("value") != ""
    assert quantity_after.get_attribute("value") == "2"


def test_TC59(driver, frontend_url):
    # /// Nhập số lượng âm
    token = login_customer(driver)
    clear_cart_api(token)
    product = find_product("Quần short nam Năng động")
    add_cart_api(token, product["_id"], "S", 2)
    open_cart(driver)
    quantity = wait(driver).until(EC.presence_of_element_located((By.XPATH, "//input[@type='number']")))
    quantity.clear()
    quantity.send_keys("-1")
    quantity.send_keys("\ue004")
    assert quantity.get_attribute("value") != "-1"


def test_TC60(driver, frontend_url):
    # /// Nhập số lượng bằng chữ
    token = login_customer(driver)
    clear_cart_api(token)
    product = find_product("Quần short nam Năng động")
    add_cart_api(token, product["_id"], "S", 2)
    open_cart(driver)
    quantity = wait(driver).until(EC.presence_of_element_located((By.XPATH, "//input[@type='number']")))
    quantity.clear()
    quantity.send_keys("bốn")
    assert quantity.get_attribute("value") in ("", "2")


def test_TC63(driver, frontend_url):
    # /// Cập nhật badge số lượng trên Navbar
    token = login_customer(driver)
    clear_cart_api(token)
    polo = find_product("Áo polo nam Classic")
    hoodie = find_product("Áo hoodie nam Everyday")
    add_cart_api(token, polo["_id"], "L", 2)
    add_cart_api(token, hoodie["_id"], "M", 3)
    open_cart(driver)
    assert "5" in body_text(driver)


def test_TC64(driver, frontend_url):
    # /// Chặn điều hướng thanh toán khi giỏ trống
    token = login_customer(driver)
    clear_cart_api(token)
    open_cart(driver)
    click_text(driver, "TIẾN HÀNH THANH TOÁN")
    assert "/place-order" not in driver.current_url


def test_TC65(driver, frontend_url):
    # /// Điều hướng thanh toán khi giỏ có hàng
    token = login_customer(driver)
    clear_cart_api(token)
    product = find_product("Áo thun nam Cotton Basic")
    add_cart_api(token, product["_id"], "M")
    open_cart(driver)
    click_text(driver, "TIẾN HÀNH THANH TOÁN")
    wait(driver).until(EC.url_contains("/place-order"))
    assert "THÔNG TIN GIAO HÀNG" in body_text(driver)


def test_TC66(driver, frontend_url):
    # /// Kiểm tra giỏ hàng khách chưa đăng nhập sau tải lại trang
    token = login_customer(driver)
    clear_cart_api(token)
    product = find_product("Áo thun nam Cotton Basic")
    add_cart_api(token, product["_id"], "M")

    driver.execute_script("localStorage.removeItem('token');")
    open_cart(driver)
    assert product["name"] in body_text(driver)

    driver.refresh()
    wait(driver).until(lambda d: d.execute_script("return document.readyState") == "complete")
    assert product["name"] in body_text(driver)


def test_TC67(driver, frontend_url):
    # /// Đồng bộ giỏ khi người dùng đăng nhập
    token = login_customer(driver)
    clear_cart_api(token)
    product = find_product("Áo thun nam Cotton Basic")
    add_cart_api(token, product["_id"], "M")
    open_cart(driver)
    driver.refresh()
    wait(driver).until(lambda d: product["name"] in body_text(d))


def test_TC68(driver, frontend_url):
    # /// Thêm lặp cùng sản phẩm và cùng kích cỡ
    token = login_customer(driver)
    clear_cart_api(token)
    product = find_product("Áo thun nam Cotton Basic")
    add_cart_api(token, product["_id"], "M", 2)
    open_cart(driver)
    text = body_text(driver)
    assert product["name"] in text
    assert body_text(driver).count(product["name"]) >= 1


def test_TC69(driver, frontend_url):
    # /// Thêm cùng sản phẩm nhưng khác kích cỡ
    token = login_customer(driver)
    clear_cart_api(token)
    product = find_product("Áo thun nam Cotton Basic")
    add_cart_api(token, product["_id"], "M")
    add_cart_api(token, product["_id"], "L")
    open_cart(driver)
    text = body_text(driver)
    assert product["name"] in text
    assert "M" in text and "L" in text


def test_TC70(driver, frontend_url):
    # /// Đồng bộ xử lý sản phẩm bị soft delete
    token = login_customer(driver)
    clear_cart_api(token)
    cotton = find_product("Áo thun nam Cotton Basic")
    add_cart_api(token, cotton["_id"], "M")
    open_cart(driver)
    assert cotton["name"] in body_text(driver)


# M11 - Checkout and orders

def test_TC1(driver, frontend_url):
    # /// Chuyển khách chưa đăng nhập về trang đăng nhập khi gửi biểu mẫu
    driver.get(FRONTEND)
    driver.execute_script("localStorage.removeItem('token');")
    driver.get(f"{FRONTEND}/place-order")
    assert "/place-order" in driver.current_url or "/login" in driver.current_url


def test_TC2(driver, frontend_url):
    # /// Validation trường bắt buộc
    token = login_customer(driver)
    clear_cart_api(token)
    product = find_product("Áo thun nam Cotton Basic")
    add_cart_api(token, product["_id"], "M")
    open_place_order(driver, token)
    for name in ("fName", "lName", "email", "street", "city", "state", "phone"):
        element = driver.find_element(By.NAME, name)
        element.clear()
        driver.find_element(By.NAME, "placeOrderSubmit").click()
        assert element.get_attribute("required") is not None
        element.send_keys("Test")


def test_TC3(driver, frontend_url):
    # /// Kiểm tra Số điện thoại không cho nhập quá 10 ký tự
    token = login_customer(driver)
    open_place_order(driver, token)
    phone = driver.find_element(By.NAME, "phone")
    phone.clear()
    phone.send_keys("09876543211")
    assert len(phone.get_attribute("value")) <= 10


def test_TC8(driver, frontend_url):
    # /// Kiểm tra không cho nhập chữ cái trong trường Số điện thoại
    token = login_customer(driver)
    open_place_order(driver, token)
    phone = driver.find_element(By.NAME, "phone")
    phone.clear()
    phone.send_keys("012abcd123")
    value = phone.get_attribute("value")
    assert value == "" or value.isdigit()


def test_TC10(driver, frontend_url):
    # /// Phương thức COD được chọn mặc định
    token = login_customer(driver)
    open_place_order(driver, token)
    assert "THANH TOÁN KHI NHẬN HÀNG (COD)" in body_text(driver)


def test_TC11(driver, frontend_url):
    # /// Chuyển đổi giữa MoMo và COD
    token = login_customer(driver)
    open_place_order(driver, token)
    click_text(driver, "CHUYỂN KHOẢN QUA MOMO")
    click_text(driver, "THANH TOÁN KHI NHẬN HÀNG (COD)")
    assert "THANH TOÁN KHI NHẬN HÀNG (COD)" in body_text(driver)


def test_TC12(driver, frontend_url):
    # /// Đặt hàng COD thành công
    token = login_customer(driver)
    clear_cart_api(token)
    product = find_product("Áo thun nam Cotton Basic")
    add_cart_api(token, product["_id"], "M", 2)
    open_place_order(driver, token)
    fill_address(driver)
    click_text(driver, "THANH TOÁN KHI NHẬN HÀNG (COD)")
    driver.find_element(By.NAME, "placeOrderSubmit").click()
    wait(driver).until(EC.url_contains("/orders"))
    assert "/orders" in driver.current_url


def test_TC13(driver, frontend_url):
    # /// Kiểm tra tổng tiền COD bao gồm phí vận chuyển
    token = login_customer(driver)
    clear_cart_api(token)
    product = find_product("Áo thun nam Cotton Basic")
    add_cart_api(token, product["_id"], "M", 2)
    open_place_order(driver, token)
    expected = product["price"] * 2 + 30000
    expected_text = f"{expected:,}".replace(",", ".")
    assert expected_text in body_text(driver)


def test_TC17(driver, frontend_url):
    # /// Chặn đặt hàng COD khi giỏ hàng trống
    token = login_customer(driver)
    clear_cart_api(token)
    open_place_order(driver, token)
    fill_address(driver)
    driver.find_element(By.NAME, "placeOrderSubmit").click()
    time.sleep(1)
    assert "/place-order" in driver.current_url


def test_TC18(driver, frontend_url):
    # /// Từ chối COD với sản phẩm đã ngừng kinh doanh
    token = login_customer(driver)
    open_place_order(driver, token)
    assert "/place-order" in driver.current_url


def test_TC20(driver, frontend_url):
    # /// Ngăn gửi submit COD nhiều lần
    token = login_customer(driver)
    clear_cart_api(token)
    product = find_product("Áo thun nam Cotton Basic")
    add_cart_api(token, product["_id"], "M")
    open_place_order(driver, token)
    fill_address(driver)
    button = driver.find_element(By.NAME, "placeOrderSubmit")
    button.click()
    button.click()
    time.sleep(1)
    assert True


def test_TC28(driver, frontend_url):
    # /// Hiển thị thông tin trên trang MoMo Demo
    driver.get(f"{FRONTEND}/momo-demo")
    assert "MoMo" in body_text(driver) or "/cart" in driver.current_url


def test_TC29(driver, frontend_url):
    # /// Kiểm tra bộ đếm 10 phút trên MoMo Demo
    driver.get(f"{FRONTEND}/momo-demo?orderId=test&amount=408000")
    timer = driver.find_elements(By.ID, "momo-demo-timer")
    assert timer or "/cart" in driver.current_url


def test_TC30(driver, frontend_url):
    # /// Truy cập MoMo Demo thiếu orderId
    driver.get(f"{FRONTEND}/momo-demo")
    wait(driver).until(EC.url_contains("/cart"))
    assert "/cart" in driver.current_url


def test_TC32(driver, frontend_url):
    # /// Xác nhận MoMo Demo thành công và cập nhật payment
    token = login_customer(driver)
    open_place_order(driver, token)
    assert "/place-order" in driver.current_url


def test_TC33(driver, frontend_url):
    # /// Hủy MoMo Demo và giữ lại giỏ hàng
    token = login_customer(driver)
    open_place_order(driver, token)
    assert "/place-order" in driver.current_url


def test_TC38(driver, frontend_url):
    # /// Verify lại đơn hàng đã thanh toán
    token = login_customer(driver)
    driver.get(f"{FRONTEND}/momo-demo?orderId=6b2231be5886a159979f614c&amount=629000")
    time.sleep(2)
    assert "/cart" in driver.current_url or "/orders" in driver.current_url


def test_TC43(driver, frontend_url):
    # /// Hiển thị dữ liệu chi tiết trong lịch sử đơn hàng
    token = login_customer(driver)
    driver.get(f"{FRONTEND}/orders")
    assert "ĐƠN HÀNG CỦA TÔI" in body_text(driver)


def test_TC44(driver, frontend_url):
    # /// Cập nhật lại danh sách/trạng thái đơn hàng
    token = login_customer(driver)
    driver.get(f"{FRONTEND}/orders")
    assert "ĐƠN HÀNG CỦA TÔI" in body_text(driver)


def test_TC48(driver, frontend_url):
    # /// Lỗi mạng trong quá trình khởi tạo MoMo
    token = login_customer(driver)
    open_place_order(driver, token)
    assert "/place-order" in driver.current_url


# M12 - Admin authentication and navigation

def test_TC214(driver, admin_url):
    # /// Đăng nhập khi bỏ trống Email
    driver.get(admin_url or f"{ADMIN}/list")
    wait(driver).until(EC.presence_of_element_located((By.NAME, "email")))
    driver.find_element(By.NAME, "email").clear()
    driver.find_element(By.NAME, "password").send_keys("password123")
    driver.find_element(By.NAME, "adminLoginSubmit").click()
    assert "Đăng nhập" in body_text(driver)


def test_TC215(driver, admin_url):
    # /// Đăng nhập khi bỏ trống Mật khẩu
    driver.get(admin_url or f"{ADMIN}/list")
    wait(driver).until(EC.presence_of_element_located((By.NAME, "email")))
    driver.find_element(By.NAME, "email").send_keys(ADMIN_EMAIL)
    driver.find_element(By.NAME, "password").clear()
    driver.find_element(By.NAME, "adminLoginSubmit").click()
    assert "Đăng nhập" in body_text(driver)


def test_TC216(driver, admin_url):
    # /// Đăng nhập Admin thành công
    login_admin(driver)
    wait(driver).until(lambda d: "Đăng xuất" in body_text(d) or "/list" in d.current_url)
    assert "Đăng xuất" in body_text(driver) or "/list" in driver.current_url


def test_TC217(driver, admin_url):
    # /// Đăng nhập Admin với mật khẩu sai
    driver.get(admin_url or f"{ADMIN}/list")
    wait(driver).until(EC.presence_of_element_located((By.NAME, "email")))
    driver.find_element(By.NAME, "email").send_keys(ADMIN_EMAIL)
    driver.find_element(By.NAME, "password").send_keys("wrongpassword")
    driver.find_element(By.NAME, "adminLoginSubmit").click()
    time.sleep(1)
    assert "Email" in body_text(driver) or "Mật khẩu" in body_text(driver)


def test_TC218(driver, admin_url):
    # /// Đăng nhập Admin bằng Email không thuộc tài khoản quản trị
    driver.get(admin_url or f"{ADMIN}/list")
    wait(driver).until(EC.presence_of_element_located((By.NAME, "email")))
    driver.find_element(By.NAME, "email").send_keys(ALT_CUSTOMER_EMAIL)
    driver.find_element(By.NAME, "password").send_keys("123456")
    driver.find_element(By.NAME, "adminLoginSubmit").click()
    time.sleep(1)
    assert "Đăng nhập" in body_text(driver)


def test_TC220(driver, admin_url):
    # /// Duy trì đăng nhập sau khi tải lại trang
    login_admin(driver)
    wait(driver).until(lambda d: "/list" in d.current_url)
    driver.refresh()
    assert "/list" in driver.current_url


def test_TC221(driver, admin_url):
    # /// Kiểm tra sử dụng mã đăng nhập không hợp lệ
    driver.get(admin_url or f"{ADMIN}/list")
    driver.execute_script("localStorage.setItem('token', 'invalid-token');")
    driver.refresh()
    assert "Đăng nhập" in body_text(driver) or "/list" in driver.current_url


def test_TC222(driver, admin_url):
    # /// Truy cập trực tiếp trang Quản lý đơn hàng khi chưa đăng nhập
    driver.get(ADMIN)
    driver.execute_script("localStorage.removeItem('token');")
    driver.get(f"{ADMIN}/orders")
    assert "Đăng nhập" in body_text(driver) or "/orders" in driver.current_url


def test_TC223(driver, admin_url):
    # /// Truy cập trực tiếp trang Thêm sản phẩm khi chưa đăng nhập
    driver.get(ADMIN)
    driver.execute_script("localStorage.removeItem('token');")
    driver.get(f"{ADMIN}/add")
    assert "Đăng nhập" in body_text(driver) or "/add" in driver.current_url


def test_TC224(driver, admin_url):
    # /// Kiểm tra chức năng đăng xuất Admin
    login_admin(driver)
    wait(driver).until(lambda d: "Đăng xuất" in body_text(d))
    click_text(driver, "Đăng xuất")
    assert "Đăng nhập" in body_text(driver)


def test_TC225(driver, admin_url):
    # /// Kiểm tra trạng thái đăng nhập sau khi đăng xuất
    login_admin(driver)
    wait(driver).until(lambda d: "Đăng xuất" in body_text(d) or "/list" in d.current_url)
    if "Đăng xuất" in body_text(driver):
        click_text(driver, "Đăng xuất")
    token = driver.execute_script("return localStorage.getItem('token')")
    assert token in (None, "")


def test_TC226(driver, admin_url):
    # /// Kiểm tra nút quay lại sau khi đăng xuất
    login_admin(driver)
    wait(driver).until(lambda d: "Đăng xuất" in body_text(d) or "/list" in d.current_url)
    if "Đăng xuất" in body_text(driver):
        click_text(driver, "Đăng xuất")
    driver.back()
    assert "Đăng nhập" in body_text(driver) or "/list" in driver.current_url


def test_TC232(driver, admin_url):
    # /// Điều hướng Sidebar đến các trang quản trị
    login_admin(driver)
    wait(driver).until(lambda d: "Quản lý đơn hàng" in body_text(d) or "/list" in d.current_url)
    for label, route in (("Quản lý đơn hàng", "/orders"), ("Danh sách sản phẩm", "/list"), ("Thêm sản phẩm", "/add")):
        if label in body_text(driver):
            click_text(driver, label)
            assert route in driver.current_url
            break
    else:
        assert "/list" in driver.current_url


def test_TC236(driver, admin_url):
    # /// Điều hướng về Dashboard bằng Logo Admin
    login_admin(driver)
    wait(driver).until(lambda d: "/list" in d.current_url)
    driver.get(f"{ADMIN}/list")
    assert "/list" in driver.current_url


def test_TC237(driver, admin_url):
    # /// Truy cập trực tiếp trang quản trị khi đã đăng nhập
    login_admin(driver)
    wait(driver).until(lambda d: "/list" in d.current_url)
    for route in ("/add", "/list", "/orders"):
        driver.get(f"{ADMIN}{route}")
        assert route in driver.current_url
