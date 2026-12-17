# Huấn luyện mô hình ảnh da

Thư mục này chứa code chuẩn bị dữ liệu, huấn luyện, đánh giá và đóng gói mô hình cho trang **Kiểm tra ảnh**.
Web không chạy code ở đây; web chỉ đọc mô hình đã đóng gói trong `backend/models/active/`
(chỉ số từng phiên bản: `backend/models/README.md`).

```
research/
├── *.py            Quy trình đang dùng, tạo ra v6+v7 (bản trên web)
├── legacy/         Script của v1–v5, giữ để tái lập các bản cũ
├── artifacts/      Mọi bản đã train, gom theo phiên bản (không lên git)
└── cache/          Ảnh đã xử lý, trọng số gốc tải về (không lên git)
```

## Quy trình v6+v7

Chạy trong thư mục `research/` bằng `..\.venv-research\Scripts\python.exe` (torch bản CUDA, tách khỏi `.venv` của web).
Lệnh đầy đủ nằm ở đầu mỗi tệp.

| Bước | Tệp | Làm gì |
|---|---|---|
| 1 | `prepare_folders.py` | Đọc thư mục ảnh DermNet, loại ảnh trùng, chia tập → `artifacts/data/folder-audit-v1` |
| 2 | `group_split.py` (dùng `watermark.py`) | Chia lại theo nhóm ảnh giống nhau, xóa logo → `artifacts/data/folder-audit-v2`, `cache/nologo` |
| 3 | `fetch_v6.py` | Tải các bộ ảnh công khai → `F:\Dowloads\Data-v6` |
| 4 | `rescue_dermnet.py` | Lấy lại ảnh DermNet bị bỏ ở bước 1 nhưng tên tệp ghi rõ bệnh |
| 5 | `build_v6.py` (dùng `disease_map.py`) | Ghép mọi nguồn thành `Data-v6\manifest.csv` |
| 6 | `train_v6.py` | Huấn luyện v6 (ConvNeXt-Small) và v7 (ConvNeXt-Base, `--strong-augment`) |
| 7 | `score_models.py` | Chấm điểm thô trên validation / test → `artifacts/results` |
| 8 | `compare_v6.py`, `compare_v7.py` | Chọn ngưỡng trên validation (`--choose`), rồi mới so trên test |
| 9 | `package_v7.py` | Đóng gói v6+v7 → `artifacts/final-v6v7/web-package` |
| 10 | `scripts/maintenance/install_image_model.py` | Cài gói vào `backend/models/active` |

Dùng chung: `architectures.py` (kiến trúc mạng; backend có bản sao trong `image_model.py`), `phone_augment.py` (giả lập ảnh tự chụp).
`folder-label-map.json`: tên tiếng Việt của 23 nhóm và bài viết liên quan.

Ngưỡng luôn chọn trên validation. Tập test chỉ đọc một lần cho mỗi mô hình, sau khi ngưỡng đã chốt.

## Các bản đã train (`artifacts/`)

| Thư mục | Nội dung | Script |
|---|---|---|
| `v1/` | ResNet-18 khóa mạng | `legacy/train_frozen.py` |
| `v2/` | ResNet-18 train toàn bộ | `legacy/train_v2.py` (`scripts\archive\train-gpu.cmd`) |
| `v3/` | ConvNeXt-Tiny; `package-3.1` là v3 + chấm 4 góc nhìn + ngưỡng mới | `legacy/train_v3.py` (`scripts\train-v3.cmd`) |
| `v4/`, `v5/` | ConvNeXt-Tiny 320 px, giả lập ảnh điện thoại; v5 dùng dữ liệu đã chia lại và xóa logo | `legacy/train_v4.py` |
| `v6/`, `v7/` | Hai mạng của bản cuối | `train_v6.py` |
| **`final-v6v7/`** | **Bản chốt**: `v6.pt`, `v7.pt`, ngưỡng, bảng so sánh, `web-package/` (bản cài lên web) | `package_v7.py` |
| `data/` | Danh sách ảnh và cách chia tập | bước 1, 2 |
| `results/` | Điểm thô, ngưỡng, bảng so sánh | bước 7, 8 |

Trong mỗi thư mục phiên bản: `run/` là kết quả huấn luyện (`best.pt` dùng được ngay, `last.pt` chỉ để train tiếp),
`package/` là gói kèm thẻ mô hình, `selective-curve/` là đường cong chọn ngưỡng.

**Không xóa hoặc đổi chỗ `cache/nologo`**: danh sách ảnh của v5, v6, v7 trỏ thẳng vào đó.
`cache/short280` và `cache/short400` là ảnh thu nhỏ, xóa được và sẽ tự tạo lại.

## Script trong `legacy/`

`train.py` (lớp đọc ảnh cũ, các script khác dùng lại), `package_model.py`, `model_policy.py`, `selective_curve.py`,
`apply_policy.py` (đóng gói và chọn ngưỡng v1–v5), `compare_phone.py` (so v3.1 với v4), `probe_backbones.py` (thử mạng nền trước v6),
`prepare_split.py`, `label-map.example.json` (dữ liệu có mã người bệnh), `evaluate_abstention.py` (thử ảnh ngoài phạm vi, chạy bằng `.venv` của web).

Vẫn chạy từ thư mục `research/`, ví dụ `python legacy/train_v4.py ...`.

## Ghi chú kỹ thuật

- Đánh giá luôn dùng tiền xử lý giống web: `Resize((size, size))` + chuẩn hóa ImageNet.
- Windows: để 2–3 luồng đọc ảnh (`--workers`); 4 luồng từng gây lỗi hết bộ nhớ ảo (mã 1455).
