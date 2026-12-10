"""Match model output to published database records, without inventing diagnoses."""

from app.modules.library.identifiers import find_record
from sqlalchemy import select
from app.database.models import Disease
import app.modules.images.image_model as image_model
from app.modules.images.vision_labels import photo_scope
from app.modules.library.specialties import supports_photo


def lookalikes(db, english_name):
    """Tên tiếng Việt các bệnh "dễ nhầm với" của bài (phần hướng dẫn bài da liễu), để người dùng
    đối chiếu ngay trên kết quả ảnh."""
    from app.data.article_guides import GUIDES

    guide = GUIDES.get(english_name)
    if not guide:
        return []
    names = [name for name, _ in guide["confused"]]
    rows = dict(db.execute(select(Disease.english_name, Disease.name).where(
        Disease.english_name.in_(names), Disease.published == True,
        Disease.review_status != "icd_classification",
    )).all())
    return [{"name": rows[name], "hint": without_name(hint, rows[name])}
            for name, hint in guide["confused"] if name in rows]


def without_name(hint, name):
    """Bỏ phần tên bệnh lặp ở đầu chú thích, kể cả tên rút gọn (các chữ theo đúng thứ tự trong tên):
    "chàm đồng tiền chảy dịch" → "Chảy dịch", "nấm chân ở kẽ ngón" (Nấm bàn chân) → "Ở kẽ ngón"."""
    words, name_words = hint.split(" "), name.lower().replace("(", " ").replace(")", " ").split()
    n = pos = 0
    while n < len(words) - 1 and words[n].lower() in name_words[pos:]:
        pos = name_words.index(words[n].lower(), pos) + 1
        n += 1
    rest = " ".join(words[n:])
    return rest[:1].upper() + rest[1:]


def catalog_coverage(db):
    topics = list(db.scalars(select(Disease).where(Disease.published == True)))
    photo_topics = [topic for topic in topics if supports_photo(topic)]
    by_id = {str(topic.id): topic for topic in photo_topics}
    by_id.update({topic.slug: topic for topic in photo_topics})
    try:
        configured = image_model.read_configuration()
    except Exception:
        configured = None
    labels = configured[0].labels if configured else []
    linked_ids = {
        disease_id
        for label in labels
        for disease_id in (
            [label.disease_id] if label.disease_id else getattr(label, "related_disease_ids", [])
        )
    }
    supported = [
        {"disease_id": by_id[disease_id].id, "name": by_id[disease_id].name}
        for disease_id in sorted(linked_ids)
        if disease_id in by_id
    ]
    return {
        "published_topics": len(topics),
        "photo_topics": len(photo_topics),
        "mapped_topics": len(supported),
        "mapped_labels": supported,
        "mapping_valid": bool(labels) and linked_ids <= set(by_id),
        "notice": "Có bài trong CSDL không có nghĩa mô hình đã được huấn luyện cho bệnh đó.",
    }


def match_model_result(result, db):
    """A match confirms a catalog link; it does not confirm the patient's disease."""
    result = {**result}
    status = result.get("status")
    result["database_match"] = {
        "status": (
            "inconclusive" if status in {"insufficient_confidence", "unknown"} else "not_evaluated"
        ),
        "message": "Chưa đủ cơ sở đối chiếu ảnh với bệnh lý trong CSDL; không thể kết luận ảnh nằm ngoài thư viện.",
    }
    # Bài đọc kèm từng nhóm trong top-3: chỉ giữ bài da liễu đang xuất bản, mỗi bài một lần.
    if result.get("top_groups"):
        seen_top = set()
        groups = []
        for group in result["top_groups"]:
            related = []
            for candidate in group.get("related_articles", []):
                topic = find_record(db, Disease, candidate["disease_id"])
                if topic and topic.published and supports_photo(topic) and topic.id not in seen_top:
                    seen_top.add(topic.id)
                    related.append({"disease_id": topic.id, "slug": topic.slug, "name": topic.name,
                                    "lookalikes": lookalikes(db, topic.english_name)})
            groups.append({**group, "related_articles": related})
        result["top_groups"] = groups
    if status == "group_result":
        related = []
        seen = set()
        for candidate in result.get("related_articles", []):
            topic = find_record(db, Disease, candidate["disease_id"])
            if topic and topic.published and supports_photo(topic) and topic.id not in seen:
                seen.add(topic.id)
                related.append({"disease_id": topic.id, "name": topic.name})
        result["related_articles"] = related
        result.pop("candidates", None)
        result["database_match"] = {
            "status": "matched" if related else "missing_article",
            "message": (
                "Bài đọc liên quan đến nhóm nhãn, không xác nhận bệnh riêng lẻ."
                if related else "Nhóm nhãn chưa có bài da liễu đang xuất bản để liên kết."
            ),
        }
        return result
    if status != "research_result":
        result.pop("candidates", None)
        return result
    candidates = result.get("candidates", [])
    enriched = []
    for candidate in candidates:
        topic = find_record(db, Disease, candidate["disease_id"])
        if topic is None or not topic.published or not supports_photo(topic):
            result.pop("candidates", None)
            result["status"] = "catalog_mismatch"
            result["message"] = (
                "Nhãn mô hình chưa có bài đang xuất bản phù hợp trong thư viện. Điều này không xác nhận ảnh thuộc một bệnh mới."
            )
            result["database_match"] = {"status": "missing_article", "message": result["message"]}
            return result
        enriched.append(
            {
                **candidate,
                "disease_id": topic.id,
                "slug": topic.slug,
                "name": topic.name,
                "english_name": topic.english_name,
                "category": topic.category,
                "summary": topic.summary,
                "content_version": topic.version,
                "photo_scope": photo_scope(getattr(topic, "slug", "")),
                "lookalikes": lookalikes(db, topic.english_name),
            }
        )
    if not enriched:
        result["status"] = "insufficient_confidence"
        result["message"] = "Mô hình không có chủ đề để đối chiếu với thư viện."
        result["database_match"]["status"] = "inconclusive"
        result.pop("candidates", None)
        return result
    result["candidates"] = enriched
    result["database_match"] = {
        "status": "matched",
        "message": "Các chủ đề gợi ý dưới đây có bài đang xuất bản trong CSDL. Đây không phải xác nhận chẩn đoán.",
    }
    return result
