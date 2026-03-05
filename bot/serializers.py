from rest_framework import serializers
from .models import KnowledgeBase, ChatLog


class KnowledgeBaseSerializer(serializers.ModelSerializer):
    class Meta:
        model = KnowledgeBase
        fields = [
            "id", "title", "file", "raw_text", "source_type",
            "chunks_count", "is_indexed", "created_at",
        ]
        read_only_fields = ["id", "chunks_count", "is_indexed", "created_at"]


class ChatRequestSerializer(serializers.Serializer):
    question = serializers.CharField(max_length=1000)
    session_id = serializers.CharField(max_length=100, required=False, default="anonymous")


class ChatResponseSerializer(serializers.Serializer):
    answer = serializers.CharField()
    session_id = serializers.CharField()


class ChatLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = ChatLog
        fields = ["id", "session_id", "question", "answer", "was_helpful", "created_at"]


class FeedbackSerializer(serializers.Serializer):
    chat_id = serializers.UUIDField()
    was_helpful = serializers.BooleanField()
