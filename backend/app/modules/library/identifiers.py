"""Resolve numeric IDs and retained legacy slugs without unsafe SQL coercions."""

from sqlalchemy import select, cast
from app.database.models import Disease, Text


def find_record(db, model, value):
    if value is None:
        return None
    text = str(value)
    if text.isascii() and text.isdecimal():
        digits = text.lstrip('0') or '0'
        number = int(digits) if len(digits) <= 10 else 0
        record = db.get(model, number) if 0 < number <= 2147483647 else None
        if record is not None or model is not Disease:
            return record
        if len(text) > 80:
            return None
        return db.scalar(select(Disease).where(cast(Disease.aliases,Text).contains('"merged-id:'+text+'"',autoescape=True)))
    field = getattr(model, "slug", None)
    if field is None:
        field = getattr(model, "legacy_id", None)
    if field is None:
        field = getattr(model, "file_uuid", None)
    record = db.scalar(select(model).where(field == text)) if field is not None else None
    if record is None and model is Disease:
        return db.scalar(select(Disease).where(cast(Disease.aliases,Text).contains('"merged-slug:'+text+'"',autoescape=True)))
    return record


def display_code(prefix, value):
    return f"{prefix}{value:06d}"
