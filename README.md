# CTO Workspace

Ứng dụng tiếng Việt để theo dõi danh mục dự án, mục tiêu kỹ thuật, nhân sự và rủi ro trên máy cá nhân.

## Chạy trên Chrome

Cần Python 3.10 trở lên. Trong thư mục chứa mã nguồn, chạy:

```bash
python3 app.py
```

Trên Windows có thể dùng `py -3 app.py`. Mở [CTO Workspace trên máy](http://127.0.0.1:8765) trong Chrome. Ứng dụng chỉ lắng nghe tại `127.0.0.1`. Giữ chương trình Python chạy để ứng dụng và lịch sao lưu hoạt động.

Để thử với dữ liệu mẫu, chạy `python3 app.py --demo --port 8766` và mở [không gian dùng thử](http://127.0.0.1:8766). Chế độ này mặc định dùng `demo-data/` và `demo-backups/` trong thư mục công cụ.

## Quy trình quản lý

1. **Dự án**. Tạo dự án với mục đích và ghi chú. Chọn dự án cha để tạo cây nhiều cấp. Từng dự án có thể đóng hoặc mở lại độc lập. Dùng bộ lọc **Đã đóng** để xem lại.
2. **Mục tiêu và rủi ro**. Cập nhật tiến độ từ 0 đến 100%, hạn và ghi chú cho mục tiêu dự án hoặc kỹ thuật. Tiến độ hiển thị là trung bình các mục tiêu trực tiếp. Điểm rủi ro bằng khả năng nhân ảnh hưởng, mỗi yếu tố từ 1 đến 5. Điểm từ 15 được theo dõi ở mức cao cho đến khi xử lý xong.
3. **Nhân sự và đánh giá**. Tạo hồ sơ nhân sự, rồi phân công theo vai trò và thời gian ở từng dự án. Ngày kết thúc là ngày đầu tiên phân công hết hiệu lực. Điều chuyển tạm thời tạo phân công trở về từ ngày quay lại. Điều chuyển lâu dài kết thúc phân công nguồn và mở phân công đích. Đánh giá dự án hoặc nhân sự theo thang 1–5 kèm nhận xét.
4. **Lịch sử và khôi phục**. Bấm **Lưu** ở mỗi biểu mẫu. Mở **Dòng thời gian** của dự án để xem cột mốc và các thay đổi. Trong **Lịch sử**, mở **Chi tiết thay đổi** để so sánh trước và sau, khôi phục mục xóa mềm hoặc hoàn tác. Nếu bản ghi đã đổi, hoàn tác các mốc mới hơn trước. Khi một hồ sơ còn được tham chiếu, công cụ yêu cầu xử lý các bản ghi liên quan trước khi xóa mềm.
5. **Báo cáo Excel**. Chọn báo cáo toàn bộ, chọn một hoặc nhiều dự án kèm tùy chọn gồm dự án con, hoặc chọn báo cáo nhân sự. Tệp có các trang tính tương ứng cho dự án, mục tiêu, rủi ro, cột mốc, nhân sự, phân công và đánh giá.

Khi thêm nhân sự, nhập họ tên để xem hồ sơ tương tự trong danh bạ. Có thể tìm bằng tên không dấu và mở hồ sơ từ gợi ý. Với hồ sơ tạo nhầm, chọn **Xóa hẳn** trong hồ sơ hoặc ở mốc xóa mềm trong **Lịch sử**, rồi xác nhận. Thao tác xóa hồ sơ và các thay đổi của hồ sơ khỏi dữ liệu đang dùng. Hồ sơ từng liên kết với phân công, đánh giá hoặc rủi ro cần được giữ để bảo toàn lịch sử. Tệp sao lưu có trước thời điểm xóa có thể còn chứa hồ sơ.

## Dữ liệu, nhập và sao lưu

SQLite và cài đặt nằm ngoài thư mục mã nguồn theo mặc định:

| Hệ điều hành | Thư mục dữ liệu |
| --- | --- |
| Linux | `$XDG_DATA_HOME/cto-workspace` hoặc `~/.local/share/cto-workspace` |
| Windows | `%LOCALAPPDATA%\CTO Workspace` |
| macOS | `~/Library/Application Support/CTO Workspace` |

Dùng `--data-dir /duong/dan` để chọn vị trí khác. Màn hình **Sao lưu & dữ liệu** hiển thị đường dẫn SQLite đang dùng.

- **Xuất dữ liệu JSON** chứa toàn bộ bản ghi nghiệp vụ, lịch sử và mục đã xóa mềm. **Nhập và ghi đè** thay thế toàn bộ phần dữ liệu này trong một giao dịch sau khi kiểm tra tệp. Bản sao trước khi nhập nằm trong thư mục sao lưu mặc định. Giới hạn mỗi yêu cầu nhập là 128 MiB. Cấu hình sao lưu và OAuth được thiết lập riêng cho từng máy.
- **Sao lưu tự động** được bật mặc định. Ứng dụng tạo một bản sao cho ngày hiện tại khi có dữ liệu và chương trình Python đang chạy. Đóng Chrome vẫn giữ được lịch sao lưu miễn là chương trình Python còn chạy. Để sao lưu sau khi máy khởi động, thiết lập lệnh chạy ứng dụng trong chương trình khởi động cùng phiên đăng nhập của hệ điều hành. Trên Linux có thể thêm `/usr/bin/python3 /duong/dan/tuyet/doi/app.py` vào Startup Applications. Trên Windows có thể tạo shortcut cho `py.exe -3 "C:\duong-dan\app.py"` trong thư mục mở từ `shell:startup`.
- **Nơi lưu** mặc định là `backups/` trong thư mục công cụ. Dùng `--backup-dir` để thay đổi mặc định hoặc nhập đường dẫn tuyệt đối đến thư mục khác trong màn hình cài đặt. **Sao lưu ngay** tạo một bản sao riêng có hậu tố để giữ cùng với bản sao hằng ngày.
- **Google Drive**. Chọn Google Drive và làm theo hướng dẫn trên màn hình để bật Drive API, tạo OAuth client loại Desktop app, nạp JSON rồi kết nối tài khoản. Công cụ dùng quyền `drive.file` và tạo các tệp sao lưu trong My Drive. Với ứng dụng OAuth External ở chế độ Testing, Google cấp refresh token có thời hạn bảy ngày. [OAuth dành cho ứng dụng máy tính](https://developers.google.com/identity/protocols/oauth2/native-app) · [Quyền Drive](https://developers.google.com/workspace/drive/api/guides/api-specific-auth) · [Thời hạn refresh token](https://developers.google.com/identity/protocols/oauth2#expiration)

## Quy chuẩn phiên bản dữ liệu

- SQLite dùng `PRAGMA user_version`. Phiên bản 1 có bảng `records` theo UUID, `events` theo thứ tự ghi và `metadata` cho phiên bản làm việc. Mỗi lần lưu nghiệp vụ kiểm tra liên kết, cập nhật dữ liệu và thêm lịch sử trong cùng giao dịch. Phiên bản làm việc thay đổi sau mỗi lần ghi để phát hiện biểu mẫu cũ giữa các cửa sổ.
- Tệp trao đổi có `format: "cto-workspace"`, `schema_version: 1`, `exported_at`, `records` và `events`. Một bản ghi có `id`, `kind`, `data` và `deleted`. Mỗi sự kiện có `id`, `at`, `action`, `undo_of` và danh sách cặp `before`/`after`. Các trường nghiệp vụ được định nghĩa trong `cto/domain.py`. Ngày nghiệp vụ dùng `YYYY-MM-DD`. Dấu thời gian dùng ISO 8601 có múi giờ.
- Khi đổi định dạng, tăng phiên bản và thêm bước chuyển đổi snapshot và SQLite. Phiên bản 1 kiểm tra định dạng và đối chiếu trạng thái nhập với lịch sử đã phát lại trước khi ghi đè.

## Kiểm thử và quản lý mã nguồn

```bash
python3 -m unittest discover -s tests -v
```

Git loại trừ dữ liệu, sao lưu mặc định và cấu hình OAuth. Khi tài khoản GitHub CLI đã được đăng nhập, có thể tạo kho riêng tư từ mã nguồn local và đẩy cả thẻ phiên bản:

```bash
gh repo create cto-workspace --private --source=. --remote=origin --push
git push origin --tags
```

Nếu đã có kho riêng tư trống, gắn địa chỉ kho đó vào `origin` rồi đẩy nhánh `main` và các thẻ. [Tài liệu GitHub CLI](https://cli.github.com/manual/gh_repo_create)
