import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';
import dotenv from 'dotenv';
import newman from 'newman';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const apiTestsRoot = path.resolve(__dirname, '..');
const repoRoot = path.resolve(apiTestsRoot, '..');

dotenv.config({ path: path.join(repoRoot, '.env') });

const baseUrl = (process.env.TEST_BASE_URL || 'https://ecommerce-backend-ten-gold.vercel.app').replace(/\/+$/, '');
const adminEmail = process.env.ADMIN_EMAIL || '';
const adminPassword = process.env.ADMIN_PASSWORD || '';

if (!adminEmail || !adminPassword) {
  console.error('Thiếu ADMIN_EMAIL hoặc ADMIN_PASSWORD. Hãy copy .env.example thành .env ở thư mục gốc và điền giá trị.');
  process.exit(1);
}

const collectionPath = path.join(apiTestsRoot, 'collections', 'M01_M02_M03_Auth_Product_Cart.postman_collection.json');
const reportPath = path.join(apiTestsRoot, 'reports', 'Unikclo_API_Report_M01_M02_M03.html');

const collectionObj = JSON.parse(fs.readFileSync(collectionPath, 'utf8'));
const overrides = { baseUrl, adminEmail, adminPassword };
collectionObj.variable = (collectionObj.variable || []).map((v) =>
  Object.prototype.hasOwnProperty.call(overrides, v.key) ? { ...v, value: overrides[v.key] } : v
);

console.log(`Đang chạy Newman 35 Test Cases (M01, M02, M03) vào: ${baseUrl}`);

newman.run(
  {
    collection: collectionObj,
    workingDir: apiTestsRoot,
    reporters: ['cli', 'htmlextra'],
    reporter: {
      htmlextra: {
        export: reportPath,
        title: 'Unikclo Backend API — Báo cáo Kiểm thử Tự động (M01, M02, M03 — 35 TC)',
        browserTitle: 'Unikclo API Test Report (M01-M03)',
        darkTheme: false,
        showEnvironmentData: false,
        showGlobalData: false,
        skipHeaders: ['token', 'authorization'],
        skipSensitiveData: true,
        timezone: 'Asia/Ho_Chi_Minh',
      },
    },
  },
  (err, summary) => {
    if (err) {
      console.error('Lỗi khi chạy Newman:', err);
      process.exit(1);
    }
    const stats = summary.run.stats;
    const failures = summary.run.failures || [];
    console.log('\n========================================');
    console.log(`Test Cases: ${stats.testScripts.total} (failed: ${stats.testScripts.failed})`);
    console.log(`Requests:   ${stats.requests.total} (failed: ${stats.requests.failed})`);
    console.log(`Assertions: ${stats.assertions.total} (failed: ${stats.assertions.failed})`);
    console.log(`HTML Report: ${reportPath}`);
    console.log('========================================');
    if (failures.length > 0) {
      process.exit(1);
    }
  }
);

