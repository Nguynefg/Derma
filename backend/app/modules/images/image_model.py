"""Optional local image model (one network, or several averaged). Never downloads weights or accepts user checkpoints."""

import hashlib
import importlib.util
import json
import logging
import math
import os
from functools import lru_cache
from pathlib import Path
from typing import Literal
from pydantic import BaseModel, Field, model_validator


# Dưới mức này web không nêu tên nhóm bệnh nào. Đo trên validation của v6+v7: ảnh người dùng chụp có điểm
# cao nhất dưới 0,30 thì nhóm đúng nằm trong 3 gợi ý chưa tới một nửa. Đổi mô hình thì phải đo lại.
MINIMUM_HINT_SCORE = 0.30


class Label(BaseModel):
    label: str = Field(min_length=1, max_length=80)
    disease_id: str | None = Field(default=None, min_length=1, max_length=80)
    display_name: str | None = Field(default=None, max_length=200)
    related_disease_ids: list[str] = Field(default_factory=list, max_length=50)


class Companion(BaseModel):
    """Mạng đoán chung với mạng chính: xác suất của các mạng được lấy trung bình đều."""

    checkpoint: str
    checkpoint_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    architecture: Literal["convnext_tiny", "convnext_small", "convnext_base"]
    temperature: float = Field(gt=0, le=100)


class ModelCard(BaseModel):
    version: str = Field(min_length=1, max_length=80)
    architecture: Literal["resnet18", "efficientnet_b0", "efficientnet_b2", "convnext_tiny", "convnext_small", "convnext_base"]
    image_type: Literal["clinical", "dermoscopy"]
    input_size: Literal[224, 256, 288, 320]
    classification_unit: Literal["disease", "group"] = "disease"
    data_limitations: list[str] = Field(default_factory=list, max_length=20)
    checkpoint: str
    checkpoint_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    dataset_manifest_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    labels: list[Label] = Field(min_length=2, max_length=50)
    minimum_score: float = Field(gt=0, lt=1)
    minimum_margin: float = Field(ge=0, lt=1)
    temperature: float = Field(gt=0, le=100)
    # "flip4": chấm ảnh gốc + 3 bản lật rồi lấy trung bình logits; ngưỡng phải được chọn với đúng cách chấm này.
    test_time_augmentation: Literal["none", "flip4"] = "none"
    companions: list[Companion] = Field(default_factory=list, max_length=2)
    # Tầng đầu ra thứ hai (bệnh cụ thể), chỉ dùng để khuyên đi khám: cộng điểm các bệnh trong
    # `concern_diseases`, từ `concern_score` trở lên thì nhắc. Không nhắc KHÔNG có nghĩa là lành tính.
    diseases: list[str] = Field(default_factory=list, max_length=200)
    concern_diseases: list[str] = Field(default_factory=list, max_length=20)
    concern_score: float | None = Field(default=None, gt=0, lt=1)
    evaluation_report: str
    evaluation_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    reviewed_for_research: bool
    reviewed_by: str = Field(min_length=1, max_length=150)
    usage_note: str = Field(min_length=10, max_length=1000)

    @model_validator(mode="after")
    def verified(self):
        if not self.reviewed_for_research:
            raise ValueError("Research review required")
        if len({x.label for x in self.labels}) != len(self.labels):
            raise ValueError("Duplicate labels")
        direct_ids = [x.disease_id for x in self.labels if x.disease_id]
        if len(set(direct_ids)) != len(direct_ids):
            raise ValueError("Ambiguous mapping")
        if self.classification_unit == "disease" and len(direct_ids) != len(self.labels):
            raise ValueError("Disease labels require explicit disease mapping")
        if not set(self.concern_diseases) <= set(self.diseases) or (
            bool(self.concern_diseases) != (self.concern_score is not None)
        ):
            raise ValueError("Invalid concern settings")
        return self


def digest(path):
    info = path.stat()
    return _digest(path, info.st_mtime_ns, info.st_size)


@lru_cache(maxsize=16)
def _digest(path, _modified, _size):
    """Nhớ kết quả theo thời điểm sửa và kích thước: tệp vài trăm MB không phải đọc lại ở mỗi yêu cầu."""
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def read_configuration(card_path=None):
    if card_path is None and os.getenv("DERMA_IMAGE_MODEL_CARD") == "off":
        return None
    default = Path(__file__).resolve().parents[3] / "models" / "active" / "model-card.json"
    name = card_path or os.getenv("DERMA_IMAGE_MODEL_CARD") or default
    if not card_path and not os.getenv("DERMA_IMAGE_MODEL_CARD") and not default.is_file():
        return None
    path = Path(name).resolve()
    if path.stat().st_size > 64 * 1024:
        raise ValueError("Model card too large")
    card = ModelCard.model_validate_json(path.read_text(encoding="utf-8"))

    def asset(name):
        result = (path.parent / name).resolve()
        if not result.is_relative_to(path.parent):
            raise ValueError("Assets must remain in the model directory")
        return result

    checkpoint = asset(card.checkpoint)
    report_path = asset(card.evaluation_report)
    members = [(checkpoint, card.checkpoint_sha256)] + [
        (asset(x.checkpoint), x.checkpoint_sha256) for x in card.companions
    ]
    if any(path.stat().st_size > 200 * 1024 * 1024 for path, _ in members):
        raise ValueError("Checkpoint too large")
    if report_path.stat().st_size > 1024 * 1024:
        raise ValueError("Evaluation report too large")
    if (
        any(digest(path) != sha for path, sha in members)
        or digest(report_path) != card.evaluation_sha256
    ):
        raise ValueError("Evidence checksum mismatch")
    report = json.loads(report_path.read_text(encoding="utf-8"))
    if (
        report.get("checkpoint_sha256") != card.checkpoint_sha256
        or report.get("dataset_manifest_sha256") != card.dataset_manifest_sha256
        or report.get("companion_sha256", []) != [x.checkpoint_sha256 for x in card.companions]
    ):
        raise ValueError("Evaluation and checkpoint mismatch")
    if (
        report.get("labels") != [x.label for x in card.labels]
        or report.get("image_type") != card.image_type
        or report.get("classification_unit", "disease") != card.classification_unit
    ):
        raise ValueError("Evaluation label/domain mismatch")
    if report.get("held_out_groups", 0) < 1 or type(report.get("held_out_groups")) is not int:
        raise ValueError("Held-out evaluation required")
    for metric in ["macro_f1", "balanced_accuracy"]:
        value = report.get(metric)
        if type(value) not in (int, float) or not math.isfinite(value) or not 0 <= value <= 1:
            raise ValueError("Invalid evaluation metric")
    expected = {
        "minimum_score": card.minimum_score,
        "minimum_margin": card.minimum_margin,
        "temperature": card.temperature,
    }
    if card.companions:
        expected["companion_temperatures"] = [x.temperature for x in card.companions]
    if card.concern_score is not None:
        expected["concern_score"] = card.concern_score
    if (
        report.get("validation_policy") != expected
        or report.get("policy_selected_on") != "validation"
        or report.get("test_time_augmentation", "none") != card.test_time_augmentation
    ):
        raise ValueError("Policy must come from validation")
    return card, checkpoint


def public_status():
    try:
        config = read_configuration()
        if not config:
            return {
                "status": "not_configured",
                "version": None,
                "message": "Chưa có mô hình ảnh đã kiểm thử; kiểm tra chất lượng ảnh vẫn hoạt động.",
            }
        card, _ = config
        available = (
            importlib.util.find_spec("torch") is not None
            and importlib.util.find_spec("torchvision") is not None
        )
        return {
            "status": "ready" if available else "runtime_unavailable",
            "version": card.version,
            "image_type": card.image_type,
            "label_count": len(card.labels),
            "classification_unit": card.classification_unit,
            "data_limitations": card.data_limitations,
            "message": (
                "Mô hình nghiên cứu đã cấu hình."
                if available
                else "Đã có cấu hình nhưng thiếu thư viện chạy mô hình."
            ),
        }
    except Exception:
        return {
            "status": "invalid_configuration",
            "version": None,
            "message": "Cấu hình hoặc bằng chứng kiểm thử chưa hợp lệ. Nhận diện ảnh chưa được bật.",
        }


def build_model(architecture, classes):
    """Bản sao của research/architectures.py: dựng mạng torchvision với lớp cuối `classes` đầu ra."""
    import torch
    from torchvision import models

    if architecture == "resnet18":
        model = models.resnet18(weights=None)
        model.fc = torch.nn.Linear(model.fc.in_features, classes)
    elif architecture in ("efficientnet_b0", "efficientnet_b2"):
        model = getattr(models, architecture)(weights=None)
        model.classifier[1] = torch.nn.Linear(model.classifier[1].in_features, classes)
    elif architecture in ("convnext_tiny", "convnext_small", "convnext_base"):
        model = getattr(models, architecture)(weights=None)
        model.classifier[2] = torch.nn.Linear(model.classifier[2].in_features, classes)
    else:
        raise ValueError("Unsupported architecture")
    return model


@lru_cache(maxsize=3)
def load_runtime(path, sha, labels, manifest, architecture="resnet18", input_size=224, diseases=()):
    import torch
    from torchvision import transforms

    version = tuple(int(part) for part in torch.__version__.split("+")[0].split(".")[:2])
    if version < (2, 6):
        raise ValueError("torch 2.6 or newer is required")
    if digest(Path(path)) != sha:
        raise ValueError("Checkpoint changed")
    checkpoint = torch.load(path, map_location="cpu", weights_only=True)
    if (
        checkpoint.get("architecture") != architecture
        or checkpoint.get("input_size", 224) != input_size
        or checkpoint.get("labels") != list(labels)
        or checkpoint.get("diseases", []) != list(diseases)
        or checkpoint.get("manifest_sha256") != manifest
    ):
        raise ValueError("Checkpoint metadata mismatch")
    model = build_model(architecture, len(labels) + len(diseases))
    model.load_state_dict(checkpoint["state_dict"], strict=True)
    model.eval()
    transform = transforms.Compose(
        [
            transforms.Resize((input_size, input_size)),
            transforms.ToTensor(),
            transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
        ]
    )
    return model, transform


def runtimes_for(card, checkpoint):
    """[(mạng, phép biến đổi ảnh, nhiệt độ)] của mạng chính và các mạng đoán chung."""
    members = [(checkpoint, card)] + [(checkpoint.parent / x.checkpoint, x) for x in card.companions]
    return [
        (
            *load_runtime(
                str(path),
                member.checkpoint_sha256,
                tuple(x.label for x in card.labels),
                card.dataset_manifest_sha256,
                member.architecture,
                card.input_size,
                tuple(card.diseases),
            ),
            member.temperature,
        )
        for path, member in members
    ]


def warm_up_image_model():
    """Nạp mô hình trước khi có người gửi ảnh. Không có mô hình hoặc thiếu torch thì bỏ qua."""
    log = logging.getLogger("uvicorn.error")
    try:
        config = read_configuration()
        if not config or importlib.util.find_spec("torch") is None:
            return
        runtimes_for(*config)
        log.info("Image model ready: %s", config[0].version)
    except Exception:
        log.exception("Image model warm-up failed")


def score_image(image, card, checkpoint):
    """(điểm từng nhóm, tổng điểm các bệnh cần đi khám sớm hoặc None)."""
    import torch

    runtimes = runtimes_for(card, checkpoint)
    groups, concern = 0, 0
    picked = [card.diseases.index(d) for d in card.concern_diseases]
    with torch.inference_mode():
        x = runtimes[0][1](image).unsqueeze(0)
        if card.test_time_augmentation == "flip4":
            x = torch.cat([x, x.flip(3), x.flip(2), x.flip(2).flip(3)])
        for model, _, temperature in runtimes:
            logits = model(x).mean(0)
            if not torch.isfinite(logits).all():
                raise ValueError("Nonfinite output")
            split = len(card.labels)
            groups = groups + torch.softmax(logits[:split] / temperature, dim=0) / len(runtimes)
            if picked:
                concern += torch.softmax(logits[split:], dim=0)[picked].sum().item() / len(runtimes)
    return groups.tolist(), concern if picked else None


def analyze_with_model(image, image_type, quality, db):
    from app.modules.library.identifiers import find_record
    from app.database.connection import Disease

    method = "local-image-model"

    def response(status, message, **extra):
        return {"status": status, "message": message, "method": method, **extra}

    try:
        config = read_configuration()
        if not config:
            return response(
                "model_unavailable",
                "Đã kiểm tra chất lượng ảnh. Chưa có mô hình đã kiểm thử để nhận diện bệnh.",
            )
        card, checkpoint = config
        method = f"{card.architecture}-{card.version}"
        if image_type != card.image_type:
            return response(
                "out_of_scope",
                "Loại ảnh bạn chọn nằm ngoài phạm vi của mô hình.",
                model_version=card.version,
            )
        if any(issue.get("code") != "low_resolution" for issue in quality["issues"]):
            return response(
                "quality_review_required",
                "Hãy xem các lưu ý chất lượng và thử ảnh khác trước khi dùng mô hình.",
                model_version=card.version,
            )
        group_model = getattr(card, "classification_unit", "disease") == "group"
        mapped = [
            find_record(db, Disease, label.disease_id) if label.disease_id else None
            for label in card.labels
        ]
        if not group_model and any(item is None or not item.published for item in mapped):
            return response(
                "model_unavailable", "Ánh xạ chủ đề của mô hình chưa hợp lệ hoặc có bài đã ẩn."
            )
        scores, concern = score_image(image, card, checkpoint)
        if (
            len(scores) != len(card.labels)
            or any(not math.isfinite(v) or not 0 <= v <= 1 for v in scores)
            or abs(sum(scores) - 1) > 0.001
        ):
            raise ValueError("Invalid scores")
        ranked = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)
        advice = (
            {
                "see_doctor": {
                    "title": "Nên đi khám da liễu sớm",
                    "message": (
                        "Ảnh có nét giống một số tổn thương cần bác sĩ kiểm tra, trong đó có tiền ung thư và "
                        "ung thư da. Điều này không có nghĩa là bạn bị ung thư: mô hình đôi khi nhắc "
                        "nhầm ở ảnh bệnh khác. Chỉ bác sĩ khám trực tiếp, đôi khi cần sinh thiết, mới kết luận được."
                    ),
                }
            }
            if concern is not None and concern >= card.concern_score
            else {}
        )

        def related_for(label):
            items = []
            for disease_id in getattr(label, "related_disease_ids", []):
                topic = find_record(db, Disease, disease_id)
                if topic and topic.published:
                    items.append({"disease_id": topic.id, "name": topic.name})
            return items

        # Ba nhóm điểm cao nhất: đúng nhóm nằm trong 3 gợi ý đầu thường xuyên hơn hẳn gợi ý thứ nhất,
        # nên giao diện hiện cả ba để người dùng tham khảo (không phải chẩn đoán).
        top_groups = (
            [
                {
                    "label": card.labels[i].label,
                    "name": getattr(card.labels[i], "display_name", None) or card.labels[i].label,
                    "score": round(scores[i], 4),
                    "related_articles": related_for(card.labels[i]),
                }
                for i in ranked[:3]
            ]
            if group_model
            else None
        )
        if (
            scores[ranked[0]] < card.minimum_score
            or scores[ranked[0]] - scores[ranked[1]] < card.minimum_margin
        ):
            if group_model and scores[ranked[0]] < MINIMUM_HINT_SCORE:
                return response(
                    "insufficient_confidence",
                    "Mô hình chưa nhận ra dấu hiệu rõ ràng trong ảnh này nên không nêu tên nhóm bệnh.",
                    model_version=card.version,
                    **advice,
                )
            extra = {"top_groups": top_groups} if top_groups else {}
            return response(
                "insufficient_confidence",
                (
                    "Mô hình chưa đủ chắc chắn để chọn một nhóm. Ảnh có thể thuộc một trong các nhóm dưới đây."
                    if top_groups
                    else "Mô hình chưa đủ chắc chắn để gợi ý chủ đề. Bạn có thể tra cứu bằng dấu hiệu."
                ),
                model_version=card.version,
                **extra,
                **advice,
            )
        if group_model:
            label = card.labels[ranked[0]]
            related = related_for(label)
            return response(
                "group_result",
                "Mô hình nghiêng nhiều về nhóm đầu tiên dưới đây, nhưng vẫn có thể nhầm. Hãy xem cả ba khả năng.",
                model_version=card.version,
                usage_note=card.usage_note,
                group={
                    "label": label.label,
                    "name": getattr(label, "display_name", None) or label.label,
                    "score": round(scores[ranked[0]], 4),
                },
                related_articles=related,
                top_groups=top_groups,
                score_notice="Điểm phân loại nhóm không phải xác suất mắc từng bệnh trong nhóm.",
                **advice,
            )
        return response(
            "research_result",
            "Gợi ý từ mô hình nghiên cứu, không phải kết luận chẩn đoán.",
            model_version=card.version,
            usage_note=card.usage_note,
            candidates=[
                {
                    "label": card.labels[i].label,
                    "disease_id": mapped[i].id,
                    "name": mapped[i].name,
                    "score": round(scores[i], 4),
                }
                for i in ranked[:3]
            ],
            score_notice="Điểm mô hình không phải xác suất bạn mắc bệnh. Điểm cao cũng không chứng minh ảnh thuộc phạm vi dữ liệu đã kiểm thử.",
        )
    except Exception:
        # Ghi lại lỗi thật; người dùng chỉ thấy thông báo chung và luồng chuyển sang bước dự phòng.
        logging.getLogger(__name__).exception("Local image model failed")
        return response(
            "model_unavailable",
            "Chưa thể chạy mô hình với cấu hình hiện tại. Kết quả kiểm tra chất lượng ảnh vẫn được giữ.",
        )
