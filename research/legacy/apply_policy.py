"""Đóng gói lại một mô hình đã có với ngưỡng mới chọn từ selective_curve.py (không train lại).

Trọng số giữ nguyên. Ngưỡng được chọn CHỈ trên validation theo mục tiêu độ đúng; số liệu test tính lại
với đúng cách chấm mà web dùng (có hoặc không có TTA), rồi ghi vào evaluation.json và model-card.json mới.

Chạy: python legacy/apply_policy.py --source ../backend/models/active --curve artifacts/v3/selective-curve \
          --tta flip4 --target 0.90 --version folder-groups-v3.1 --out artifacts/v3/package-3.1
"""

import argparse
import hashlib
import json
import shutil
from pathlib import Path

import numpy as np
from sklearn.metrics import balanced_accuracy_score, classification_report, confusion_matrix, f1_score

from selective_curve import curve, softmax


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def selective(stats, total):
    return {"accepted": stats["accepted"], "total": total, "coverage": stats["coverage"],
            "accuracy_on_accepted": stats["accuracy"]}


def main(args):
    source, out = Path(args.source), Path(args.out)
    if out.exists():
        raise FileExistsError("Giữ nguyên gói cũ; chọn thư mục mới")
    card = json.loads((source / "model-card.json").read_text(encoding="utf-8"))
    report = json.loads((source / "evaluation.json").read_text(encoding="utf-8"))
    data = np.load(Path(args.curve) / "logits.npz")
    if list(data["labels"]) != report["labels"]:
        raise ValueError("Logits không khớp nhãn của mô hình")
    if sha(source / card["checkpoint"]) != card["checkpoint_sha256"]:
        raise ValueError("Trọng số đã bị đổi")

    result = curve(data, args.tta)
    row = next(r for r in result["curve"] if abs(r["target_validation_accuracy"] - args.target) < 1e-9)
    policy = row["policy"]
    pick = (lambda l: l[:, 0]) if args.tta == "none" else (lambda l: l.mean(1))
    logits, targets = pick(data["test_logits"]), data["test_targets"]
    predicted = logits.argmax(1)
    labels = report["labels"]
    report.update({
        "macro_f1": float(f1_score(targets, predicted, average="macro", zero_division=0)),
        "balanced_accuracy": float(balanced_accuracy_score(targets, predicted)),
        "classification_report": classification_report(
            targets, predicted, labels=list(range(len(labels))), target_names=labels,
            output_dict=True, zero_division=0),
        "confusion_matrix": confusion_matrix(targets, predicted, labels=list(range(len(labels)))).tolist(),
        "test_top3_accuracy": result["test_top3"],
        "test_time_augmentation": args.tta,
        "validation_policy": policy,
        "policy_selected_on": "validation",
        "policy_selection_rule": f"Tỉ lệ trả lời lớn nhất trên validation với độ đúng >= {args.target:.0%}",
        "validation_selective_metrics": selective(row["validation"], len(data["validation_targets"])),
        "test_selective_metrics": selective(row["test"], len(targets)),
    })
    # Kiểm tra chéo: ngưỡng áp lên logits test phải ra đúng con số đã báo.
    probs = softmax(logits, policy["temperature"])
    top2 = np.sort(probs, 1)[:, -2:]
    accepted = (top2[:, 1] >= policy["minimum_score"]) & (top2[:, 1] - top2[:, 0] >= policy["minimum_margin"])
    assert int(accepted.sum()) == row["test"]["accepted"]

    out.mkdir(parents=True)
    (out / "evaluation.json").write_text(json.dumps(report, indent=2, allow_nan=False), encoding="utf-8")
    shutil.copyfile(source / card["checkpoint"], out / card["checkpoint"])
    test = row["test"]
    card.update({
        "version": args.version,
        **policy,
        "test_time_augmentation": args.tta,
        "evaluation_sha256": sha(out / "evaluation.json"),
        "data_limitations": [
            x for x in card["data_limitations"] if not x.startswith(("Test:", "Qua ngưỡng"))
        ] + [
            f"Test: độ chính xác nhóm {report['classification_report']['accuracy']:.1%}; "
            f"độ chính xác cân bằng {report['balanced_accuracy']:.1%}; macro-F1 {report['macro_f1']:.3f}; "
            f"top-3 {result['test_top3']:.1%}.",
            f"Qua ngưỡng {test['coverage']:.1%} ảnh; đúng nhóm {test['accuracy']:.1%} trong số đó. "
            "Không phải xác suất mắc bệnh.",
        ],
    })
    (out / "model-card.json").write_text(json.dumps(card, indent=2), encoding="utf-8")
    print(json.dumps({"version": args.version, "policy": policy, "tta": args.tta,
                      "validation": row["validation"], "test": test,
                      "top1": report["classification_report"]["accuracy"], "top3": result["test_top3"]},
                     indent=2, ensure_ascii=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True)
    parser.add_argument("--curve", required=True)
    parser.add_argument("--tta", choices=["none", "flip4"], required=True)
    parser.add_argument("--target", type=float, required=True)
    parser.add_argument("--version", required=True)
    parser.add_argument("--out", required=True)
    main(parser.parse_args())
