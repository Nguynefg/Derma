"""Source-grounded retrieval and conservative Vietnamese term parsing.

This is a lexical BM25 baseline and extractive answers, not a generative LLM.
No internet fetch is performed and document text is never executed.
"""

import math
import re
import unicodedata
from collections import Counter


def normalize(text):
    text = text.lower().replace("đ", "d")
    return "".join(c for c in unicodedata.normalize("NFD", text) if unicodedata.category(c) != "Mn")


ALIASES = {
    "nail-change": ["móng đổi màu", "móng dày", "móng giòn"],
    "swelling": ["sưng da", "da sưng"],
    "pus": ["chảy mủ", "rỉ mủ"],
    "dark-patches": ["mảng da sẫm màu", "da sẫm màu"],
    "excessive-sweat": ["ra mồ hôi nhiều", "đổ mồ hôi nhiều"],
    "mole-change": ["nốt ruồi thay đổi", "nốt ruồi đổi màu", "nốt ruồi lớn lên"],
    "sores": ["vết loét", "trợt da"],
    "blisters": ["mụn nước", "bọng nước"],
    "pain": ["đau da"],
    "crust": ["vảy tiết", "đóng vảy tiết"],
    "rough": ["sần ráp", "da sần"],
    "wheals": ["sẩn phù", "mảng nổi"],
    "itch": ["ngứa", "ngứa ngáy"],
    "redness": ["đỏ da", "da đỏ", "đỏ mặt"],
    "scale": ["bong vảy", "tróc vảy", "tróc da", "bong da"],
    "bumps": ["mụn", "nổi sẩn"],
    "dry": ["da khô", "khô da", "nứt da"],
    "burning": ["nóng rát", "rát da"],
    "white-patches": ["mảng trắng", "mất màu da", "mất sắc tố"],
    "hair-loss": ["rụng tóc", "rụng tóc từng mảng"],
}
NAMES = {
    "nail-change": "Móng đổi màu / dày / giòn",
    "swelling": "Sưng da",
    "pus": "Chảy mủ",
    "dark-patches": "Mảng da sẫm màu",
    "excessive-sweat": "Ra mồ hôi nhiều",
    "mole-change": "Nốt ruồi thay đổi",
    "sores": "Vết loét / trợt da",
    "blisters": "Mụn nước",
    "pain": "Đau da",
    "crust": "Đóng vảy tiết",
    "rough": "Da sần ráp",
    "wheals": "Sẩn phù / mảng nổi",
    "itch": "Ngứa",
    "redness": "Đỏ da",
    "scale": "Bong vảy",
    "bumps": "Sẩn / mụn",
    "dry": "Da khô, nứt",
    "burning": "Nóng rát",
    "white-patches": "Mảng da mất màu",
    "hair-loss": "Rụng tóc từng mảng",
}


from app.data.library_dermnet import SYMPTOMS as NEW_SYMPTOMS

NAMES.update(NEW_SYMPTOMS)
from app.data.library_general import SYMPTOMS as GENERAL_SYMPTOMS

NAMES.update(GENERAL_SYMPTOMS)
ALIASES.update({code: [name.lower()] for code, name in GENERAL_SYMPTOMS.items()})
ALIASES.update(
    {
        "heartburn": ["ợ nóng", "trào ngược"],
        "nausea": ["buồn nôn", "nôn"],
        "palpitations": ["hồi hộp", "tim đập nhanh"],
        "numbness": ["tê", "giảm cảm giác"],
        "nasal-blockage": ["nghẹt mũi", "chảy mũi"],
        "weight-loss": ["sụt cân", "sụt cân không chủ ý"],
    }
)
ALIASES.update({code: [name.lower()] for code, name in NEW_SYMPTOMS.items()})
ALIASES.update(
    {
        "comedones": ["mụn đầu đen", "mụn đầu trắng"],
        "nodules": ["cục dưới da", "nốt dưới da"],
        "purple-spots": ["chấm tím đỏ", "mảng tím đỏ", "ban xuất huyết"],
        "bleeding": ["tổn thương chảy máu", "dễ chảy máu"],
        "thick-skin": ["da dày", "lichen hóa"],
        "diffuse-hair-loss": ["tóc thưa", "rụng tóc lan tỏa"],
        "broken-hair": ["tóc gãy", "tóc gãy sát da đầu"],
        "nail-pitting": ["móng có chấm lõm", "móng lõm"],
        "nail-separation": ["móng tách", "móng tách khỏi nền móng"],
        "skin-hardening": ["da cứng", "da căng cứng"],
    }
)


def extract_symptoms(text):
    original = unicodedata.normalize("NFC", text).lower()
    normalized = normalize(original)
    # Clause boundaries avoid spreading a negation into a following positive clause.
    clauses = re.split(r"[,;.!?\n]|\b(?:nhưng|nhung|tuy nhiên|tuy nhien|còn|con|và|va)\b", original)
    matches = []
    third_person = bool(
        re.search(r"\b(?:con toi|me toi|bo toi|ban toi|nguoi khac|em be)\b", normalized)
    )
    for symptom_id, aliases in ALIASES.items():
        mentions = []
        for clause in clauses:
            normalized_clause = normalize(clause)
            for alias in sorted(aliases, key=len, reverse=True):
                term = normalize(alias)
                for m in re.finditer(r"(?<!\w)" + re.escape(term) + r"(?!\w)", normalized_clause):
                    raw_match = clause[m.start() : m.end()]
                    # Preserve accented distinctions: "ngựa" must not become "ngứa".
                    # Unaccented input is accepted only as a suggestion to confirm.
                    if normalize(raw_match) != raw_match and raw_match != alias.lower():
                        continue
                    preceding = normalized_clause[: m.start()]
                    # Uncertainty overrides direct negation ("không biết có ngứa không").
                    if re.search(
                        r"\b(?:khong biet|chua ro|co the|khong chac|lieu|neu)\b", normalized_clause
                    ):
                        presence = "unknown"
                    elif re.search(r"\b(?:khong|chua|het)\b(?:\s+\w+){0,3}\s*$", preceding):
                        presence = "absent"
                    else:
                        presence = "present"
                    mentions.append(presence)
        if mentions:
            distinct = set(mentions)
            presence = mentions[0] if len(distinct) == 1 else "unknown"
            if third_person:
                presence = "unknown"
            matches.append(
                {
                    "id": symptom_id,
                    "name": NAMES[symptom_id],
                    "presence": presence,
                    "requires_confirmation": True,
                }
            )
    return {
        "symptoms": matches,
        "third_person": third_person,
        "notice": "Đây là nhận diện thuật ngữ bằng quy tắc. Hãy xác nhận từng dấu hiệu trước khi tra cứu.",
    }


STOPWORDS = set(
    "toi ban la va cua co bi mot nhung gi thi khi cho ve voi duoc hay nhu nao khong xin vui long".split()
)
# Từ chung trong câu hỏi tiếng Việt: không dùng làm bằng chứng chủ đề.
# Không đưa vào đây các âm tiết dễ trùng thuật ngữ sau khi bỏ dấu (dau = đau, do = đỏ).
GENERIC = set(
    "benh the sao cach lam phai nen can hiem gap thuong cac nhieu it rat qua ai "
    "ra sao gioi thieu thong tin biet muon hoi giup minh em anh chi a oi a "
    "what is are the of and or a an to in on for how does do".split()
)


def tokens(text):
    return [t for t in re.findall(r"[a-z0-9]+", normalize(text)) if t not in STOPWORDS]


def topic_tokens(text):
    return [t for t in tokens(text) if t not in GENERIC]


def accented_words(text):
    """Giữ dấu để phân biệt nấm/nám, mụn/mũn khi người dùng gõ có dấu."""
    words = re.findall(r"\w+", unicodedata.normalize("NFC", text).lower().replace("_", " "))
    return [w for w in words if normalize(w) not in STOPWORDS | GENERIC]


def has_accents(text):
    return normalize(text) != unicodedata.normalize("NFC", text).lower()


def name_variants(entry, accented):
    """Tên tiếng Việt, tiếng Anh, bí danh và tiêu đề tài liệu (bỏ tên nhà xuất bản).

    accented=True: chỉ so tên có dấu (bí danh không dấu bị bỏ qua để tránh nấm ~ nám).
    """
    values = [entry.get("disease_name", ""), entry.get("english_name", ""),
              re.split(r"\s[—-]\s", entry.get("title", ""))[0]]
    if not accented:
        for alias in entry.get("aliases") or []:
            if isinstance(alias, str) and (":" not in alias or alias.startswith("vi:")):
                values.append(alias.removeprefix("vi:"))
    # "Nấm da (hắc lào)" cũng được gọi đơn giản là "Nấm da".
    values += [value.split("(")[0] for value in values if "(" in value]
    variants = []
    for value in values:
        words = accented_words(value) if accented else topic_tokens(value)
        if words and words not in variants:
            variants.append(words)
    return variants


def contains_phrase(words, phrase):
    size = len(phrase)
    return any(words[i:i + size] == phrase for i in range(len(words) - size + 1))


def retrieve(question, entries, top_k=3):
    """BM25 trên tên bệnh + nội dung, kèm điều kiện chấp nhận chặt để tránh trích đoạn lạc đề.

    Một tài liệu chỉ được trả về khi có ít nhất một bằng chứng chủ đề:
    - câu hỏi nêu đúng một tên/bí danh của bệnh, hoặc từ khóa của câu hỏi là một phần tên bệnh;
    - một dấu hiệu đang có trong câu hỏi thuộc bệnh đó;
    - hoặc nội dung chứa phần lớn (>= 75%, tối thiểu 2) từ khóa chủ đề của câu hỏi.
    """
    parsed = extract_symptoms(question)
    focus = list(dict.fromkeys(topic_tokens(question)))
    query_tokens = list(focus)
    for symptom in parsed["symptoms"]:
        if symptom["presence"] == "present":
            query_tokens.extend(tokens(symptom["name"]))
    query_tokens = list(dict.fromkeys(query_tokens))
    if not query_tokens or not entries:
        return []
    accented = has_accents(question)
    question_words = accented_words(question) if accented else topic_tokens(question)
    focus_words = list(dict.fromkeys(question_words))
    names = [name_variants(e, accented) for e in entries]
    plain_names = [name_variants(e, False) for e in entries]
    content = [Counter(tokens(e["title"] + " " + e["content"])) for e in entries]
    corpus = [
        content[i] + Counter(t for v in plain_names[i] for t in v) for i in range(len(entries))
    ]
    vocabulary = {t for document in corpus for t in document}
    # Từ chủ đề không xuất hiện ở bất kỳ tài liệu nào (vd. "zzz", "khôn") cho thấy câu hỏi
    # nói về chủ đề ngoài thư viện; khi đó bỏ khớp lỏng theo nội dung.
    unknown_topic = any(t not in vocabulary for t in focus)
    length = [sum(c.values()) for c in corpus]
    average_length = sum(length) / max(1, len(length)) or 1
    frequency = Counter(t for document in corpus for t in document)
    scored = []
    for index, document in enumerate(corpus):
        score, overlap = 0.0, []
        for token in query_tokens:
            tf = document.get(token, 0)
            if not tf:
                continue
            overlap.append(token)
            idf = math.log(1 + (len(corpus) - frequency[token] + 0.5) / (frequency[token] + 0.5))
            score += idf * tf * 2.2 / (tf + 1.2 * (0.25 + 0.75 * length[index] / average_length))
        if not score:
            continue
        # Câu hỏi nêu đủ một tên bệnh ("Cúm là gì", "bệnh vảy nến điều trị thế nào").
        named = any(contains_phrase(question_words, variant) for variant in names[index])
        # Từ khóa ngắn là một phần tên bệnh ("chàm" -> "Chàm đồng tiền", "zona" -> "Zona thần kinh").
        partial = bool(focus_words) and len(focus_words) <= 2 and any(
            contains_phrase(variant, focus_words) for variant in names[index]
        )
        symptom_match = any(
            s["presence"] == "present" and s["id"] in entries[index]["symptom_ids"]
            for s in parsed["symptoms"]
        )
        # Độ phủ chỉ tính trên nội dung tài liệu; tên bệnh đã bỏ dấu không được cộng vào
        # (tránh "nấm da" khớp "nám da").
        covered = len({t for t in focus if t in content[index]})
        content_match = covered >= 2 and covered >= 0.75 * len(focus)
        if unknown_topic:
            content_match = False  # khớp tên bệnh và dấu hiệu vẫn được giữ
        if not (named or partial or symptom_match or content_match):
            continue
        rank = 2 if named else 1 if (partial or symptom_match) else 0
        # Tên càng ngắn so với từ khóa càng sát nghĩa ("chàm" gần "Chàm đồng tiền" hơn).
        closeness = max((len(focus_words) / len(v) for v in names[index]
                         if contains_phrase(v, focus_words)), default=0) if partial else 0
        scored.append({**entries[index], "score": round(score, 4), "rank": rank,
                       "closeness": closeness,
                       "matched_terms": sorted(set(overlap))})
    scored.sort(key=lambda e: (-e["rank"], -e["closeness"], -e["score"], e["document_id"]))
    return [{k: v for k, v in e.items() if k not in {"rank", "closeness"}} for e in scored[:top_k]]
