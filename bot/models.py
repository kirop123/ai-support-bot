import uuid
from django.db import models


class KnowledgeBase(models.Model):
    """A knowledge base document uploaded by the business owner."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    title = models.CharField(max_length=255)
    file = models.FileField(upload_to="knowledge_base/", blank=True, null=True)
    raw_text = models.TextField(
        blank=True,
        help_text="Paste FAQ or knowledge base text directly (alternative to file upload)",
    )
    source_type = models.CharField(
        max_length=20,
        choices=[("pdf", "PDF"), ("csv", "CSV"), ("text", "Text")],
        default="text",
    )
    chunks_count = models.IntegerField(default=0)
    is_indexed = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name_plural = "Knowledge Bases"

    def __str__(self):
        return f"{self.title} ({self.source_type})"


class ChatLog(models.Model):
    """Log of customer chat interactions for analytics."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    session_id = models.CharField(max_length=100)
    question = models.TextField()
    answer = models.TextField()
    was_helpful = models.BooleanField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.session_id}: {self.question[:50]}"