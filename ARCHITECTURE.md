<!-- File tổng hợp nội dung tất cả yêu cầu của tôi -->


Bạn là giáo sư tiến sĩ ngành công nghệ thông tin, ngành bảo mật hệ thống và ngành quản trị. Có kinh nghiệm chuyên sâu, thực chiến về việc quản lý cả 1 công ty.

Tôi là CTO, quản lý các công việc sau:
- Quản lý nhiều dự án khác nhau:
  + Không cần biết dự án đó đang làm những gì. Nhưng phải biết được dự án đó là làm gì, mục tiêu gì (phải có Note). 
  + Nhân sự gồm những ai: Dev Backend, Dev Frontend, Tester, SI, Manager là gồm những ai.
  + Các mục tiêu lớn hiện tại mà dự án đang phấn đấu và tiến độ của nó.
  + 1 dự án có thể có nhiều dự án con nằm bên trong. Phải nắm được các dự án con đó luôn.
- Đánh giá tiến độ dự án, đánh giá nhân sự, đánh giá rủi ro hệ thống.
- Lên kế hoạch, mục tiêu kỹ thuật cho dự án.

Có 1 vài cái nữa nhưng tạm thời nhiêu đây thôi. Bạn hãy giúp tôi tạo 1 công quản lý trực quan, dễ hiều, dễ đánh giá mà lại dễ dùng, đơn giản giúp tôi nhé. Các yêu cầu như saU:
- Đáp ứng được các mục tiêu quản lý công việc tôi nói ở trên
- Có thể thêm, xóa, chỉnh sửa nội dung dự án dễ dàng. Có thể thêm, close dự án (không nên xóa).
- Phải có tính năng xem lại lịch sử, timeline,.... các tính năng phục vụ việc xem lại các mốc của từng dự án
- Chỉnh sửa hay xóa bất cứ cái gì đều phải có tính năng quay lại, khôi phục lại. Khi thay đổi thì phải bấm Save để lưu lại nội dung thay đổi.
- Thiết kế giao diện hiển thị theo dạng phân bậc để quản lý được các project và project con và project con của con
- Tất cả các thông tin quan trọng thì không nên xóa cứng mà chỉ nên xóa mềm để có thể khôi phục lại nếu cần.
- Có cơ thế đánh giá dự án, đánh giá nhân sự
- Dữ liệu sẽ được lưu ở Local. Có tính năng export, import (ghi đè trực tiếp toàn bộ database luôn) để có thể dễ dàng di chuyển dữ liệu nếu cần.
- Có tính năng backup dữ liệu hàng ngày lên Drive (tất nhiên là chỉ khi mở máy thôi, và nó là tính năng tùy chọn). Nếu chưa setting Drive thì phải hiện màn hình hướng dẫn setting chi tiết. Còn nếu không muốn lên Drive thì có thể cho lựa chọn folder backup trên máy. Nếu chưa setting cả 2 thì mặc định backup ngay trong folder tool luôn.
- Dữ liệu phải được lưu trữ độc lập với code và phải có quy chuẩn rõ ràng để tránh sau này code thay đổi thì dữ liệu bị vô dụng. Phải tính đến dư địa cho việc sau này Tool càng lớn, càng mở rộng ra.
- Nhân sự trong các dự án có thể thuyên chuyển qua lại giữa các dự án. Có thể là chuyển tạm thời, nhưng cũng có thể là chuyển mãi mãi. Vậy nên phải có phương án thiết kế công cụ hợp lý.
- Có tính năng export file excel báo cáo dự án (báo cáo như nào thì bạn là chuyên nghiêp nên bạn tự quyết định đi) cho 1 hoặc nhiều dự án hoặc báo cáo chung hoặc báo cáo nhân sự,...
- Tôi dự tính sẽ dùng Chrome để hiển thị.
- Code phải được quản lý trên Github cá nhân. Quản lý được version

Phần nhân sự:
- Khi thêm mới 1 nhân sự thì nên dựa vào tên đã nhập để show ra các user đã có rồi để biết là user đó tạo rồi nên không cần tạo lại nữa.
- Ngoài ra nên có lựa chọn xóa hẳn luôn để xóa những người tạo nhầm (nên có popup xác thực)
- Nhân sự nên có show số lượng nhân sự nữa

Mấy cái lịch sử chỉnh sửa thông thường thì thôi khỏi sửa đi. Chỉ lưu lại lịch sử thông tin quan trọng của dự án thôi. Chứ ghi nhận lịch sử nhiều quá làm loãng mất những cái cần thật sự chú ý. Bạn là chuyên gia nên tự đánh giá cái nào cần ghi lại lịch sử đi.

1 nhân sự trong dự án có thể có nhiều vai trò khác nhau (cho chọn multiple). Phần sửa vai trò cũng phải cho chọn, xóa nhiều vai trò nữa.
1 nhân sự có thể tham gia nhiều dự án ở nhiều vai trò khác nhau.
Nhân sự trong dự án con có thể sẽ khác với nhân sự trong dự án cha nhưng lúc mới tạo dự án con thì cứ đưa nhân sự dự án cha vào đi.
Dự án nên có 1 nút Xóa hẳn nhé.

Mục tiêu và rủi ro của dự án con sẽ được kế thừa từ dự án cha, kể cả mới tạo/xóa thì dự án con phải được thêm/xóa vào dự án con. Dự án con vẫn có thể tạo riêng. Tuy nhiên thì mức độ hoàn thành sẽ được tính riêng chứ không chung 1 mức độ. Cái nào đã hoàn thành rồi (thanh tiến độ 100%) thì sẽ được bôi bám và có tag "DONE" màu xanh dương.

Các dự án của tôi chủ yếu là dự án làm 1 lần, sau đó là maintain, nâng cấp thôi. Nên là việc đánh giá tiến độ dự án là không cần thiết. Trạng thái của dự án nên có 5 loại sau: Lên kế hoạch, Đang thực hiện, Đang hoạt động, Tạm dừng, Đã đóng.
Trong đó "Đang thực hiện" có tiến độ dự án (%) và tiến độ sẽ tự set số thủ công chứ không dựa vào mục tiêu hay rủi ro gì hết.
Đang hoạt động, Tạm dừng, Đã đóng thì không show thanh tiến độ của dự án nữa vì dự án đã làm xong rồi, giờ thì maintain thôi.

Mục đích của dự án không phải là ô bắt buộc nhập.

Nên thêm thanh tiến độ (set thủ công, nhưng cho kéo thanh tiến độ á) cho dự án, mục tiêu, rủi ro.

- Mỗi dự án nên có field nhập link gitlab (không bắt buộc). Và nếu có nhập thì bên cạnh tên dự án hiển thị 1 cái icon để bấm mở tab mới tới link đã nhập.
- Các mục có nhiều nội dung con thì ở phần cha nên có "Số lượng". VD như Dự án cha, Mục tiêu, rủi ro,.... Và nên có thêm số lượng project của từng status project nữa (cũng trong danh sách dự án luôn á và phần Dự án con trong Detail dự án nữa)
- Menu dự án nên có nút để collapse các dự án con. Mặc định là collapse.
- Phần ghi chú của các dự án có thể nó sẽ dài. Sửa lại nếu mà nội dung ghi chú dài quá 5 dòng thì tự động thu nhỏ khung lại. Bấm "Xem thêm" thì mới hiện đầy đủ nội dung. Lưu ý là không có scroll con riêng cho Ghi chú nhé.
- Các dự án nên có thể kéo thả để di chuyển giữa các project cha khác nhau. VD kéo dự án 1 vào tên dự án 2 thì dự án 2 được hover lên, thả ra thì sẽ có popup xác nhận là đổi dự án cha, OK thì set dự án 1 thành dự án con của 2. Cho phép cả việc kéo dự án ra thành dự án cha lớn nhất.
- List danh sách dự án nên có nút sửa nhanh ("Sửa") Tên và Mục đích, trạng thái, ghi chú, tiến độ (nếu có). Bao gồm cả list task con trong detail dự án nữa.
- Có nút ghim (icon ngôi sao) để ghim dự án đó trên đầu danh sách dự án cha của nó
- Các list danh sách nên bổ sung thêm tính năng xem chi tiết nội dung nhanh bằng cách thêm 1 icon hình "Tài liệu". Khi bấm vào đó thì mở popup show trang "Tổng quan của dự án". Không cần sửa. Trong popup nếu bấm vào Tên dự án sẽ chuyển vào detail của dự án. Nếu hover vào icon thì sẽ show nội dung của mục ghi chú, chỉ show tối đa 20 dòng, Nếu không có gì thì show "None".
- Thêm animation (loại nhanh) cho có dễ thấy sự thay đổi đi.
- Hover lên hàng dự án thì có thay đổi màu nhẹ để tôi biết đang chọn dòng nào
- Popup bấm ra ngoài thì cũng tự động tắt. Nếu có nội dung đang sửa thì nên có popup xác nhận tắt.
- Các danh sách dự án chỗ xem nhanh Mục đích nên vẫn để xuống dòng theo format đã nhập đi.
- Dòng "Phân công kết thúc ngay khi sang ngày này." hiện đang làm lệch giao diện => bỏ nó đi. Thay bằng icon ? bên cạnh cái tên, hover vào thì show nội dung đó ra.
- Sau khi thêm dự án thì không nên tự động chuyển vào detail dự án. Vẫn giữ nguyên tại chỗ đi đi. Áp dụng cho khi tạo các dự án con nữa.
- Về nhân sự trong dự án thì nếu 1 người có nhiều vai trò thì chỉ nên có 1 dòng thôi, và họ có nhiều tag vai trò.
- Status dự án chỉnh lại danh sách chỉ bao gôm các status sau (dựa vào nội dung hãy chỉnh màu tag cho hợp lý; trong mục thêm, sửa status dự án cũng nên để dropdown tag có màu luôn cho dễ nhìn):
  + Lên kế hoạch
  + Đang thực hiện
  + Đã giao STG
  + Đã giao Live
  + Đã làm xong, đợi vận hành
  + Đang vận hành nhưng chưa chính thức
  + Đang vận hành
  + Đã bị Reject nhưng vẫn vận hành
  + Tắt server, ngưng vận hành
  + Đã backup và xóa server
- Dòng thời gian nên show theo kiểu timeline dạng biều đồ theo thời gian đi cho dễ nhìn.
- Trong Dòng thời gian có lưu lại log thay đổi, tôi nghĩ nên tách nó ra 1 menu Log riêng đi.
- Dự án nào có dự án con thì không được tính là 1 dự án nhé, chỉ xem nó như là 1 Folder thôi. Nó vẫn có các thông tin note detail như 1 dự án bình thường, nhưng tất cả các số liệu thống kê thì phải loại bỏ nó ra (thống kê số lượng dự án, số lượng dự án mà nhân sự tham dự nhớ trừ ra,...). "Thư mục" ở đây là ví dụ thôi, đùng có mà ghi hay đánh dấu nó vào Tool, nếu code hiện tại có thì bỏ đi.
- Nhân sự nên có thêm ô nhập thông tin số điện thoại, địa chỉ nữa. Với nên hiển thị số dự án mà nhân sự đang tham gia.
- Thêm trạng thái độ bận rộn dự án và nó sẽ được set thủ công. Dựa vào độ bận rộn của dự án mà tự động đánh giá ra độ bận rộn của nhân sự. Chi tiết thì bạn giúp tôi suy nghĩ đi. Và lưu ý là công thức đánh giá như nào thì ghi rõ ra nhé. và cho tôi sửa công thức/cách đánh giá.
- Hiện nhiều chỗ trong Tool không cho bôi đen copy chữ. Sửa lại cho phép nó bôi đen và copy tất cả các chữ có trong Tool đi.
- Dự án nào có status nào thấp hơn "đang vận hành" thì đều phải có chỗ set Deadline và nội dung Deadline như ghi chú vậy á và phải có thanh tiến độ. Và show nó ra ngoài danh sách để check nhanh luôn. Sắp xếp thứ tự Dự án theo Deadline từ Gần tới xa, tới chưa set Deadline, rồi đến không có deadline xếp dưới cùng. Tô màu theo thời gian Deadline sắp đến.
- Dự án cha hiện đang tính "mục con", hãy bổ sung thêm số dự án nữa (dự án thực tế). VD như "4 mục con, 10 dự án".
- Về độ bận rộn thì dự án nào cũng bận hết á, chỉ là ít hay nhiều thôi nên cái "không bận" là sai. Nên status nên là Thấp, Trung, Cao, Rất cao; Mặc định nếu chưa chọn gì hết thì cho đánh giá là thấp đi; Và do status chỉ có 4 nên ở mục tạo/sửa thì thay vì cho chọn dropdown thì cho chọn kiểu tick vào tag đi. Tương tự status của nhân sự là Thấp, Trung, Cao, Quá tải, nhưng áp dụng công thức tính cho hợp lý nhé. Status nhân sự nên để Tag có màu và show thêm ngay bên cạnh tên người đó để xem cho trực quan.
- Trong 1 dự án thì độ bận rộn còn phụ thuộc vào vị trí nữa. VD trong 1 dự án Trung, nhưng tại vị trí Tester thì độ bận rộn cao, nhưng Dev thì lại thấp.
- Độ bận rộn của "thư mục" là được tính tổng hợp từ các dự án, thư mục bên trong chứ không phải được setting thủ công.
- Chi tiết dự án phần "Mục đích" tên đúng phải là "Thông tin" nhé.
- Chi tiết phân công trong mục nhân sự khi có nhiều vai trò khác nhau là gì á? Nhiều vị trí khác nhau đơn giản là có 2 cái tag thôi mà? Mắc gì cần chi tiết?

Các lưu ý khác:
- Các dự án của công ty tôi đa số là maintain duy trì, fix bug, thêm chức năng mới cho các dự án đang hoạt động rồi thôi. Công việc của các dự án đó thì tùy yêu cầu/bug mà KH báo
- Chỉ có 1 vài dự án (App, Site) là cần code thêm theo yêu cầu KH thôi.