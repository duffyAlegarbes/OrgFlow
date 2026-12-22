import mimetypes
import os

from django.http import FileResponse, Http404

INLINE_EXTENSIONS = (".pdf", ".png", ".jpg", ".jpeg")


def private_file_response(field_file, title, *, inline=False):
    """Stream an uploaded file with safe headers. Callers must check access first."""
    try:
        handle = field_file.open("rb")
    except (FileNotFoundError, ValueError):
        raise Http404("File missing from storage")
    ext = os.path.splitext(field_file.name)[1].lower()
    filename = f"{title}{ext}".replace('"', "")
    content_type = mimetypes.guess_type(filename)[0] or "application/octet-stream"
    response = FileResponse(handle, as_attachment=not (inline and ext in INLINE_EXTENSIONS), filename=filename, content_type=content_type)
    response["X-Content-Type-Options"] = "nosniff"
    response["Content-Security-Policy"] = "default-src 'none'; sandbox"
    response["Cache-Control"] = "private, no-store"
    return response
