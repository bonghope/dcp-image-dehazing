# Khử sương mù từ một ảnh bằng Dark Channel Prior

Ứng dụng local dùng Flask, OpenCV và NumPy. Backend xử lý ảnh và trả về kết quả cùng các ảnh trung gian. Mẫu có sương mô phỏng được tạo trong mã. Ứng dụng cũng nhận ảnh thực tế do người dùng chọn.

## Chạy từ VS Code trên Windows

Mở thư mục **khu-suong-dcp** bằng **File → Open Folder**. Mở terminal PowerShell trong VS Code rồi chạy:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

Mở http://127.0.0.1:5000 trong trình duyệt. Bấm Ctrl+C trong terminal để dừng. Nếu lệnh `python` chưa có trong PATH, thử `py -3 -m venv .venv` ở bước đầu.

## Demo

- Bấm **Dùng mẫu mô phỏng** để xem kết quả cùng ảnh sạch tham chiếu.
- Với ảnh thật, chọn JPG, PNG hoặc WebP rồi bấm **Xử lý ảnh**. Yêu cầu tối đa 16 MB. Backend thu nhỏ ảnh có cạnh dài hơn 1.400 px theo đúng tỷ lệ để giới hạn thời gian xử lý.
- So sánh **DCP** và **DCP + Guided Filter** trên cùng ảnh. Thử quan sát biên mái nhà, tán cây và các vùng trời sáng. Chỉnh tham số rồi bấm xử lý lại.
- Bấm **Tải PNG** để lưu kết quả sau Guided Filter.

## Thuật toán

1. Lấy giá trị nhỏ nhất qua ba kênh màu rồi lọc cực tiểu theo cửa sổ lân cận.
2. Chọn 0,1% pixel có giá trị kênh tối cao nhất. Trong nhóm này, lấy RGB của pixel có tổng RGB lớn nhất trên ảnh gốc làm ước lượng ánh sáng khí quyển A.
3. Chia ảnh cho A theo từng kênh, tính lại kênh tối rồi ước lượng truyền dẫn bằng `t = 1 − omega × dark(I / A)`.
4. Dùng ảnh xám đầu vào làm ảnh dẫn hướng để tinh chỉnh truyền dẫn.
5. Khôi phục bằng `J = (I − A) / max(t, t0) + A`. Tính riêng kết quả với truyền dẫn thô và truyền dẫn đã tinh chỉnh.

PSNR chỉ hiển thị với mẫu có ảnh sạch tham chiếu. Đây là sai số pixel của mẫu mô phỏng. Khi thử ảnh sương thật, có thể nhận xét độ rõ của vật thể ở xa, vùng màu bị lệch và viền quanh vật thể.

## Mã nguồn

- `app.py` nhận ảnh, kiểm tra tham số, gọi thuật toán và trả trang HTML.
- `dehaze.py` chứa thuật toán DCP, Guided Filter và hàm sinh mẫu.
- `templates/index.html` và `static/style.css` chứa giao diện.

## Tài liệu

- [Single Image Haze Removal Using Dark Channel Prior](https://people.csail.mit.edu/kaiming/publications/cvpr09.pdf)
- [Trang dự án DCP và bản dùng Guided Filter](https://people.csail.mit.edu/kaiming/cvpr09/index.html)
