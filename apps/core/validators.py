"""Upload validation: checks extension, size AND actual file content (magic bytes)."""

import os
import uuid

from PIL import Image, UnidentifiedImageError

ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".jfif"}
ALLOWED_DOCUMENT_EXTENSIONS = {
    ".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx",
    ".txt", ".csv", ".jpg", ".jpeg", ".png",
}
MAX_IMAGE_SIZE_MB = 5
MAX_DOCUMENT_SIZE_MB = 10

_PIL_FORMATS = {"JPEG", "PNG", "WEBP", "GIF"}
_ZIP = b"PK\x03\x04"                       # docx / xlsx / pptx
_OLE = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"  # legacy doc / xls / ppt
_SIGNATURES = {
    ".pdf": (b"%PDF-",),
    ".docx": (_ZIP,), ".xlsx": (_ZIP,), ".pptx": (_ZIP,),
    ".doc": (_OLE,), ".xls": (_OLE,), ".ppt": (_OLE,),
    ".png": (b"\x89PNG\r\n\x1a\n",),
    ".jpg": (b"\xff\xd8\xff",), ".jpeg": (b"\xff\xd8\xff",),
}
_HTML_MARKERS = (b"<script", b"<html", b"<!doctype html", b"<svg", b"<iframe", b"javascript:")


def _head(uploaded_file, size=8192):
    uploaded_file.seek(0)
    data = uploaded_file.read(size)
    uploaded_file.seek(0)
    return data


def _is_real_image(uploaded_file):
    try:
        uploaded_file.seek(0)
        with Image.open(uploaded_file, formats=sorted(_PIL_FORMATS)) as img:
            fmt = img.format
            img.verify()
        return fmt in _PIL_FORMATS
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError):
        return False
    finally:
        uploaded_file.seek(0)


def _is_plain_text(data):
    if b"\x00" in data:
        return False
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        try:
            text = data.decode("latin-1")
        except UnicodeDecodeError:
            return False
    lowered = text.lower().encode()
    return not any(marker in lowered for marker in _HTML_MARKERS)


def validate_image_file(uploaded_file):
    """Validates image extension, size (5 MB) and that the bytes decode as a real image."""
    if not uploaded_file:
        return True, None
    ext = os.path.splitext(uploaded_file.name)[1].lower()
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        allowed = ", ".join(sorted(ALLOWED_IMAGE_EXTENSIONS))
        return False, f"Unsupported image format ({ext}). Allowed formats: {allowed}."
    if uploaded_file.size > MAX_IMAGE_SIZE_MB * 1024 * 1024:
        return False, f"Image file is too large. Maximum allowed size is {MAX_IMAGE_SIZE_MB} MB."
    if not _is_real_image(uploaded_file):
        return False, "This file is not a valid image. Please upload a real JPG, PNG, WEBP or GIF."
    return True, None


def validate_document_file(uploaded_file):
    """Validates document extension, size (10 MB) and that content matches the extension."""
    if not uploaded_file:
        return False, "No file selected."
    ext = os.path.splitext(uploaded_file.name)[1].lower()
    if ext not in ALLOWED_DOCUMENT_EXTENSIONS:
        allowed = ", ".join(sorted(ALLOWED_DOCUMENT_EXTENSIONS))
        return False, f"Unsupported or unsafe file type ({ext}). Allowed types: {allowed}."
    if uploaded_file.size > MAX_DOCUMENT_SIZE_MB * 1024 * 1024:
        return False, f"File exceeds the {MAX_DOCUMENT_SIZE_MB} MB upload limit."
    head = _head(uploaded_file)
    if ext in (".txt", ".csv"):
        ok = _is_plain_text(head)
    elif ext in (".jpg", ".jpeg", ".png"):
        ok = head.startswith(_SIGNATURES[ext]) and _is_real_image(uploaded_file)
    else:
        ok = head.startswith(_SIGNATURES[ext])
    if not ok:
        return False, f"The file content does not match its {ext} extension."
    return True, None


def _uuid_name(folder, filename):
    ext = os.path.splitext(filename)[1].lower()[:10]
    return f"{folder}/{uuid.uuid4().hex}{ext}"


def org_document_upload_to(instance, filename):
    return _uuid_name("org_documents", filename)


def org_logo_upload_to(instance, filename):
    return _uuid_name("org_logos", filename)


def profile_image_upload_to(instance, filename):
    return _uuid_name("profile", filename)


def receipt_upload_to(instance, filename):
    return _uuid_name("receipts", filename)
