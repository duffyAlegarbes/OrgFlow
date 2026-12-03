import os

ALLOWED_IMAGE_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.webp', '.gif', '.jfif'}
ALLOWED_DOCUMENT_EXTENSIONS = {
    '.pdf', '.doc', '.docx', '.xls', '.xlsx', '.ppt', '.pptx',
    '.txt', '.csv', '.jpg', '.jpeg', '.png'
}

MAX_IMAGE_SIZE_MB = 5
MAX_DOCUMENT_SIZE_MB = 10


def validate_image_file(uploaded_file):
    """Validates image extension and max size (5 MB)."""
    if not uploaded_file:
        return True, None

    ext = os.path.splitext(uploaded_file.name)[1].lower()
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        allowed = ', '.join(sorted(ALLOWED_IMAGE_EXTENSIONS))
        return False, f"Unsupported image format ({ext}). Allowed formats: {allowed}."

    if uploaded_file.size > MAX_IMAGE_SIZE_MB * 1024 * 1024:
        return False, f"Image file is too large. Maximum allowed size is {MAX_IMAGE_SIZE_MB} MB."

    return True, None


def validate_document_file(uploaded_file):
    """Validates document extension and max size (10 MB)."""
    if not uploaded_file:
        return False, "No file selected."

    ext = os.path.splitext(uploaded_file.name)[1].lower()
    if ext not in ALLOWED_DOCUMENT_EXTENSIONS:
        allowed = ', '.join(sorted(ALLOWED_DOCUMENT_EXTENSIONS))
        return False, f"Unsupported or unsafe file type ({ext}). Allowed types: {allowed}."

    if uploaded_file.size > MAX_DOCUMENT_SIZE_MB * 1024 * 1024:
        return False, f"File exceeds the {MAX_DOCUMENT_SIZE_MB} MB upload limit."

    return True, None