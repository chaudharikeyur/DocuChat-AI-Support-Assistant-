from django.urls import path

from assistant.views import (
    ChatAskView,
    ChatSessionDetailView,
    ChatSessionListCreateView,
    DocumentDetailView,
    DocumentListCreateView,
    HealthView,
    SeedDocumentsView,
)

urlpatterns = [
    path("health/", HealthView.as_view(), name="api-health"),
    path("documents/", DocumentListCreateView.as_view(), name="document-list-create"),
    path("documents/seed/", SeedDocumentsView.as_view(), name="document-seed"),
    path("documents/<int:pk>/", DocumentDetailView.as_view(), name="document-detail"),
    path("sessions/", ChatSessionListCreateView.as_view(), name="session-list-create"),
    path("sessions/<int:pk>/", ChatSessionDetailView.as_view(), name="session-detail"),
    path("chat/", ChatAskView.as_view(), name="chat-ask"),
]
