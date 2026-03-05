import logging

from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import KnowledgeBase, ChatLog
from .serializers import (
    KnowledgeBaseSerializer,
    ChatRequestSerializer,
    ChatResponseSerializer,
    ChatLogSerializer,
    FeedbackSerializer,
)
from .services import index_knowledge_base, get_bot_response

logger = logging.getLogger(__name__)


# ─── Knowledge Base CRUD ───

class KnowledgeBaseListCreateView(generics.ListCreateAPIView):
    """List all knowledge bases or upload a new one."""
    queryset = KnowledgeBase.objects.all()
    serializer_class = KnowledgeBaseSerializer

    def perform_create(self, serializer):
        kb = serializer.save()
        # Auto-detect source type from file extension
        if kb.file:
            ext = kb.file.name.rsplit(".", 1)[-1].lower()
            if ext == "pdf":
                kb.source_type = "pdf"
            elif ext == "csv":
                kb.source_type = "csv"
            else:
                kb.source_type = "text"
            kb.save()


class KnowledgeBaseDetailView(generics.RetrieveDestroyAPIView):
    """Retrieve or delete a knowledge base entry."""
    queryset = KnowledgeBase.objects.all()
    serializer_class = KnowledgeBaseSerializer


class KnowledgeBaseIndexView(APIView):
    """Trigger indexing of a knowledge base into the vector store."""

    def post(self, request, pk):
        try:
            kb = KnowledgeBase.objects.get(pk=pk)
        except KnowledgeBase.DoesNotExist:
            return Response(
                {"error": "Knowledge base not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        try:
            chunks_count = index_knowledge_base(kb)
            kb.chunks_count = chunks_count
            kb.is_indexed = True
            kb.save()
            return Response({
                "message": f"Successfully indexed {chunks_count} chunks.",
                "chunks_count": chunks_count,
            })
        except ValueError as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            logger.exception("Indexing failed")
            return Response(
                {"error": f"Indexing failed: {str(e)}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


# ─── Chat API ───

class ChatView(APIView):
    """Main chat endpoint — the widget calls this."""

    def post(self, request):
        serializer = ChatRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        question = serializer.validated_data["question"]
        session_id = serializer.validated_data["session_id"]

        try:
            answer = get_bot_response(question)

            # Log the interaction
            chat_log = ChatLog.objects.create(
                session_id=session_id,
                question=question,
                answer=answer,
            )

            response_data = {
                "answer": answer,
                "session_id": session_id,
                "chat_id": str(chat_log.id),
            }
            return Response(response_data)

        except Exception as e:
            logger.exception("Chat error")
            return Response(
                {
                    "answer": "I'm sorry, I'm experiencing technical difficulties. Please try again or contact support directly.",
                    "session_id": session_id,
                },
                status=status.HTTP_200_OK,  # Still 200 so widget handles it gracefully
            )


# ─── Feedback ───

class FeedbackView(APIView):
    """Record whether a chat response was helpful."""

    def post(self, request):
        serializer = FeedbackSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            chat_log = ChatLog.objects.get(pk=serializer.validated_data["chat_id"])
            chat_log.was_helpful = serializer.validated_data["was_helpful"]
            chat_log.save()
            return Response({"message": "Feedback recorded. Thank you!"})
        except ChatLog.DoesNotExist:
            return Response(
                {"error": "Chat log not found."},
                status=status.HTTP_404_NOT_FOUND,
            )


# ─── Chat Logs (Admin/Analytics) ───

class ChatLogListView(generics.ListAPIView):
    """View chat logs for analytics."""
    queryset = ChatLog.objects.all()
    serializer_class = ChatLogSerializer