from orgflow_config.forms import BaseModelForm

from .models import Document


class DocumentUploadForm(BaseModelForm):
    class Meta:
        model = Document
        fields = ["title", "category", "is_public", "file"]
