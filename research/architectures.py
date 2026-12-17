"""Các kiến trúc mô hình ảnh được hỗ trợ, dùng chung cho mọi script huấn luyện và đóng gói.

Backend (backend/app/modules/images/image_model.py) có một bản sao của hàm build_model;
khi thêm kiến trúc mới phải sửa cả hai nơi.
"""

import re

MEAN, STD = [0.485, 0.456, 0.406], [0.229, 0.224, 0.225]
SUPPORTED = ("resnet18", "efficientnet_b0", "efficientnet_b2", "convnext_tiny", "convnext_small", "convnext_base")
INPUT_SIZES = (224, 256, 288, 320)


def build_model(architecture, classes, pretrained=False):
    """Tạo mạng torchvision với lớp cuối có `classes` đầu ra. Tên tham số giữ chuẩn torchvision."""
    from torch import nn
    from torchvision import models

    if architecture == "resnet18":
        model = models.resnet18(weights=models.ResNet18_Weights.DEFAULT if pretrained else None)
        model.fc = nn.Linear(model.fc.in_features, classes)
    elif architecture == "efficientnet_b0":
        model = models.efficientnet_b0(weights=models.EfficientNet_B0_Weights.DEFAULT if pretrained else None)
        model.classifier[1] = nn.Linear(model.classifier[1].in_features, classes)
    elif architecture == "efficientnet_b2":
        model = models.efficientnet_b2(weights=models.EfficientNet_B2_Weights.DEFAULT if pretrained else None)
        model.classifier[1] = nn.Linear(model.classifier[1].in_features, classes)
    elif architecture in ("convnext_tiny", "convnext_small", "convnext_base"):
        model = getattr(models, architecture)(weights="DEFAULT" if pretrained else None)
        model.classifier[2] = nn.Linear(model.classifier[2].in_features, classes)
    else:
        raise ValueError(f"Kiến trúc không hỗ trợ: {architecture}")
    return model


def head_parameters(model, architecture):
    """Tham số của lớp phân loại cuối (học với learning rate cao hơn phần thân)."""
    if architecture == "resnet18":
        return list(model.fc.parameters())
    return list(model.classifier.parameters())


def meta_to_torchvision(state):
    """Đổi tên tham số ConvNeXt của Meta sang cách đặt tên của torchvision."""
    inner = {"dwconv": "0", "norm": "2", "pwconv1": "3", "pwconv2": "5"}
    result = {}
    for key, value in state.items():
        if m := re.fullmatch(r"downsample_layers\.(\d)\.(\d)\.(\w+)", key):
            result[f"features.{int(m[1]) * 2}.{m[2]}.{m[3]}"] = value
        elif m := re.fullmatch(r"stages\.(\d)\.(\d+)\.gamma", key):
            result[f"features.{int(m[1]) * 2 + 1}.{m[2]}.layer_scale"] = value.reshape(-1, 1, 1)
        elif m := re.fullmatch(r"stages\.(\d)\.(\d+)\.(\w+)\.(weight|bias)", key):
            result[f"features.{int(m[1]) * 2 + 1}.{m[2]}.block.{inner[m[3]]}.{m[4]}"] = value
        elif m := re.fullmatch(r"(norm|head)\.(weight|bias)", key):
            result[f"classifier.{'0' if m[1] == 'norm' else '2'}.{m[2]}"] = value
        else:
            raise ValueError(f"Tham số lạ: {key}")
    return result
