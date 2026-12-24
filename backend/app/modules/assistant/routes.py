"""Knowledge HTTP endpoints."""

import re
from fastapi import APIRouter, Depends, Request, HTTPException, File, Form, UploadFile
from app.modules.library.identifiers import find_record
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.database.connection import get_db, Disease, DiseaseSymptom, MedicalDocument, Symptom
from app.database.models import DocumentVersion
from app.core.security import rate_limit
from app.modules.library.documents import document_checksums, serialize_document
import unicodedata
from app.modules.assistant.knowledge import extract_symptoms, retrieve, has_accents
from app.core.schemas import QuestionInput, ChatInput
from app.modules.library.catalog import normalize
from app.modules.assistant.chat import generate_answer
from app.modules.assistant.coverage import missing_disease
from app.modules.assistant.external import external_answer
from app.modules.assistant.intents import SECTION_LABELS, compose, detect_intent, red_flags, section_answer, urgent_notice
from app.data.article_guides import GUIDES
from app.modules.library.specialties import supports_photo

router = APIRouter()
AMBIGUOUS_AKA = {"mụn", "lác"}


def conversational_message(text):
    value = normalize(text).strip(" .,!?:;☺😊")
    return bool(re.fullmatch(
        r"(?:hi+|(?:hi){2,}|hello|hey|alo|xin chao|chao(?: ban)?|cam on(?: ban)?|"
        r"thanks?|thank you|ok(?:ay)?|tam biet|bye|haha|hihi|ban la ai|ban lam duoc gi)", value
    ))


def followup_message(text):
    value = normalize(text)
    return bool(re.search(
        r"\b(?:benh do|benh nay|no co|dieu do|ket qua anh|anh nay|co lay|phong ngua|"
        r"trieu chung|nguyen nhan|can luu y|tom tat lai|noi ro hon|giai thich ro hon|"
        r"toi can biet them|cho vi du|thi sao|the con|cham soc|dieu tri|xu tri|di kham|"
        r"de nham)\b", value
    ))


@router.post("/api/v1/chat")
def chat_question(body: ChatInput, request: Request, db: Session = Depends(get_db)):
    rate_limit(request, "chat", 10)
    result = answer_chat(body, request, db)
    # Dấu hiệu nguy hiểm được báo trước mọi nội dung khác, kể cả khi câu trả lời đến từ web.
    urgent = urgent_notice(red_flags(body.question))
    if urgent:
        result["urgent"] = urgent
        if urgent["self_harm"] or not (result.get("passages") or result.get("answer")
                                       or result.get("external_sources")):
            result["reply"] = ("Tình huống này cần được người có chuyên môn hỗ trợ trực tiếp, "
                               "thư viện không thay thế được việc đó. Hãy làm theo hướng dẫn ở khung phía trên.")
    return result


def answer_chat(body, request, db):
    history = [m.model_dump() for m in body.history]
    result = {"status": "general", "passages": [], "message": "Trò chuyện cùng trợ lý AI."}
    social = conversational_message(body.question)
    image_context = body.image_context.model_dump() if body.image_context and not social else None
    if not social:
        from sqlalchemy.orm import load_only
        published = list(db.scalars(select(Disease).options(
            load_only(Disease.id, Disease.name, Disease.english_name)
        ).where(Disease.published == True)))

        def named_topics(value):
            # Gõ có dấu thì so có dấu (nấm da ≠ nám da); gõ không dấu thì so không dấu.
            accented = has_accents(value)
            fold = (lambda text: unicodedata.normalize("NFC", text).lower()) if accented else normalize
            value = fold(value)
            # Tên gọi khác ("zona", "giời leo", "gút"). Tên ngắn chỉ so khi gõ có dấu (không dấu
            # "nam", "cum" dễ trùng từ thường); "mụn", "lác" có nhiều nghĩa nên bỏ qua.
            return [t.id for t in published if any(
                re.search(r"(?<!\w)" + re.escape(fold(name)) + r"(?!\w)", value)
                for name in [t.name, t.english_name] if len(name) > 2
            ) or any(
                re.search(r"(?<!\w)" + re.escape(fold(name)) + r"(?!\w)", value)
                for name in (GUIDES.get(t.english_name) or {}).get("aka", [])
                if name not in AMBIGUOUS_AKA and (len(name) > 3 or accented)
            )]

        current = named_topics(body.question)
        prior = []
        if followup_message(body.question):
            for turn in reversed(body.history):
                if turn.role == "user":
                    prior = named_topics(turn.content)
                    if prior:
                        break
        image_topics = []
        if body.image_context and followup_message(body.question):
            for value in body.image_context.disease_ids:
                topic = find_record(db, Disease, value)
                if topic and topic.published and supports_photo(topic):
                    image_topics.append(topic.id)
        focus = current or image_topics or prior
        if body.image_context and followup_message(body.question) and not current and not image_topics and not body.allow_external_ai:
            return {"status": "insufficient_evidence", "passages": [],
                    "method": "image-context-unavailable",
                    "message": "Kết quả ảnh chưa có chủ đề bệnh lý được xác nhận trong thư viện.",
                    "reply": "Ảnh này chưa có kết quả đủ cơ sở để giải thích theo một bệnh cụ thể. Bạn có thể mô tả điều đang lo lắng; tôi sẽ giúp tìm hiểu thêm và gợi ý khi nào nên đi khám."}
        # Mọi câu không phải lời chào đều được tra trong thư viện; knowledge.retrieve có
        # điều kiện chấp nhận chặt nên câu ngoài phạm vi không nhận đoạn trích lạc đề.
        # ChatInput đã kiểm tra câu hỏi; tin ngắn như "ho" vẫn hợp lệ nên không áp mức tối thiểu 3 ký tự.
        names = [t.name for t in published if t.id in focus]
        query = " ".join(names + [body.question])[:300]
        evidence = retrieve_answer(QuestionInput.model_construct(question=query), request, db,
                                   focus_ids=focus, allow_personal=True)
        result.update(passages=evidence["passages"])
        if evidence["passages"]:
            result.update(status="supported", message="Có bài viết tham khảo trong thư viện.")
        intent = detect_intent(body.question) if focus else None
        if intent:
            section = intent_answer(db, focus, intent, result["passages"], body.question)
            if section:
                result.update(status="supported", answer=section["answer"], reply=section["reply"],
                              method="intent-section-v1",
                              message="Trả lời từ phần tương ứng của bài trong thư viện.")
                return result
    result["reply"] = generate_answer(body.question, result["passages"], history, image_context)
    if not social and evidence.get("missing_disease"):
        result["reply"] = ("Thư viện Derma chưa có bài về bệnh bạn hỏi, nên tôi không trích bài của bệnh khác để tránh "
                           "nhầm lẫn. Bạn có thể xem trang của Bộ Y tế, WHO hoặc hỏi bác sĩ.")
    result["method"] = "bm25-extractive-v1"
    if not social and not result["passages"]:
        result.update(status="insufficient_evidence", message="Chưa tìm thấy tài liệu phù hợp trong thư viện.")
        if body.allow_external_ai:
            try:
                rate_limit(request, 'chat-gemini', 5)
                return external_answer(body.question, history, image_context)
            except HTTPException as error:
                result['fallback'] = {'status': 'unavailable', 'message': str(error.detail)}
    return result


def intent_answer(db, focus, intent, passages, question):
    """Trả đúng phần bài cho loại câu hỏi (có lây không, kiêng gì…), ưu tiên bệnh có đoạn trích."""
    ranked = [p["disease_id"] for p in passages if p["disease_id"] in focus] + list(focus)
    disease = next((d for d in (db.get(Disease, i) for i in dict.fromkeys(ranked)) if d and d.published), None)
    if disease is None:
        return None
    symptom_names = db.scalars(select(Symptom.name).join(DiseaseSymptom, DiseaseSymptom.symptom_id == Symptom.id)
                               .where(DiseaseSymptom.disease_id == disease.id)).all()
    confused = [name for name, _ in (GUIDES.get(disease.english_name) or {}).get("confused", [])]
    names = dict(db.execute(select(Disease.english_name, Disease.name).where(
        Disease.english_name.in_(confused or [""]), Disease.published == True,
        Disease.review_status != "icd_classification")).all())
    part = section_answer(disease, intent, symptom_names, names)
    if intent == "confused":
        pair = compare_pair(db, disease, focus)
        if pair:
            part = pair
    return {"reply": compose(disease, intent, part, question),
            "answer": {"disease_id": disease.id, "slug": disease.slug, "name": disease.name,
                       "intent": intent, "label": SECTION_LABELS[part["section"]], "section": part["section"],
                       "found": bool(part["text"])}}


def compare_pair(db, disease, focus):
    """Hỏi "A khác gì B": lấy cách phân biệt giữa đúng hai bệnh đó từ phần "Dễ nhầm với"."""
    from app.modules.images.image_catalog import without_name

    others = [d for d in (db.get(Disease, i) for i in focus if i != disease.id) if d and d.published]
    for other in others:
        lines = []
        for first, second in [(disease, other), (other, disease)]:
            for name, hint in (GUIDES.get(first.english_name) or {}).get("confused", []):
                if name == second.english_name:
                    lines.append(f"- **{second.name}** (so với {first.name}): {without_name(hint, second.name)}")
        title = f"{disease.name} và {other.name} khác nhau thế nào"
        if lines:
            return {"text": "\n".join(lines), "section": "confused", "title": title}
        return {"text": "", "section": "confused", "title": title,
                "missing": f"Thư viện chưa có so sánh trực tiếp giữa {disease.name} và {other.name}. "
                           "Bạn có thể đọc hai bài để đối chiếu dấu hiệu, hoặc hỏi bác sĩ."}
    return None


@router.post("/api/v1/chat/image")
def chat_image(
    request: Request,
    file: UploadFile = File(...),
    question: str = Form("Hãy mô tả ảnh này và những điểm cần lưu ý.", max_length=4000),
    allow_external_ai: bool = Form(False),
    db: Session = Depends(get_db),
):
    """Reuse image validation/inference; never save attachments or assign diagnostic labels."""
    from app.modules.images.routes import analyze_image
    rate_limit(request, "chat", 10)
    question = question.strip() or "Hãy mô tả ảnh này và những điểm cần lưu ý."
    result = analyze_image(request=request, file=file, image_type="clinical", crop=None,
                           analysis_mode="ai", save_image=False, observations=None,
                           allow_external_ai=allow_external_ai, question=question, db=db)
    external = result.get("external_result") or {}
    # Khung chat chỉ hiện chữ: phải kể đủ ba nhóm gợi ý và lời khuyên đi khám ngay trong câu trả lời.
    names = [g["name"] for g in result.get("top_groups") or []]
    local = "\n".join([result["message"], *("- " + name for name in names)])
    observation = external.get("reply") or result.get("observations") or local
    if advice := result.get("see_doctor"):
        observation = f"**{advice['title']}.** {advice['message']}\n\n{observation}"
    ids = list(dict.fromkeys(str(item['disease_id']) for item in
                            [*(result.get('candidates') or []), *(result.get('related_articles') or [])]))[:3]
    context = {"observations": str(result.get('observations') or '; '.join(names) or (result.get('group') or {}).get('name') or '')[:2000],
               "explanation": observation[:3000], "disease_ids": ids,
               "external": bool(external)}
    passages = []
    reply = observation
    if ids and not external:
        answer = chat_question(ChatInput(question=question, image_context=context, allow_external_ai=False), request, db)
        passages = answer['passages']
        if passages:
            reply = observation + '\n\n' + answer['reply']
    if external.get('source_reply'):
        reply += '\n\n' + external['source_reply']
    if result.get('fallback', {}).get('status') == 'unavailable':
        reply += '\n\nHiện chưa thể hoàn tất phân tích bổ sung. Bạn có thể thử lại sau.'
    return {"status": "supported" if passages else "insufficient_evidence", "method": "image-chat-v1",
            "reply": reply, "message": "Thông tin tham khảo từ ảnh, chưa xác nhận chẩn đoán.",
            "passages": passages, "image_context": context, "stored": False,
            "external_sources": external.get('external_sources', []),
            "search_suggestions_html": external.get('search_suggestions_html', '')}


@router.post("/api/v1/nlp/parse")
def parse_question(body: QuestionInput, request: Request, db: Session = Depends(get_db)):
    rate_limit(request, "nlp", 30)
    parsed = extract_symptoms(body.question)
    for symptom in parsed["symptoms"]:
        row = find_record(db, Symptom, symptom["id"])
        symptom["id"] = row.id if row else symptom["id"]
    return parsed


@router.post("/api/v1/answers")
def answer_question(body: QuestionInput, request: Request, db: Session = Depends(get_db)):
    return retrieve_answer(body, request, db)


def retrieve_answer(body, request, db, *, focus_ids=None, allow_personal=False):
    rate_limit(request, "answers", 30)
    normalized = normalize(body.question)
    sensitive_intent = re.search(
        r"\b(?:chan doan|ke don|lieu dung|uong thuoc gi|toi bi benh gi|toi mac benh gi|toi co bi|toi co phai|dieu tri cho toi)\b|\b(?:toi|em)\b.*\b(?:co phai|benh gi|mac benh)\b",
        normalized,
    )
    if sensitive_intent and not allow_personal:
        return {
            "status": "out_of_scope",
            "method": "bm25-extractive-v1",
            "passages": [],
            "message": "Câu hỏi yêu cầu kết luận hoặc điều trị cá nhân nằm ngoài phạm vi thư viện. Bạn có thể hỏi thông tin tổng quan về một chủ đề.",
        }
    # Hỏi về bệnh chưa có bài thì không trích bài khác chỉ vì trùng vài từ hoặc một dấu hiệu.
    if not focus_ids and missing_disease(body.question, db):
        return {
            "status": "insufficient_evidence",
            "method": "bm25-extractive-v1",
            "passages": [],
            "message": "Thư viện chưa có bài về bệnh này.",
            "missing_disease": True,
        }
    query = (
        select(MedicalDocument, DocumentVersion, Disease)
        .join(Disease, Disease.id == MedicalDocument.disease_id)
        .join(DocumentVersion, (DocumentVersion.document_id == MedicalDocument.id)
              & (DocumentVersion.version == MedicalDocument.version))
        .where(MedicalDocument.published == True, Disease.published == True)
    )
    if focus_ids:
        query = query.where(Disease.id.in_(focus_ids))
    docs = db.execute(query).all()
    eligible = select(MedicalDocument.disease_id).where(
        MedicalDocument.published == True, MedicalDocument.disease_id.in_(
            select(Disease.id).where(Disease.published == True)
        )
    )
    if focus_ids:
        eligible = eligible.where(MedicalDocument.disease_id.in_(focus_ids))
    symptoms_by_disease = {}
    for disease_id, slug in db.execute(
        select(DiseaseSymptom.disease_id, Symptom.slug)
        .join(Symptom, Symptom.id == DiseaseSymptom.symptom_id)
        .where(DiseaseSymptom.disease_id.in_(eligible))
    ):
        symptoms_by_disease.setdefault(disease_id, []).append(slug)
    corpus = []
    for doc, version, disease in docs:
        corpus.append(
            {
                "document_id": doc.id,
                "document_version": doc.version,
                "title": doc.title,
                "content": version.content,
                "checksum": version.checksum,
                "publisher": doc.publisher,
                "source_url": doc.source_url,
                "usage_note": doc.usage_note,
                "disease_id": doc.disease_id,
                "disease_name": disease.name,
                "english_name": disease.english_name,
                "aliases": disease.aliases or [],
                "symptom_ids": symptoms_by_disease.get(disease.id, []),
            }
        )
    found = retrieve(body.question, corpus)
    passages = [{k: v for k, v in entry.items() if k not in {"symptom_ids", "aliases", "english_name"}}
                for entry in found]
    return {
        "status": "supported" if passages else "insufficient_evidence",
        "method": "bm25-extractive-v1",
        "message": (
            "Các đoạn tham khảo liên quan, giữ nguyên từ kho nội dung; chưa thẩm định lâm sàng."
            if passages
            else "Kho tài liệu hiện chưa có đủ nội dung liên quan. Thử câu hỏi về một chủ đề trong thư viện."
        ),
        "passages": passages,
    }


@router.get("/api/v1/documents")
def public_documents(db: Session = Depends(get_db)):
    docs = db.scalars(
        select(MedicalDocument)
        .join(Disease)
        .where(MedicalDocument.published == True, Disease.published == True)
        .order_by(MedicalDocument.title)
    )
    docs = docs.all()
    checksums = document_checksums(db, docs)
    return [serialize_document(doc, db, checksums=checksums) for doc in docs]
