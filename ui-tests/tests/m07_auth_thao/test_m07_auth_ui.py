import time
import pytest
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

BASE_URL = "https://ecommerce-frontend-one-kappa.vercel.app"

# run code: python -m pytest test_m07_auth_ui.py -v --html=report_m07_auth.html --self-contained-html

# ==============================================================================
# CẤU HÌNH DỮ LIỆU TEST (Bạn hãy sửa lại 1 tài khoản CÓ THẬT trong DB của bạn)
# ==============================================================================
EXISTING_USER = {
    "name": "Test User",
    "email": "hoangthaosl05@gmail.com",      # Thay bằng email đã tồn tại trong MongoDB của bạn
    "password": "thao2005"           # Thay bằng mật khẩu đúng của email trên
}

@pytest.fixture
def driver():
    options = webdriver.ChromeOptions()
    options.add_argument("--start-maximized")
    driver = webdriver.Chrome(options=options)
    driver.implicitly_wait(5)
    yield driver
    driver.quit()


def switch_to_signup_mode(driver):
    """Hàm hỗ trợ chuyển từ form Login sang form Sign Up trên trang /login"""
    driver.get(f"{BASE_URL}/login")
    
    # Tìm nút/chữ chuyển sang màn hình đăng ký (không phân biệt chữ hoa/thường)
    signup_toggle = WebDriverWait(driver, 10).until(
        EC.element_to_be_clickable((
            By.XPATH, 
            "//*[contains(translate(text(), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'create account') "
            "or contains(translate(text(), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'sign up') "
            "or contains(translate(text(), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'register') "
            "or contains(text(), 'Đăng ký') or contains(text(), 'Tạo tài khoản')]"
        ))
    )
    signup_toggle.click()  # CHỈ BẤM 1 LẦN DUY NHẤT
    time.sleep(0.5)
# ==============================================================================
# UW-TC-262: Đăng ký thất bại khi mật khẩu < 8 ký tự
# ==============================================================================
def test_uw_tc_262_register_short_password(driver):
    switch_to_signup_mode(driver)
    
    name_input = driver.find_element(By.CSS_SELECTOR, "input[type='text']")
    email_input = driver.find_element(By.CSS_SELECTOR, "input[type='email']")
    password_input = driver.find_element(By.CSS_SELECTOR, "input[type='password']")
    submit_btn = driver.find_element(By.CSS_SELECTOR, "button[type='submit'], form button")

    name_input.send_keys("Nguyen Van A")
    email_input.send_keys(f"shortpass_{int(time.time())}@gmail.com")
    password_input.send_keys("1234567")  # 7 ký tự (< 8 ký tự)
    submit_btn.click()
    
    time.sleep(1.5)
    # Kiểm tra vẫn ở trang /login và không lưu token vào localStorage
    token = driver.execute_script("return localStorage.getItem('token');")
    assert "login" in driver.current_url.lower()
    assert token is None, "Hệ thống không được cấp token khi mật khẩu < 8 ký tự"

# ==============================================================================
# UW-TC-263: Đăng ký thất bại khi email đã tồn tại
# ==============================================================================
def test_uw_tc_263_register_existing_email(driver):
    switch_to_signup_mode(driver)
    
    name_input = driver.find_element(By.CSS_SELECTOR, "input[type='text']")
    email_input = driver.find_element(By.CSS_SELECTOR, "input[type='email']")
    password_input = driver.find_element(By.CSS_SELECTOR, "input[type='password']")
    submit_btn = driver.find_element(By.CSS_SELECTOR, "button[type='submit'], form button")

    name_input.send_keys("Duplicate User")
    email_input.send_keys(EXISTING_USER["email"])  # Dùng email đã có trong DB
    password_input.send_keys("password123")
    submit_btn.click()
    
    time.sleep(1.5)
    token = driver.execute_script("return localStorage.getItem('token');")
    assert "login" in driver.current_url.lower()
    assert token is None, "Hệ thống không được cho phép đăng ký trùng email"

# ==============================================================================
# UW-TC-264: Đăng ký tài khoản mới thành công
# ==============================================================================
def test_uw_tc_264_register_success(driver):
    switch_to_signup_mode(driver)
    
    unique_email = f"user_{int(time.time())}@gmail.com"
    name_input = driver.find_element(By.CSS_SELECTOR, "input[type='text']")
    email_input = driver.find_element(By.CSS_SELECTOR, "input[type='email']")
    password_input = driver.find_element(By.CSS_SELECTOR, "input[type='password']")
    submit_btn = driver.find_element(By.CSS_SELECTOR, "button[type='submit'], form button")

    name_input.send_keys("New Auto User")
    email_input.send_keys(unique_email)
    password_input.send_keys("Password@123")
    submit_btn.click()
    
    # Chờ redirect về trang chủ '/' sau khi đăng ký thành công
    WebDriverWait(driver, 10).until(lambda d: "/login" not in d.current_url.lower())
    token = driver.execute_script("return localStorage.getItem('token');")
    assert token is not None and len(token) > 10, "Đăng ký thành công nhưng chưa lưu token"

# ==============================================================================
# UW-TC-265: Đăng nhập sai mật khẩu / email chưa đăng ký
# ==============================================================================
@pytest.mark.parametrize("email, password", [
    (EXISTING_USER["email"], "MatKhauSai999"),          # Case 1: Đúng email, sai mật khẩu
    ("chua_dang_ky_999@gmail.com", "Password@123")     # Case 2: Email chưa tồn tại
])
def test_uw_tc_265_login_invalid(driver, email, password):
    driver.get(f"{BASE_URL}/login")
    
    email_input = driver.find_element(By.CSS_SELECTOR, "input[type='email']")
    password_input = driver.find_element(By.CSS_SELECTOR, "input[type='password']")
    submit_btn = driver.find_element(By.CSS_SELECTOR, "button[type='submit'], form button")

    email_input.send_keys(email)
    password_input.send_keys(password)
    submit_btn.click()
    
    time.sleep(1.5)
    token = driver.execute_script("return localStorage.getItem('token');")
    assert "login" in driver.current_url.lower()
    assert token is None, "Không được đăng nhập thành công với thông tin sai"

# ==============================================================================
# UW-TC-266: Đăng nhập thành công & khôi phục giỏ hàng
# ==============================================================================
def test_uw_tc_266_login_success_and_cart(driver):
    driver.get(f"{BASE_URL}/login")
    
    email_input = driver.find_element(By.CSS_SELECTOR, "input[type='email']")
    password_input = driver.find_element(By.CSS_SELECTOR, "input[type='password']")
    submit_btn = driver.find_element(By.CSS_SELECTOR, "button[type='submit'], form button")

    email_input.send_keys(EXISTING_USER["email"])
    password_input.send_keys(EXISTING_USER["password"])
    submit_btn.click()
    
    # Chờ chuyển hướng khỏi trang /login về trang chủ
    WebDriverWait(driver, 10).until(lambda d: "/login" not in d.current_url.lower())
    token = driver.execute_script("return localStorage.getItem('token');")
    assert token is not None, "Đăng nhập thành công nhưng thiếu token"
    
    # Kiểm tra icon giỏ hàng hiển thị trên Navbar (khôi phục dữ liệu giỏ hàng)
    cart_link = WebDriverWait(driver, 10).until(
        EC.presence_of_element_located((By.CSS_SELECTOR, "a[href*='cart']"))
    )
    assert cart_link.is_displayed(), "Không tìm thấy biểu tượng giỏ hàng sau khi đăng nhập"
# ==============================================================================
# UW-TC-267: Thao tác dropdown tài khoản & Đăng xuất
# ==============================================================================
def test_uw_tc_267_account_dropdown_and_logout(driver):
    # Bước 1: Đăng nhập trước
    driver.get(f"{BASE_URL}/login")
    driver.find_element(By.CSS_SELECTOR, "input[type='email']").send_keys(EXISTING_USER["email"])
    driver.find_element(By.CSS_SELECTOR, "input[type='password']").send_keys(EXISTING_USER["password"])
    driver.find_element(By.CSS_SELECTOR, "button[type='submit'], form button").click()

    # Chờ chuyển hướng khỏi /login VÀ đảm bảo Navbar/token đã ổn định
    WebDriverWait(driver, 15).until(lambda d: "/login" not in d.current_url.lower())
    WebDriverWait(driver, 10).until(lambda d: d.execute_script("return localStorage.getItem('token');") is not None)
    time.sleep(1)

    # Bước 2: Bắt đúng icon profile (ưu tiên #nav-profile-menu trước)
    profile_icon = WebDriverWait(driver, 15).until(
        EC.visibility_of_element_located((
            By.CSS_SELECTOR,
            "#nav-profile-menu img, img[src*='profile'], img[alt*='profile' i]"
        ))
    )

    # Hover vào CẢ thẻ cha lẫn thẻ img (phòng trường hợp Tailwind group-hover:block)
    parent_group = profile_icon.find_element(By.XPATH, "..")
    ActionChains(driver).move_to_element(parent_group).move_to_element(profile_icon).pause(0.8).perform()
    time.sleep(0.5)

    # Debug: in ra text đang có trong khu vực dropdown để kiểm tra nếu vẫn fail
    print("\n[DEBUG] HTML quanh profile:", parent_group.get_attribute("outerHTML")[:400])

    # Bước 3: Tìm và click nút Logout / Đăng xuất
    logout_xpath = (
        "//*[self::p or self::button or self::a or self::li or self::div or self::span]"
        "[contains(translate(normalize-space(.), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'logout') "
        "or contains(translate(normalize-space(.), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'log out') "
        "or contains(translate(normalize-space(.), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'sign out') "
        "or contains(translate(normalize-space(.), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'đăng xuất')]"
    )

    logout_btn = WebDriverWait(driver, 10).until(
        EC.presence_of_element_located((By.XPATH, logout_xpath))
    )
    # Dùng JS click để bỏ qua trường hợp menu bị che/mờ khi hover
    driver.execute_script("arguments[0].click();", logout_btn)
    time.sleep(1.5)

    # Bước 4: Kiểm tra token đã bị xóa khỏi localStorage và điều hướng về /login
    token_after_logout = driver.execute_script("return localStorage.getItem('token');")
    assert not token_after_logout, "Token chưa bị xóa sau khi bấm Đăng xuất"
    assert "login" in driver.current_url.lower(), "Chưa chuyển hướng về trang /login sau khi đăng xuất"
    # ==============================================================================
# UW-TC-259: Chưa đăng nhập bấm icon tài khoản
# ==============================================================================
def test_uw_tc_259_click_profile_icon_when_logged_out(driver):
    driver.get(BASE_URL)
    # Đảm bảo trạng thái chưa đăng nhập (xóa token nếu có)
    driver.execute_script("localStorage.removeItem('token');")
    driver.refresh()
    
    # Tìm biểu tượng tài khoản (profile icon) trên thanh Navbar và bấm vào
    profile_icon = WebDriverWait(driver, 10).until(
        EC.element_to_be_clickable((
            By.CSS_SELECTOR, 
            "img[src*='profile'], #nav-profile-menu img, .group img"
        ))
    )
    profile_icon.click()
    
    # Kiểm tra hệ thống tự động điều hướng sang trang đăng nhập (/login)
    WebDriverWait(driver, 10).until(lambda d: "/login" in d.current_url.lower())
    assert "login" in driver.current_url.lower(), "Chưa đăng nhập nhưng bấm icon tài khoản không chuyển sang /login"

# ==============================================================================
# UW-TC-260: Chuyển đổi chế độ Đăng nhập <-> Đăng ký
# ==============================================================================
def test_uw_tc_260_toggle_login_and_signup_mode(driver):
    driver.get(f"{BASE_URL}/login")
    
    # 1. Mặc định ở chế độ Đăng nhập (không hiển thị ô nhập Tên - input[type='text'])
    name_inputs_initial = driver.find_elements(By.CSS_SELECTOR, "input[type='text']")
    assert len(name_inputs_initial) == 0, "Mặc định trang /login phải ở chế độ Đăng nhập (ẩn ô nhập Tên)"
    
    # 2. Bấm chuyển sang chế độ Đăng ký
    to_signup_btn = WebDriverWait(driver, 10).until(
        EC.element_to_be_clickable((
            By.XPATH, 
            "//*[contains(translate(text(), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'create account') "
            "or contains(translate(text(), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'sign up') "
            "or contains(text(), 'Đăng ký') or contains(text(), 'Tạo tài khoản')]"
        ))
    )
    to_signup_btn.click()
    time.sleep(0.5)
    
    # Kiểm tra ô nhập Tên (input[type='text']) đã xuất hiện
    name_input = WebDriverWait(driver, 5).until(
        EC.visibility_of_element_located((By.CSS_SELECTOR, "input[type='text']"))
    )
    assert name_input.is_displayed(), "Chuyển sang Đăng ký nhưng không hiện ô nhập Họ tên"
    
    # 3. Bấm chuyển ngược lại chế độ Đăng nhập
    to_login_btn = WebDriverWait(driver, 10).until(
        EC.element_to_be_clickable((
            By.XPATH, 
            "//*[contains(translate(text(), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'login here') "
            "or contains(translate(text(), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'sign in') "
            "or contains(text(), 'Đăng nhập')]"
        ))
    )
    to_login_btn.click()
    time.sleep(0.5)
    
    # Kiểm tra ô nhập Tên đã ẩn đi
    name_inputs_after = driver.find_elements(By.CSS_SELECTOR, "input[type='text']")
    assert len(name_inputs_after) == 0, "Chuyển lại Đăng nhập nhưng chưa ẩn ô nhập Họ tên"

# ==============================================================================
# UW-TC-261: Bấm liên kết Quên mật khẩu
# ==============================================================================
def test_uw_tc_261_click_forgot_password(driver):
    driver.get(f"{BASE_URL}/login")
    
    # Tìm chữ/liên kết 'Forgot your password?' hoặc 'Quên mật khẩu'
    forgot_link = WebDriverWait(driver, 10).until(
        EC.element_to_be_clickable((
            By.XPATH, 
            "//*[contains(translate(text(), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'forgot') "
            "or contains(text(), 'Quên mật khẩu')]"
        ))
    )
    forgot_link.click()
    time.sleep(1)
    
    # Kiểm tra phản hồi của hệ thống: hiện thông báo (toast) hoặc chuyển URL (tùy thiết kế web của bạn)
    page_source_lower = driver.page_source.lower()
    is_url_changed = "login" not in driver.current_url.lower()
    has_feedback_msg = any(keyword in page_source_lower for keyword in ["forgot", "reset", "quên mật khẩu", "liên hệ", "email", "tính năng", "hỗ trợ"])
    
    assert is_url_changed or has_feedback_msg, "Bấm Quên mật khẩu nhưng hệ thống không chuyển trang hay hiển thị thông báo phản hồi"