from django.contrib import admin
from .models import KnowledgeBase, ChatLog


@admin.register(KnowledgeBase)
class KnowledgeBaseAdmin(admin.ModelAdmin):
    list_display = ["title", "source_type", "chunks_count", "is_indexed", "created_at"]
    list_filter = ["source_type", "is_indexed"]
    search_fields = ["title"]
    readonly_fields = ["chunks_count", "is_indexed", "created_at", "updated_at"]


@admin.register(ChatLog)
class ChatLogAdmin(admin.ModelAdmin):
    list_display = ["session_id", "short_question", "was_helpful", "created_at"]
    list_filter = ["was_helpful", "created_at"]
    search_fields = ["question", "answer", "session_id"]
    readonly_fields = ["session_id", "question", "answer", "created_at"]

    def short_question(self, obj):
        return obj.question[:80] + "..." if len(obj.question) > 80 else obj.question
    short_question.short_description = "Question"
