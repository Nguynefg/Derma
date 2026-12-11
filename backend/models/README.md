# Mô hình nhận diện ảnh da

Thư mục này chứa mô hình mà web dùng ở trang **Kiểm tra ảnh**. Backend chỉ đọc thư mục `active/`.

```
backend/models/
├── active/                      ← mô hình web đang dùng (hiện là v3.1: trọng số v3 + ngưỡng mới + TTA)
│   ├── best.pt                  trọng số mạng
│   ├── model-card.json          thẻ mô hình: kiến trúc, nhãn, ngưỡng tin cậy, giới hạn
│   └── evaluation.json          kết quả đánh giá trên tập test (bằng chứng cho các con số bên dưới)
└── archive/
    ├── folder-groups-v1/        ResNet-18 khóa mạng (bản đầu tiên)
    ├── folder-groups-v2/        ResNet-18 huấn luyện toàn bộ
    └── folder-groups-v3/        ConvNeXt-Tiny, ngưỡng chặt 95% (cùng trọng số với v3.1)
```

## Các phiên bản

Cùng một bộ dữ liệu (DermNet, 23 nhóm bệnh da, 19.559 ảnh) và cùng tập test 3.779 ảnh mô hình chưa từng thấy,
nên các con số so sánh trực tiếp được với nhau.

| Phiên bản | Trạng thái | Kiến trúc | Cách huấn luyện | Đúng nhóm (top-1) | Độ chính xác cân bằng | Macro-F1 | Ảnh được trả lời | Đúng trong số đã trả lời |
|---|---|---|---|---|---|---|---|---|
| v1 `folder-groups-v1` | Lưu trữ: `archive/folder-groups-v1/` | ResNet-18, 224 px | Khóa toàn bộ mạng, chỉ học lớp cuối; CPU (`research/legacy/train_frozen.py`) | 34,6% | 34,9% | 0,318 | 28,0% | 64,2% |
| v2 `folder-groups-v2` | Lưu trữ: `archive/folder-groups-v2/` | ResNet-18, 224 px | Huấn luyện lại toàn bộ mạng; GPU RTX 3050; dừng ở lượt 23 (`research/legacy/train_v2.py`) | 61,4% | 60,0% | 0,591 | 26,7% | 92,4% |
| v3 `folder-groups-v3` | Lưu trữ: `archive/folder-groups-v3/` | ConvNeXt-Tiny, 224 px | Huấn luyện lại toàn bộ, EMA, ảnh thu nhỏ sẵn; GPU RTX 3050; tốt nhất ở lượt 17, tự dừng ở lượt 25 (`research/train_v3.py`) | 71,2% | 68,7% | 0,682 | 39,1% | 95,3% |
| **v3.1** `folder-groups-v3.1` | **Đang dùng**: `active/` | Như v3 (cùng tệp trọng số) | Không train lại. Chấm 4 góc nhìn (gốc + 3 bản lật) rồi lấy trung bình (TTA); ngưỡng chọn lại trên validation cho mục tiêu đúng 90% (`research/selective_curve.py`, `research/apply_policy.py`) | **71,6%** | **69,5%** | **0,688** | **58,4%** | **90,9%** |

Ghi chú về các cột:

- **Đúng nhóm (top-1)**: tỉ lệ ảnh test mà nhóm có điểm cao nhất là nhóm đúng.
- **Độ chính xác cân bằng / Macro-F1**: tính đều cho cả 23 nhóm, kể cả nhóm ít ảnh; khó "ăn gian" hơn top-1.
- **Ảnh được trả lời**: mô hình chỉ đưa ra gợi ý khi đủ tự tin (ngưỡng điểm v1: 0,65; v2 và v3: 0,95; v3.1: 0,40 với nhiệt độ 1,5 và TTA; đều chọn tự động trên tập validation).
  Ảnh còn lại web báo "chưa đủ tin cậy" và vẫn hiện 3 nhóm có điểm cao nhất để tham khảo.
- **Đúng trong số đã trả lời**: độ chính xác trên những ảnh mô hình dám trả lời.
- **Không nêu tên nhóm khi điểm dưới 0,30**: trên validation của v3.1, các ảnh này chỉ đúng khoảng 35% ở gợi ý đầu (`MINIMUM_HINT_SCORE` trong `image_model.py`; đổi mô hình thì đo lại).
- Top-3 trên tập validation: v2 80,9%; v3 86,3%. Top-3 trên tập test: v3 85,4%; v3.1 86,6%.
- So với v2, v3 có F1 cao hơn ở cả 23 nhóm; tăng nhiều nhất ở rối loạn sắc tố (0,49 → 0,65), bệnh bóng nước (0,46 → 0,60), viêm mạch (0,55 → 0,70).
- Thời gian chấm một ảnh trên CPU: v2 khoảng 0,03 giây, v3 khoảng 0,08 giây, v3.1 khoảng 0,26 giây (chấm 4 lần).

Mọi con số lấy từ `evaluation.json` của từng phiên bản (trường `classification_report.accuracy`, `balanced_accuracy`,
`macro_f1`, `test_selective_metrics`). Mã kiểm tra tệp trọng số: v1 `95ef8ff89810…`, v2 `d7ca6dec84e3…`
(trường `checkpoint_sha256` trong `model-card.json`; backend từ chối chạy nếu tệp bị đổi). v3 và v3.1: `b80ce58306b4…`.

## Giới hạn chung (ghi trong model-card.json)

- Mỗi nhãn là một **nhóm** gồm nhiều bệnh, không xác định bệnh riêng lẻ.
- Dữ liệu chưa chia theo người bệnh, nên ảnh của cùng một người có thể nằm ở cả tập train và test.
- Chưa có bác sĩ thẩm định. Chỉ để tham khảo, không dùng để chẩn đoán.

## Đổi mô hình web đang dùng

1. Chép 3 tệp `best.pt`, `model-card.json`, `evaluation.json` của phiên bản muốn dùng vào `active/`
   (nên chép bản đang dùng sang `archive/<tên phiên bản>/` trước).
2. Chạy lại `start.cmd`. Trang `/api/v1/models/status` hiện tên phiên bản đang chạy.

Ví dụ quay về v2: chép 3 tệp trong `archive/folder-groups-v2/` vào `active/`.
