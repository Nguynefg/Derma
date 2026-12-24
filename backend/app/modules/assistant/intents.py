"""Hiểu loại câu hỏi ("có lây không", "kiêng gì"…) và trả đúng phần bài viết.

Chỉ dùng nội dung đã có trong thư viện; phần nào bài chưa có thì nói rõ là chưa có,
không chép đoạn tổng quan thay vào. Không gọi mô hình ngôn ngữ.
"""

import re
import unicodedata

from app.data.article_guides import GUIDES
from app.data.article_guides_general import GENERAL_CONTAGIOUS, GENERAL_NOT_CONTAGIOUS
from app.modules.assistant.knowledge import normalize


# (loại, nhãn hiển thị, id phần trong trang bài, mẫu câu hỏi có dấu). Thứ tự = ưu tiên.
# Gõ có dấu thì so có dấu ("chưa" ≠ "chữa", "vị trí" ≠ "trị"); gõ không dấu thì so bản bỏ dấu.
INTENTS = [
    ("contagion", "Có lây không", "contagion",
     r"\blây\b|truyền nhiễm"),
    ("doctor", "Khi nào cần đi khám", "doctor",
     r"khi nào (?:cần |nên |phải )?(?:đi )?khám|nguy hiểm|nghiêm trọng|có sao không|có làm sao không|có ảnh hưởng gì|đi viện|đi khám|gặp bác sĩ|cấp cứu"),
    ("confused", "Dễ nhầm với", "confused",
     r"nhầm|phân biệt|khác gì|khác nhau|giống bệnh|giống với"),
    ("treatment", "Hướng xử trí", "handling",
     r"điều trị|chữa|\btrị\b(?! giá)|thuốc|\bkhỏi\b|hết hẳn|xử trí|xử lý"),
    ("care", "Chăm sóc và phòng ngừa", "handling",
     r"kiêng|ăn gì|uống gì|chăm sóc|nên làm gì|làm gì|rửa|\btắm\b|\bbôi\b|dưỡng ẩm|phòng ngừa|"
     r"phòng tránh|\btránh\b|hạn chế|sinh hoạt"),
    ("cause", "Nguyên nhân", "risk",
     r"nguyên nhân|tại sao|vì sao|do đâu|do gì|yếu tố|ai dễ bị|dễ mắc|di truyền"),
    ("symptoms", "Dấu hiệu", "symptoms",
     r"triệu chứng|dấu hiệu|biểu hiện|nhận biết|trông như thế nào|như thế nào"),
]
LABELS = {key: label for key, label, _, _ in INTENTS}
# Tên mục đúng như trong trang bài, cho nút "Đọc phần … trong bài".
SECTION_LABELS = {"overview": "Tổng quan", "contagion": "Có lây không", "doctor": "Khi nào cần đi khám", "confused": "Dễ nhầm với",
                  "handling": "Hướng xử trí thường gặp", "care": "Phòng ngừa & chăm sóc",
                  "risk": "Yếu tố liên quan", "symptoms": "Dấu hiệu"}

# Câu giữ chỗ trong bản tóm tắt: không phải thông tin, không đưa vào câu trả lời.
PLACEHOLDER = re.compile(
    r"chưa cung cấp|xem tài liệu nguồn|tham khảo nguồn|bản tóm tắt|không tự dùng thuốc dựa trên",
    re.IGNORECASE,
)

CONTAGIOUS = {
    "Athlete’s foot": "Có thể lây qua sàn nhà tắm, khăn, giày dép dùng chung.",
    "Boils": "Vi khuẩn trong mủ có thể lây qua tiếp xúc hoặc khăn dùng chung; rửa tay sau khi chạm vào nhọt.",
    "Chickenpox": "Lây rất mạnh qua đường hô hấp và dịch mụn nước, cho tới khi mọi nốt đã đóng vảy.",
    "Cold sores": "Lây qua tiếp xúc gần như hôn, dùng chung cốc, son môi, nhất là khi đang có mụn nước.",
    "Folliculitis": "Phần lớn không lây; một số trường hợp do vi khuẩn có thể lây qua dao cạo, khăn dùng chung.",
    "Fungal nail infection": "Có thể lây qua sàn ẩm, dụng cụ làm móng, giày dép dùng chung, nhưng lây chậm.",
    "Hand, foot and mouth disease": "Lây qua nước bọt, dịch mụn nước và phân; trẻ nên nghỉ học theo hướng dẫn của cơ sở y tế.",
    "Head lice and nits": "Lây chủ yếu khi đầu chạm đầu, ít hơn qua lược, mũ, gối dùng chung.",
    "Impetigo": "Lây qua tiếp xúc trực tiếp với vùng tổn thương và qua khăn, đồ dùng chung.",
    "Molluscum contagiosum": "Lây qua tiếp xúc da và đồ dùng chung; gãi có thể làm lan sang vùng da khác.",
    "Ringworm (tinea)": "Lây qua tiếp xúc da, khăn, đồ dùng chung và từ chó mèo bị nấm.",
    "Scabies": "Lây qua tiếp xúc da gần gũi, kéo dài; người sống cùng nhà nên được điều trị cùng lúc.",
    "Shingles (herpes zoster)": (
        "Zona không lây thành zona, nhưng dịch mụn nước có thể gây thủy đậu cho người chưa từng mắc "
        "hoặc chưa tiêm phòng."
    ),
    "Tinea capitis": "Lây qua tiếp xúc, lược, mũ, gối dùng chung và từ vật nuôi.",
    "Tinea cruris": "Có thể lây qua khăn, quần áo, và từ nấm ở bàn chân của chính mình.",
    "Warts and verrucas": "Lây qua tiếp xúc da và sàn ẩm như bể bơi, nhà tắm, nhưng lây chậm.",
    "Pityriasis versicolor": "Không lây đáng kể: nấm gây bệnh vốn có sẵn trên da mọi người.",
    "Malassezia folliculitis": "Không lây đáng kể: nấm gây bệnh vốn có sẵn trên da mọi người.",
    "Candidal intertrigo": "Thường không lây; nấm phát triển do vùng nếp gấp ẩm và cọ xát.",
    "Cellulitis": "Thường không lây qua tiếp xúc thông thường.",
    "Erythrasma": "Ít lây; liên quan vùng da nếp gấp ẩm.",
    "Pitted keratolysis": "Ít lây; liên quan bàn chân đổ mồ hôi và ẩm lâu.",
    "Angular cheilitis": "Thường không lây.",
    "Paronychia": "Thường không lây.",
}
NOT_CONTAGIOUS = set("""
Acanthosis nigricans|Acne|Actinic keratoses|Alopecia areata|Aphthous ulcer|Atopic dermatitis|
Basal cell carcinoma|Bullous pemphigoid|Capillaritis|Cherry angioma|Chilblains|Contact dermatitis|
Cradle cap|Cutaneous lupus erythematosus|Cutaneous small vessel vasculitis|Cutaneous squamous cell carcinoma|
Dandruff|Dermatitis herpetiformis|Dermatofibroma|Dermatomyositis|Discoid eczema|Dyshidrotic eczema (pompholyx)|
Epidermoid cyst|Epidermolysis bullosa|Erythema multiforme|Erythema nodosum|Female pattern hair loss|
Fixed drug eruption|Geographic tongue|Granuloma annulare|Guttate psoriasis|Heat rash (miliaria)|
Hidradenitis suppurativa (HS)|Hives (urticaria)|Hyperhidrosis|Ichthyosis|Ingrown toenail|Intertrigo|
Keloid scars|Keratosis pilaris|Lentigo maligna|Lichen planus|Lichen sclerosus|Lichen simplex|
Male pattern hair loss|Melanoma|Melasma|Milium (milia)|Morbilliform drug reaction|Morphoea|Nail psoriasis|
Nodular prurigo|Non-melanoma skin cancer|Onycholysis|Palmoplantar psoriasis|Pemphigus vulgaris|
Periorificial dermatitis|Pityriasis alba|Pityriasis lichenoides|Pityriasis rosea|Pseudofolliculitis barbae|
Psoriasis|Pyogenic granuloma|Rosacea|Scalp psoriasis|Seborrhoeic dermatitis|Seborrhoeic keratosis|Skin tags|
Solar lentigo|Stevens–Johnson syndrome / toxic epidermal necrolysis|Sunburn|Telogen effluvium|
Traction alopecia|Urticarial vasculitis|Venous eczema|Vitiligo
""".replace("\n", "").split("|"))
CONTAGIOUS.update(GENERAL_CONTAGIOUS)
NOT_CONTAGIOUS |= GENERAL_NOT_CONTAGIOUS
assert not (NOT_CONTAGIOUS | set(CONTAGIOUS)) - set(GUIDES), (NOT_CONTAGIOUS | set(CONTAGIOUS)) - set(GUIDES)


def _accent_aware(question):
    text = unicodedata.normalize("NFC", question).lower()
    accented = normalize(text) != text
    return (text, accented) if accented else (normalize(text), accented)


def detect_intent(question):
    """Loại câu hỏi đầu tiên khớp, hoặc None (câu hỏi chung: "là gì", chỉ nêu tên bệnh)."""
    value, accented = _accent_aware(question)
    for key, _, _, pattern in INTENTS:
        if re.search(pattern if accented else normalize(pattern), value):
            return key
    return None


def sentences(*texts):
    parts = []
    for text in texts:
        for sentence in re.split(r"(?<=[.!?])\s+", (text or "").strip()):
            if sentence and not PLACEHOLDER.search(sentence) and sentence not in parts:
                parts.append(sentence)
    return " ".join(parts)


def section_answer(disease, intent, symptom_names=(), names=None):
    """Nội dung trả lời và phần bài tương ứng; text rỗng nghĩa là bài chưa có thông tin này."""
    guide = GUIDES.get(disease.english_name) or {}
    section = next(s for key, _, s, _ in INTENTS if key == intent)
    text = ""
    if intent == "contagion":
        text = CONTAGIOUS.get(disease.english_name) or (
            "Không lây từ người sang người." if disease.english_name in NOT_CONTAGIOUS else ""
        )
        if not text:
            found = [s for s in re.split(r"(?<=[.!?])\s+", " ".join(
                filter(None, [disease.summary, disease.details, disease.risk_factors]))) if "lây" in s.lower()]
            text = sentences(" ".join(found))
            section = "overview"  # trang bài không có mục "Có lây không", câu này nằm ở Tổng quan
    elif intent == "doctor":
        text = guide.get("doctor", "")
        if not text:
            text = sentences(" ".join(s for s in re.split(r"(?<=[.!?])\s+", disease.details or "")
                                      if re.search(r"khám|nhân viên y tế|bác sĩ", s, re.IGNORECASE)))
    elif intent == "confused":
        from app.modules.images.image_catalog import without_name

        names = names or {}
        text = "\n".join(f"- **{names.get(name, name)}**: {without_name(hint, names.get(name, name))}"
                         for name, hint in guide.get("confused", []))
    elif intent in {"treatment", "care"}:
        care = guide.get("care", "")
        text = sentences(care, disease.prevention)
        if not care:
            section = "care"
    elif intent == "cause":
        text = sentences(disease.risk_factors)
    elif intent == "symptoms":
        listed = ", ".join(symptom_names)
        text = sentences(disease.details) + (f"\n\nDấu hiệu được ghi nhận: {listed}." if listed else "")
    return {"text": text.strip(), "section": section}


def compose(disease, intent, part, question=""):
    """Câu trả lời ngắn: tiêu đề, nội dung đúng phần hỏi (hoặc nói rõ là chưa có), lời nhắc."""
    label = LABELS[intent]
    lines = [f"**{part.get('title') or disease.name + ': ' + label.lower()}**"]
    value, accented = _accent_aware(question)
    if intent == "treatment" and re.search(r"khỏi|hết hẳn|dứt điểm" if accented else r"khoi|het han|dut diem", value):
        lines.append(f"Bài {disease.name} trong thư viện chưa nói rõ bệnh có khỏi hẳn được hay không; "
                     "bác sĩ sẽ cho biết dựa trên thể bệnh và mức độ. Dưới đây là hướng xử trí thường gặp.")
    if part["text"]:
        lines.append(part["text"])
    elif part.get("missing"):
        lines.append(part["missing"])
    else:
        lines.append(f"Bài {disease.name} trong thư viện chưa có thông tin về {label.lower()}. "
                     "Bạn có thể đọc bài đầy đủ hoặc hỏi bác sĩ để được tư vấn đúng trường hợp của mình.")
    if intent == "treatment":
        lines.append("Thuốc và liều dùng cần bác sĩ chỉ định; đây không phải phác đồ điều trị.")
    return "\n\n".join(lines)


# --- Dấu hiệu nguy hiểm -------------------------------------------------------------

# (nhãn, mẫu có dấu, mẫu không dấu nếu bỏ dấu máy móc sẽ trùng từ thường). Mẫu không dấu được đổi
# sang chữ thường, nên không dùng \\S, \\W… trong mẫu.
RED_FLAGS = [
    ("khó thở", r"khó thở|thở khó|thở gấp|thở rít|ngạt thở|tức thở|hụt hơi"
                r"|\b(?:không|chẳng|ko|k) (?:thể )?thở (?:được|nổi)"
                r"|\bthở (?:không|chẳng|ko|k) (?:được|nổi|kịp|ra hơi)"),
    ("đau ngực", r"\b(?:đau|tức|nhói|thắt)(?: (?:tức|thắt|nhói|ở|vùng|bên|lồng))* ngực"
                 r"|\bngực (?:bị |rất |đang )?(?:đau|tức|nhói)"),
    ("lơ mơ, ngất hoặc co giật", r"\bngất\b|bất tỉnh|lơ mơ|co giật|lú lẫn"),
    ("dấu hiệu đột quỵ", r"yếu nửa người|liệt nửa người|méo miệng|miệng (?:bị )?méo|nói ngọng đột ngột|tê nửa người"),
    ("sưng môi, mặt hoặc họng",
     r"\b(?:sưng|phù)(?: (?:to|phù|nề|tấy|húp|vùng|cả|mắt))* (?:môi|mặt|lưỡi|họng|mí mắt)"
     r"|\b(?:môi|mặt|lưỡi|họng|mí mắt) (?:(?:bị|đang|đã|hơi) )?(?:sưng|phù(?! hợp))"),
    ("sốt cao kèm ban xuất huyết", r"(?:sốt cao|sốt).*(?:chấm xuất huyết|ban xuất huyết|chấm đỏ không mất)"
                                 r"|(?:chấm xuất huyết|ban xuất huyết).*sốt"),
    ("bong da, loét miệng sau dùng thuốc", r"bong da|tróc da (?:từng|cả) mảng|phồng rộp khắp người"
                                        r"|(?:loét miệng|loét môi).*thuốc|thuốc.*(?:bong da|loét miệng)"),
    ("zona hoặc mụn nước gần mắt", r"(?:zona|giời leo|mụn nước).*\bmắt\b(?! cá)|\bmắt\b(?! cá).*(?:zona|giời leo)"),
    ("đau đầu dữ dội đột ngột", r"đau đầu dữ dội|đau đầu như búa bổ|đau đầu đột ngột"),
    ("chảy máu nhiều", r"chảy máu (?:nhiều|(?:không|ko|k) (?:cầm|ngừng|dứt))|máu chảy (?:nhiều|(?:không|ko|k) (?:cầm|ngừng|dứt))"
                       r"|\b(?:nôn|ói|ho) (?:ra )?máu\b|\b(?:ngoài|cầu|tiêu) ra máu\b"),
    ("vùng da sưng nóng lan nhanh, sốt", r"(?:sưng|đỏ).*(?:lan nhanh|lan rộng nhanh).*|(?:lan nhanh).*sốt"),
    # "Ngứa muốn chết" là cách nói quá; "tu tu" gõ không dấu thường là "từ từ" nên cần từ đi kèm.
    ("ý nghĩ tự làm hại bản thân",
     r"tự tử|tự sát|(?<!ngứa )(?<!ngứa quá )(?<!rát )(?<!xót )muốn chết|không muốn sống|chán sống|tự làm hại|kết liễu",
     r"(?:muon|dinh|nghi|y|doi|cach|tung) (?:den |toi |ve |chuyen |viec )?tu tu\b|^tu tu$|tu sat"
     r"|(?<!ngua )(?<!ngua qua )(?<!rat )(?<!xot )muon chet|khong muon song|chan song|tu lam hai|ket lieu"),
]
# Phủ định chỉ tính khi đứng ngay trước dấu hiệu ("không khó thở", "chưa từng bị ngất"). Các từ khác
# hoặc dấu câu chen giữa là ý khác: "uống thuốc không đỡ, khó thở" vẫn phải cảnh báo.
# "Chưa hết khó thở" nghĩa là vẫn còn, nên không tính là phủ định.
NEGATION = re.compile(
    r"\b(?:không|chưa|chẳng|ko|k|(?<!không )(?<!chưa )(?<!chẳng )(?<!ko )(?<!k )hết)\s+"
    r"(?:(?:bị|còn|có|thấy|hề|từng|phải|cảm|dấu|hiệu|triệu|chứng|bao|giờ)\s+){0,5}$"
)
FOLDED_NEGATION = re.compile(normalize(NEGATION.pattern))
FOLDED = [(label, pattern, folded[0] if folded else normalize(pattern)) for label, pattern, *folded in RED_FLAGS]


def red_flags(question):
    """Dấu hiệu cần đi khám ngay có trong câu hỏi (bỏ qua câu phủ định "không khó thở")."""
    value, accented = _accent_aware(question)
    value = re.sub(r"\s+", " ", value).strip()
    negation = NEGATION if accented else FOLDED_NEGATION
    found = []
    for label, pattern, folded in FOLDED:
        for match in re.finditer(pattern if accented else folded, value):
            if not negation.search(value[:match.start()]):
                found.append(label)
                break
    return found


def urgent_notice(flags):
    if not flags:
        return None
    if flags == ["ý nghĩ tự làm hại bản thân"]:
        return {"title": "Bạn không phải một mình", "self_harm": True,
                "message": "Nếu bạn đang nghĩ tới việc tự làm hại bản thân, hãy gọi 115 hoặc tới cơ sở y tế gần nhất "
                           "ngay, và nói với một người bạn tin tưởng để họ ở bên bạn.",
                "flags": flags}
    return {"title": "Cần đi khám ngay", "self_harm": False,
            "message": "Câu hỏi có dấu hiệu cần được nhân viên y tế đánh giá sớm: " + ", ".join(flags)
                       + ". Hãy gọi 115 hoặc tới cơ sở y tế gần nhất, đừng chờ tra cứu thêm.",
            "flags": flags}
