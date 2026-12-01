from rest_framework import serializers
from .models import ChatMessage, ChatSession, Document


class DocumentSerializer(serializers.ModelSerializer):
    """Serializer for knowledge-base documents."""

    preview = serializers.SerializerMethodField()

    class Meta:
        model = Document
        fields = [
            "id",
            "title",
            "filename",
            "file_type",
            "char_count",
            "chunk_count",
            "preview",
            "created_at",
        ]

    def get_preview(self, obj: Document) -> str:
        text = obj.content.strip()
        return text[:180] + ("..." if len(text) > 180 else "")


class ChatMessageSerializer(serializers.ModelSerializer):
    """Serializer for individual chat messages."""

    class Meta:
        model = ChatMessage
        fields = ["id", "role", "content", "sources", "model_used", "created_at"]


class ChatSessionListSerializer(serializers.ModelSerializer):
    """Summary serializer for chat sessions sidebar."""

    message_count = serializers.IntegerField(source="messages.count", read_only=True)

    class Meta:
        model = ChatSession
        fields = ["id", "title", "message_count", "created_at", "updated_at"]


class ChatSessionDetailSerializer(serializers.ModelSerializer):
    """Detailed serializer including full message history."""

    messages = ChatMessageSerializer(many=True, read_only=True)

    class Meta:
        model = ChatSession
        fields = ["id", "title", "messages", "created_at", "updated_at"]
