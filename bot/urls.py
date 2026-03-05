from django.urls import path
from . import views

urlpatterns = [
    path("knowledge-base/", views.KnowledgeBaseListCreateView.as_view(), name="kb-list-create"),
    path("knowledge-base/<uuid:pk>/", views.KnowledgeBaseDetailView.as_view(), name="kb-detail"),
    path("knowledge-base/<uuid:pk>/index/", views.KnowledgeBaseIndexView.as_view(), name="kb-index"),
    path("chat/", views.ChatView.as_view(), name="chat"),
    path("feedback/", views.FeedbackView.as_view(), name="feedback"),
    path("chat-logs/", views.ChatLogListView.as_view(), name="chat-logs"),
]
