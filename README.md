# Unikclo QA & Automation Testing

Kho lưu trữ mã nguồn kiểm thử tự động (**Postman/Newman** cho Backend API & **Python/Pytest/Selenium** cho Frontend/Admin) của hệ thống thương mại điện tử **Unikclo**.

- **Mã nguồn ứng dụng:** `vumn/ecommerce-clothes`
- **Jira & AIO Tests:** Project `UW` (*Unikclo-Website*)
- **Backend Deploy:** `https://ecommerce-backend-ten-gold.vercel.app`

---

## 1. Phân công kiểm thử (5 thành viên — 15 Module)

| Thành viên | Nhánh Git đề xuất | Module phụ trách | Jira Epics | Công cụ chính | Thư mục làm việc |
|---|---|---|---|---|---|
| **Minh Vũ Nguyễn** | `test/m01-m03-minhvu` | M01, M02, M03 (Backend Auth, Product, Cart — 35 TC) | `UW-59`, `UW-60`, `UW-61` | Postman + Newman | `api-tests/` |
| **Thao Hoàng** | `test/m04-m05-m07-thao` | M04, M05 (Backend Order/MoMo), M07 (FE Auth) | `UW-70`, `UW-71`, `UW-72` | Postman + Pytest/Selenium | `api-tests/` & `ui-tests/tests/m07_auth_thao/` |
| **Long Nguyễn** | `test/m06-m08-m09-long` | M06, M08, M09 (FE Home, Collection, Product Detail) | `UW-13`, `UW-14`, `UW-15` | Pytest + Selenium | `ui-tests/tests/m06_m08_m09_long/` |
| **Nguyễn Đức Hải** | `test/m10-m11-m12-hai` | M10, M11 (FE Cart/Order/MoMo), M12 (Admin Auth) | `UW-8`, `UW-103`, `UW-104` | Pytest + Selenium | `ui-tests/tests/m10_m11_m12_hai/` |
| **Hoàng Ngô** | `test/m13-m14-m15-hoang` | M13, M14 (Admin Product/Order), M15 (E2E) | `UW-107`, `UW-108`, `UW-109` | Pytest + Selenium | `ui-tests/tests/m13_m14_m15_hoang/` |

---

## 2. Cấu trúc thư mục

```text
Unikclo_QA_Testing/
├── README.md
├── .gitignore
├── api-tests/                                # Kiểm thử tự động Backend API (Postman + Newman)
│   ├── package.json
│   ├── fixtures/                             # 4 ảnh mẫu dùng cho test upload Cloudinary
│   ├── collections/
│   │   └── M01_M02_M03_Auth_Product_Cart.postman_collection.json
│   ├── scripts/
│   │   └── run_m01_m02_m03.mjs
│   └── reports/
│       └── Unikclo_API_Report_M01_M02_M03.html
└── ui-tests/                                 # Khung kiểm thử tự động UI (Python + Pytest + Selenium)
    ├── requirements.txt
    ├── pytest.ini
    ├── conftest.py
    ├── pages/
    └── tests/
        ├── m07_auth_thao/
        ├── m06_m08_m09_long/
        ├── m10_m11_m12_hai/
        └── m13_m14_m15_hoang/
```

---

## 3. Hướng dẫn thiết lập & chạy kiểm thử

### Bước 1: Tạo file `.env` cá nhân
Tạo file `.env` ở thư mục gốc của repo (file `.env` đã được chặn bởi `.gitignore`, **tuyệt đối không commit lên GitHub**) với các biến sau:

```env
TEST_BASE_URL=https://ecommerce-backend-ten-gold.vercel.app
FRONTEND_URL=https://ecommerce-frontend-one-kappa.vercel.app
ADMIN_URL=https://your-admin-site.vercel.app
ADMIN_EMAIL=<email_admin>
ADMIN_PASSWORD=<mat_khau_admin>
```

### Bước 2: Chạy kiểm thử tự động Backend API — Module 01, 02, 03 (35 TC)
```powershell
cd api-tests
npm install
npm run test:m01-m03
```
- Kết quả chạy tự động sinh báo cáo HTML tại: `api-tests/reports/Unikclo_API_Report_M01_M02_M03.html`.
- Hoặc import trực tiếp `api-tests/collections/M01_M02_M03_Auth_Product_Cart.postman_collection.json` vào ứng dụng Postman Desktop.

### Bước 3: Chạy kiểm thử tự động UI (Python + Pytest + Selenium)
```powershell
cd ui-tests
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pytest
```

---

## 4. Quy trình làm việc nhóm trên GitHub
1. Luôn kéo mới từ `main` và tạo nhánh riêng theo bảng phân công:
   ```bash
   git checkout main && git pull
   git checkout -b test/m06-m08-m09-long
   ```
2. Chỉ chỉnh sửa/thêm file trong thư mục được giao của mình (tránh xung đột merge).
3. Đặt tên commit rõ ràng (`test(m01-m03): ...`, `docs: ...`, `fix: ...`) và mở **Pull Request** vào `main`.

