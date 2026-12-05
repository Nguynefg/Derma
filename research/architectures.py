"""Các kiến trúc mô hình ảnh được hỗ trợ, dùng chung cho train_v3.py và package_model.py.

Backend (backend/app/modules/images/image_model.py) có một bản sao của hàm build_model;
khi thêm kiến trúc mới phải sửa cả hai nơi.
"""

SUPPORTED = ("resnet18", "efficientnet_b0", "efficientnet_b2", "convnext_tiny")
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
    elif architecture == "convnext_tiny":
        model = models.convnext_tiny(weights=models.ConvNeXt_Tiny_Weights.DEFAULT if pretrained else None)
        model.classifier[2] = nn.Linear(model.classifier[2].in_features, classes)
    else:
        raise ValueError(f"Kiến trúc không hỗ trợ: {architecture}")
    return model


def head_parameters(model, architecture):
    """Tham số của lớp phân loại cuối (học với learning rate cao hơn phần thân)."""
    if architecture == "resnet18":
        return list(model.fc.parameters())
    return list(model.classifier.parameters())
