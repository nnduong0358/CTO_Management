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

1. **Dự án**. Tên là trường bắt buộc. Chọn dự án cha để tạo cây nhiều cấp. Sau khi tạo, ứng dụng giữ nguyên trang đang xem. Các nhánh dự án con thu gọn mặc định. Dùng mũi tên cạnh tên dự án để mở từng nhánh hoặc bấm **Mở rộng tất cả**. Mỗi dự án cha hiển thị số mục con trực tiếp và số dự án lá ở mọi cấp trong nhánh. Thống kê theo trạng thái chỉ tính các dự án lá. Nhập **Link GitLab** khi cần, rồi bấm biểu tượng cạnh tên dự án để mở link trong tab mới. Bộ lọc **Đang mở** ẩn các dự án ngưng vận hành hoặc đã xóa server. Chọn **Tất cả** để xem toàn bộ. **Xóa hẳn** cần xác nhận và xóa kèm dữ liệu của dự án. Hãy chuyển hoặc xóa các dự án con trước khi xóa hẳn dự án cha.
2. **Mục tiêu và rủi ro**. Mỗi mục có tiến độ thủ công từ 0 đến 100% và nổi bật với nhãn **DONE** khi đạt 100%. Dự án con kế thừa các mục từ các cấp cha, đồng thời có thể tạo mục riêng. Số lượng trong mỗi danh sách gồm cả mục riêng và mục kế thừa. Chỉnh thông tin chung hoặc xóa mềm ở mục gốc. Tiến độ kế thừa bắt đầu từ 0% và lưu riêng từng dự án. Điểm rủi ro bằng khả năng nhân ảnh hưởng, mỗi yếu tố từ 1 đến 5. Điểm từ 15 được theo dõi ở mức cao cho đến khi xử lý xong.
3. **Nhân sự và đánh giá**. Danh sách trong mỗi dự án hiển thị một dòng cho mỗi nhân sự, kèm các nhãn vai trò. Bấm vào tên để xem lịch phân công trong hồ sơ nhân sự. Dùng **Sửa** để thêm hoặc bỏ chọn vai trò. Nếu có nhiều kỳ phân công, ứng dụng hỏi chọn kỳ trước khi sửa. Vai trò bỏ chọn được xóa mềm khi lưu. Khi có nhiều phân công đang hiệu lực hoặc sắp bắt đầu, **Điều chuyển** hỏi chọn vai trò và kỳ cần chuyển. Khi tạo dự án con, công cụ sao chép các phân công đang hiệu lực của dự án cha để có thể chỉnh riêng. Ngày kết thúc là ngày đầu tiên phân công hết hiệu lực. Điều chuyển tạm thời tạo phân công trở về từ ngày quay lại. Điều chuyển lâu dài kết thúc phân công nguồn và mở phân công đích. Đánh giá dự án hoặc nhân sự theo thang 1–5 kèm nhận xét.
4. **Lịch sử và khôi phục**. Bấm **Lưu** ở mỗi biểu mẫu. **Dòng thời gian** biểu diễn các cột mốc trên trục ngày. Mở tab **Log** để xem đổi trạng thái, hoàn thành mục tiêu, đổi mức rủi ro và điều chuyển. Dùng **Xem mục hoàn tác** hoặc chọn **Hoàn tác chỉnh sửa thường ngày** trong menu **Log** để xem và hoàn tác những chỉnh sửa khác. Nếu bản ghi đã đổi, hoàn tác các mốc mới hơn trước.
5. **Báo cáo Excel**. Chọn báo cáo toàn bộ, chọn một hoặc nhiều dự án kèm tùy chọn gồm dự án con, hoặc chọn báo cáo nhân sự. Tệp có các trang tính tương ứng cho dự án, mục tiêu, rủi ro, cột mốc, nhân sự, phân công và đánh giá.

Khi thêm nhân sự, nhập họ tên để xem hồ sơ tương tự trong danh bạ. Có thể tìm bằng tên không dấu và mở hồ sơ từ gợi ý. Với hồ sơ tạo nhầm, chọn **Xóa hẳn** trong hồ sơ hoặc ở mốc xóa mềm thuộc mục hoàn tác trong **Log**, rồi xác nhận. Hồ sơ từng liên kết với phân công, đánh giá hoặc rủi ro cần được giữ để bảo toàn lịch sử. Tệp sao lưu có trước thời điểm xóa có thể còn chứa dữ liệu đã xóa hẳn.

Trong danh sách **Dự án** và phần **Dự án con**, dùng **Sửa** để cập nhật nhanh. Sáu trạng thái từ **Lên kế hoạch** đến **Đang vận hành nhưng chưa chính thức** có ngày Deadline, nội dung Deadline và tiến độ thủ công. Các trường này xuất hiện trong danh sách và hồ sơ. Nội dung dài có thể đọc đầy đủ trong hồ sơ. Từ trạng thái **Đang vận hành**, ứng dụng ẩn các trường này và giữ dữ liệu đã lưu để dùng khi quay về trạng thái trước đó. Có thể kéo thanh tiến độ hoặc nhập số phần trăm trong các biểu mẫu dự án, mục tiêu và rủi ro.

Trong cùng một nhánh, dự án ghim nằm đầu danh sách. Trong mỗi nhóm ghim hoặc chưa ghim, dự án đã đặt deadline xếp từ gần đến xa, tiếp đến các dự án **Chưa đặt deadline**, cuối cùng là các trạng thái từ **Đang vận hành** trở đi. Màu đỏ biểu thị quá hạn, cam biểu thị còn tối đa 3 ngày, vàng biểu thị còn 4–7 ngày. Bấm biểu tượng tài liệu để xem tổng quan, rê chuột lên biểu tượng để đọc và sao chép tối đa 20 dòng ghi chú. Tooltip hiện `None` khi ghi chú trống.

Để đổi dự án cha, kéo tay nắm cạnh tên dự án vào tên dự án cha mới rồi xác nhận. Thả vào vùng **Thả vào đây để đưa dự án lên cấp cao nhất** để bỏ liên kết với dự án cha. Bạn cũng có thể đổi **Dự án cha** trong biểu mẫu **Sửa dự án**. Danh sách và phần xem nhanh giữ xuống dòng và thụt lề của phần **Thông tin**. Phần xem nhanh cũng giữ định dạng ghi chú. Ghi chú trong hồ sơ hiển thị tối đa 5 dòng. Bấm **Xem thêm** để đọc đầy đủ. Bấm bên ngoài để đóng hộp thoại. Nếu biểu mẫu có thay đổi chưa lưu, chọn tiếp tục sửa hoặc bỏ thay đổi trong hộp thoại xác nhận.

## Cách tính độ bận

Chọn độ bận dự án bằng một trong bốn nhãn màu trong biểu mẫu tạo, sửa hoặc sửa nhanh. Dự án chưa được chọn mức được tính là **Thấp**. Nên đặt mức theo lượng yêu cầu, lỗi và đầu việc đang xử lý. Điểm mặc định theo mức dự án là **Thấp = 1**, **Trung = 2**, **Cao = 3** và **Rất cao = 4**.

Mở **Độ bận theo vai trò** trong biểu mẫu dự án để đặt mức riêng cho Tester, Dev Backend, Dev Frontend, SI, Manager hoặc Khác. Chọn **Theo mức dự án** để dùng mức chung. Danh sách phân công hiển thị mức theo từng vai trò đang hiệu lực.

Điểm nhân sự là tổng điểm các dự án lá đang mở có phân công đang hiệu lực. Trong từng dự án, lấy điểm của vai trò đang hiệu lực có mức cao nhất. Nhãn độ bận hiện cạnh tên ở danh bạ, hồ sơ và danh sách phân công dự án.

| Tổng điểm theo công thức mặc định | Độ bận nhân sự |
| --- | --- |
| 0–1 | Thấp |
| 2 | Trung |
| 3–4 | Cao |
| Từ 5 | Quá tải |

Ví dụ, trong dự án mức **Trung**, Tester đặt **Cao** và Dev Backend đặt **Thấp**. Người làm cả hai vai trò được tính **3 điểm** cho dự án này. Nếu người đó còn làm một dự án khác với 2 điểm, tổng là **5 điểm**, mức **Quá tải**. Người chưa tham gia dự án nào có 0 điểm, mức **Thấp**.

Ứng dụng tự tính độ bận tổng hợp của dự án cha bằng cách cộng điểm theo mức chung của từng dự án lá đang mở ở mọi cấp bên dưới. Tổng đạt ngưỡng điểm nào thì lấy mức cao nhất tương ứng. Ví dụ, trong công thức mặc định, hai dự án mức **Thấp** cho tổng 2 điểm, mức **Trung**. Tổng được cập nhật khi đổi mức, trạng thái hoặc vị trí của dự án con.

Mở **Nhân sự → Sửa công thức** để điều chỉnh điểm của bốn mức dự án và ngưỡng tối thiểu của các mức **Trung**, **Cao**, **Quá tải**. Điểm dự án và ngưỡng nhân sự phải tăng dần theo từng mức. Công thức đã lưu được áp dụng ngay cho cả không gian làm việc và báo cáo Excel. Mở **Cách tính** trong hồ sơ để xem công thức đang dùng. Trong biểu mẫu, chọn **Khôi phục giá trị mặc định** rồi bấm **Lưu** để áp dụng lại công thức ban đầu. Thay đổi công thức có trong **Log** và được đưa vào bản sao lưu JSON.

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

- SQLite dùng `PRAGMA user_version`. Các bảng gồm `records` theo UUID, `events` theo thứ tự ghi và `metadata` cho phiên bản làm việc. Mỗi lần lưu cập nhật dữ liệu và nhật ký hoàn tác trong cùng giao dịch. Phiên bản làm việc thay đổi sau mỗi lần ghi để phát hiện biểu mẫu cũ giữa các cửa sổ.
- Tệp trao đổi có `format: "cto-workspace"`, `schema_version: 10`, `exported_at`, `records` và `events`. Một bản ghi có `id`, `kind`, `data` và `deleted`. Mỗi sự kiện có `id`, `at`, `action`, `undo_of` và danh sách cặp `before`/`after`. Các trường nghiệp vụ được định nghĩa trong `cto/domain.py`. Ngày nghiệp vụ dùng `YYYY-MM-DD`. Dấu thời gian dùng ISO 8601 có múi giờ.
- SQLite và tệp JSON phiên bản 1–9 được chuyển tự động sang phiên bản 10. Các vai trò của dự án cũ khởi tạo theo mức chung. Dữ liệu trước phiên bản 8 bắt đầu với deadline trống. Các mức **Không bận**, **Thấp**, **Vừa**, **Cao** của thang cũ lần lượt được chuyển thành **Thấp**, **Trung**, **Cao**, **Rất cao**. Dự án chưa đánh giá được tính ở mức **Thấp**. Trạng thái cũ **Đang hoạt động nhưng chưa vận hành**, **Đang hoạt động**, **Tạm dừng** và **Đã đóng** lần lượt đổi nhãn thành **Đã làm xong, đợi vận hành**, **Đang vận hành**, **Tắt server, ngưng vận hành** và **Đã backup và xóa server**. Trạng thái ghim và link GitLab đang có được giữ lại. Với dữ liệu phiên bản 1, tiến độ dự án bắt đầu ở 0%, rủi ro đã xử lý bắt đầu ở 100% và các rủi ro còn lại bắt đầu ở 0%. Bản nhập được đối chiếu với nhật ký đã phát lại trước khi ghi đè.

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
