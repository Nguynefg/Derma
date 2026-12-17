"""Đóng gói v6+v7 đoán chung thành bộ tệp mà web đọc được (best.pt = v6, v7.pt, model-card.json, evaluation.json).

Không chấm lại ảnh: lấy điểm test đã lưu (score_models.py) và ngưỡng đã chốt trên validation (compare_v7.py --choose).
Chạy: python package_v7.py --out artifacts/final-v6v7/web-package
"""

import argparse
import hashlib
import json
import shutil
from pathlib import Path

import numpy as np

from compare_v7 import CANCER, DOMAINS, HEALTHY, POLICY, blend, hits, scores, unseen


def main(args):
    import torch
    from sklearn.metrics import balanced_accuracy_score, classification_report, f1_score

    policy = json.loads(POLICY.read_text(encoding="utf-8"))
    assert policy["weight_v7"] == 0.5
    rule, temperature = policy["validation"]["0.5"], policy["temperature"]
    frame, labels, diseases, z = scores("test")
    y = np.array([labels.index(d) for d in frame.dx])
    p, fine = blend(z, len(labels), temperature, 0.5)
    # Ảnh DermNet mà bản cũ từng học thì bỏ, đúng như bảng so sánh.
    keep = unseen(frame) | ~frame.source.isin(DOMAINS["Ảnh rõ (DermNet)"]).to_numpy()
    (hit, hit3), guess, told = hits(p, y), p.argmax(1), p.max(1) >= rule["minimum_score"]
    user = keep & (frame.source == "scin").to_numpy()
    cancer = [c for c in CANCER if c in diseases]
    alarm = fine[:, [diseases.index(c) for c in cancer]].sum(1) >= rule["cancer_warning"]
    ill, healthy = frame.disease.isin(CANCER).to_numpy(), (frame.dx == HEALTHY).to_numpy()

    out = Path(args.out)
    out.mkdir(parents=True)
    sha = {}
    for name, file in (("v6", "best.pt"), ("v7", "v7.pt")):
        shutil.copyfile(f"artifacts/final-v6v7/{name}.pt", out / file)
        sha[name] = hashlib.sha256((out / file).read_bytes()).hexdigest()
    checkpoint = torch.load(out / "best.pt", map_location="cpu", weights_only=True)
    old = json.loads(Path(args.old_card).read_text(encoding="utf-8"))
    names = {x["label"]: x for x in old["labels"]} | {
        HEALTHY: {"label": HEALTHY, "disease_id": None, "display_name": "Không thấy dấu hiệu rõ (không loại trừ bệnh)", "related_disease_ids": []}}
    pct = lambda v: f"{v:.1%}".replace(".", ",")
    report = {
        "macro_f1": float(f1_score(y[keep], guess[keep], average="macro", zero_division=0)),
        "balanced_accuracy": float(balanced_accuracy_score(y[keep], guess[keep])),
        "top1": float(hit[keep].mean()), "top3": float(hit3[keep].mean()),
        "user_photos": {"n": int(user.sum()), "top1": float(hit[user].mean()), "top3": float(hit3[user].mean())},
        "test_selective_metrics": {"coverage": float(told[keep].mean()), "accuracy": float(hit[keep & told].mean()), "n": int((keep & told).sum())},
        "concern": {"caught": float(alarm[ill].mean()), "false_alarm": float(alarm[~ill & ~healthy].mean()),
                    "caught_user_photos": [int(alarm[ill & user].sum()), int((ill & user).sum())]},
        "classification_report": classification_report(y[keep], guess[keep], labels=range(len(labels)), target_names=labels, output_dict=True, zero_division=0),
        "held_out_groups": int(frame.group[keep].nunique()), "held_out_images": int(keep.sum()),
        "labels": labels, "image_type": "clinical", "classification_unit": "group", "checkpoint_sha256": sha["v6"],
        "companion_sha256": [sha["v7"]], "dataset_manifest_sha256": checkpoint["manifest_sha256"],
        "validation_policy": {"minimum_score": rule["minimum_score"], "minimum_margin": 0.0, "temperature": temperature["v6"],
                              "companion_temperatures": [temperature["v7"]], "concern_score": rule["cancer_warning"]},
        "policy_selected_on": "validation", "test_time_augmentation": "flip4",
        "notes": ["Tập test đã đọc hai lần: lần đầu cho v6, lần hai cho v7."],
    }
    (out / "evaluation.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    s, c = report["test_selective_metrics"], report["concern"]
    card = {
        "version": "v6+v7", "architecture": checkpoint["architecture"], "image_type": "clinical", "input_size": checkpoint["input_size"],
        "checkpoint": "best.pt", "checkpoint_sha256": sha["v6"], "dataset_manifest_sha256": checkpoint["manifest_sha256"],
        "classification_unit": "group", "labels": [names[x] for x in labels],
        "temperature": temperature["v6"], "minimum_score": rule["minimum_score"], "minimum_margin": 0.0, "test_time_augmentation": "flip4",
        "companions": [{"checkpoint": "v7.pt", "checkpoint_sha256": sha["v7"], "architecture": "convnext_base", "temperature": temperature["v7"]}],
        "diseases": diseases, "concern_diseases": cancer, "concern_score": rule["cancer_warning"],
        "evaluation_report": "evaluation.json", "evaluation_sha256": hashlib.sha256((out / "evaluation.json").read_bytes()).hexdigest(),
        "reviewed_for_research": True, "reviewed_by": "Automated technical evaluation; no clinician review",
        "data_limitations": [
            "Mỗi nhãn là một nhóm nhiều bệnh; không xác định bệnh riêng. Chưa có bác sĩ thẩm định.",
            f"Thử trên {report['held_out_images']:,} ảnh chưa học, nhiều nguồn: nhóm đúng đứng đầu {pct(report['top1'])}, nằm trong 3 gợi ý {pct(report['top3'])}.".replace(",", ".", 1),
            f"Riêng ảnh người dùng tự chụp: đứng đầu {pct(report['user_photos']['top1'])}, nằm trong 3 gợi ý {pct(report['user_photos']['top3'])}.",
            f"Mô hình chắc ở {pct(s['coverage'])} số ảnh; đúng {pct(s['accuracy'])} trong số đó.",
            f"Lời nhắc đi khám sớm bắt được {pct(c['caught'])} ảnh ung thư hoặc tiền ung thư, nhưng chỉ {c['caught_user_photos'][0]}/{c['caught_user_photos'][1]} ảnh người dùng tự chụp. Không có lời nhắc không có nghĩa là lành tính.",
            "Chưa chia được theo người bệnh ở mọi nguồn ảnh, nên có thể còn trùng người giữa các tập.",
        ],
        "usage_note": "Hai mạng ConvNeXt (Small và Base) đoán chung 24 nhóm nhãn gộp. Chỉ để tham khảo, chưa có thẩm định lâm sàng; không dùng để chẩn đoán.",
    }
    (out / "model-card.json").write_text(json.dumps(card, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: report[k] for k in ("macro_f1", "balanced_accuracy", "top1", "top3", "user_photos", "test_selective_metrics", "concern", "held_out_images")}, indent=1))
    print("\n".join(card["data_limitations"]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True)
    parser.add_argument("--old-card", default="artifacts/v3/package-3.1/model-card.json")
    main(parser.parse_args())
