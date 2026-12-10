# Huấn luyện mô hình ảnh da

Thư mục này chứa code chuẩn bị dữ liệu, huấn luyện, đánh giá và đóng gói mô hình cho trang **Kiểm tra ảnh**.
Web không chạy code ở đây; web chỉ đọc mô hình đã đóng gói trong `backend/models/active/`
(xem `backend/models/README.md` để biết mô hình nào đang dùng và chỉ số từng phiên bản).

## Quy trình

```
Ảnh gốc (F:\Dowloads\Data\train, test)
   │  1. prepare_folders.py   gán nhóm, loại ảnh trùng, chia train / validation / test
   ▼
artifacts/folder-audit-v1/manifest.csv        danh sách ảnh + tập + mã sha256 (khóa cố định)
   │  2. train_v3.py          huấn luyện, chọn mô hình theo validation (KHÔNG đọc tập test)
   ▼
artifacts/folder-run-vN/best.pt, training.json
   │  3. package_model.py     chọn ngưỡng tin cậy trên validation, rồi mới đánh giá trên test, đóng gói
   ▼
artifacts/folder-package-vN/best.pt, model-card.json, evaluation.json
   │  4. chép 3 tệp vào backend/models/active/   (làm tay sau khi xem kết quả)
   ▼
Web dùng mô hình mới
```

Tập test chỉ được đọc đúng một lần ở bước 3, sau khi ngưỡng đã chốt, để con số báo cáo không bị "chỉnh cho đẹp".
`package_model.py` từ chối ghi đè thư mục gói đã có.

## Chạy nhanh (Windows)

| Lệnh | Làm gì | Thời gian trên RTX 3050 |
|---|---|---|
| `scripts\archive\train-gpu.cmd` | Cài PyTorch bản GPU (lần đầu), train ResNet-18 → `folder-run-v2`, đóng gói → `folder-package-v2` | khoảng 1 giờ |
| `scripts\train-v3.cmd` | Train ConvNeXt-Tiny → `folder-run-v3`, đóng gói → `folder-package-v3`, so sánh với v2 | khoảng 45 phút (mỗi lượt khoảng 97 giây) |

Cả hai đều bỏ qua bước đã xong (có `best.pt` thì không train lại, có gói thì không đóng gói lại),
nên bị dừng giữa chừng chỉ cần chạy lại.

## Các tệp

| Tệp | Vai trò | Trạng thái |
|---|---|---|
| `prepare_folders.py` | Tạo `manifest.csv` từ thư mục ảnh theo nhóm | Dùng |
| `prepare_split.py` | Tạo manifest từ bảng CSV có mã người bệnh (bộ dữ liệu khác) | Dùng khi có dữ liệu theo người bệnh |
| `folder-label-map.json` | Tên tiếng Việt của 23 nhóm và bài viết liên quan trên web | Dùng |
| `architectures.py` | Danh sách kiến trúc hỗ trợ (ResNet-18, EfficientNet-B0/B2, ConvNeXt-Tiny) | Dùng (backend có bản sao trong `image_model.py`) |
| `train_v3.py` | **Script huấn luyện chính**: mọi kiến trúc, AMP, EMA, ảnh thu nhỏ trong `cache/` | Dùng |
| `package_model.py` | Đánh giá test, chọn ngưỡng, ghi thẻ mô hình | Dùng |
| `model_policy.py` | Chọn ngưỡng tin cậy (điểm tối thiểu, khoảng cách) trên validation | Dùng (gọi từ `package_model.py`) |
| `train.py` | Lớp đọc ảnh `Images` dùng chung; bản huấn luyện đầu tiên | Giữ vì `package_model.py` dùng `Images` |
| `legacy/train_v2.py` | Huấn luyện ResNet-18 toàn bộ mạng, tạo ra **v2** | Cũ, giữ để tái lập v2 |
| `legacy/train_frozen.py` | Huấn luyện ResNet-18 khóa mạng trên CPU, tạo ra **v1** | Cũ, giữ để tái lập v1 |
| `evaluate_abstention.py` | Phân tích thêm cơ chế từ chối trả lời | Phụ |
| `cache/short280/` | Ảnh thu nhỏ (cạnh ngắn 280 px) để train nhanh, khoảng 1 GB | Xóa được, sẽ tự tạo lại |

## Kết quả từng lần chạy

| Lần chạy | Script | Kiến trúc | Thiết bị | Lượt tốt nhất | Validation macro-F1 | Gói | Test top-1 |
|---|---|---|---|---|---|---|---|
| `folder-run-v1` | `legacy/train_frozen.py` | ResNet-18 (khóa mạng) | CPU | | 0,332 | `folder-package-v1` | 34,6% |
| `folder-run-v2` | `legacy/train_v2.py` | ResNet-18 | RTX 3050 | 23 / 30 (dừng do hết bộ nhớ ảo) | 0,591 (top-3: 80,9%) | `folder-package-v2` | 61,4% |
| `folder-run-v3` | `train_v3.py` | ConvNeXt-Tiny | RTX 3050 | 17 / 25 (tự dừng sớm) | 0,686 (top-3: 86,3%) | `folder-package-v3` | **71,2%** |

Chi tiết từng lượt nằm trong `training.json` của mỗi lần chạy; chi tiết test nằm trong `evaluation.json` của mỗi gói.

## Ghi chú kỹ thuật

- Đánh giá luôn dùng tiền xử lý giống web: `Resize((size, size))` + chuẩn hóa ImageNet.
- Trọng số v3 lưu float16 (tệp khoảng 56 MB); đánh giá test chạy trên đúng tệp đó.
- Windows: để 2 luồng đọc ảnh (`--workers 2`); 4 luồng từng gây lỗi hết bộ nhớ ảo (mã 1455).
- Thư mục `.venv-research` là môi trường Python riêng cho huấn luyện (torch bản CUDA), tách khỏi `.venv` của web.
