# Deploy miễn phí lên Cloudflare Workers + D1

## Cài một lần

1. Trong Cloudflare, vào **D1**, tạo database `cto-workspace` và chép ID vào `database_id` trong [wrangler.toml](wrangler.toml).
2. Ở thư mục repo, dùng Node.js 22 trở lên để tạo bảng trong database vừa tạo.

   ```bash
   npx wrangler login
   npx wrangler d1 migrations apply DB --remote
   ```

3. Mở Worker **cto-management** → **Settings → Variables and Secrets**. Tạo secret `CTO_PASSWORD` với mật khẩu ngẫu nhiên từ 24 ký tự.
4. Trong **Settings → Build**, kết nối repo GitHub, chọn nhánh `main`, để trống **Build command** và đặt **Deploy command** là `python3 scripts/stage_worker.py && uv run --locked pywrangler deploy`. Dùng tên Worker trùng với `name` trong [wrangler.toml](wrangler.toml). [Hướng dẫn kết nối GitHub](https://developers.cloudflare.com/workers/ci-cd/builds/)

## Deploy và mở app

Commit mã và ID database, rồi chạy `git push origin main`. Khi Cloudflare báo **Ready**, mở URL `workers.dev` của Worker. Đăng nhập bằng tên `cto` và mật khẩu ở bước 3. Các bản sau tự deploy khi push lên `main`.

## Chuyển dữ liệu đang có lên web

1. **Mở app trên máy.** Dùng cách bạn vẫn mở hằng ngày. Nếu dùng cấu hình mặc định, chạy `python3 app.py` rồi mở [127.0.0.1:8765](http://127.0.0.1:8765). Kiểm tra các dự án quen thuộc đã hiện.
2. **Tải dữ liệu xuống.** Trong app trên máy, vào **Sao lưu & dữ liệu → Xuất dữ liệu JSON**. Giữ tệp `cto-....json` vừa tải. Tệp chứa dự án, nhân sự và lịch sử.
3. **Mở app online.** Vào địa chỉ `workers.dev` sau khi deploy thành công. Đăng nhập bằng tên `cto` và mật khẩu đã đặt.
4. **Nhập tệp.** Vào **Sao lưu & dữ liệu → Nhập và ghi đè**, chọn tệp JSON ở bước 2, tích ô xác nhận rồi bấm **Lưu và ghi đè**. Bước này thay toàn bộ dữ liệu đang có trên web. Nếu web đã có dữ liệu cần giữ, hãy xuất thêm một tệp JSON từ web trước khi nhập.
5. **Kiểm tra.** Đợi báo **Đã nhập dữ liệu**, tải lại trang rồi mở **Dự án**, **Nhân sự** và **Log** để kiểm tra. Nút **Bản sao trước khi nhập** tải dữ liệu web ngay trước lần nhập gần nhất.

App trên máy và app online lưu dữ liệu riêng. Sau khi chuyển, hãy cập nhật dữ liệu trên web nếu bạn muốn dùng web làm bản chính. Bản online nhận yêu cầu nhập tối đa 8 MiB. Cấu hình sao lưu thư mục và Google Drive thuộc bản chạy trên máy.
