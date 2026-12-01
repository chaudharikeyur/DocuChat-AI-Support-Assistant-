"""REST API views for DocuChat – AI Support Assistant."""

from django.conf import settings
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from assistant.models import ChatMessage, ChatSession, Document, DocumentChunk
from assistant.serializers import (
    ChatMessageSerializer,
    ChatSessionDetailSerializer,
    ChatSessionListSerializer,
    DocumentSerializer,
)
from assistant.services.chunker import extract_text_from_upload
from assistant.services.gemini_client import generate_support_reply, is_gemini_configured
from assistant.services.sample_docs import SAMPLE_DOCUMENTS
from assistant.services.vector_store import index_document, search_chunks


class HealthView(APIView):
    """Health & configuration status endpoint."""

    def get(self, request):
        return Response(
            {
                "status": "ok",
                "service": "DocuChat – AI Support Assistant",
                "gemini_configured": is_gemini_configured(),
                "chat_model": settings.GEMINI_CHAT_MODEL,
                "embed_model": settings.GEMINI_EMBED_MODEL,
                "document_count": Document.objects.count(),
                "chunk_count": DocumentChunk.objects.count(),
            }
        )


class DocumentListCreateView(APIView):
    """List knowledge-base documents or ingest a new file / pasted text."""

    def get(self, request):
        docs = Document.objects.all()
        return Response(DocumentSerializer(docs, many=True).data)

    def post(self, request):
        uploaded_file = request.FILES.get("file")
        if uploaded_file is not None:
            try:
                content, file_type = extract_text_from_upload(uploaded_file)
            except ValueError as exc:
                return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
            title = request.data.get("title") or uploaded_file.name
            filename = uploaded_file.name
        else:
            title = (request.data.get("title") or "").strip()
            content = (request.data.get("content") or "").strip()
            filename = (request.data.get("filename") or "").strip()
            file_type = (request.data.get("file_type") or "txt").strip() or "txt"

        if not content.strip():
            return Response(
                {"detail": "Document content cannot be empty."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        doc = index_document(
            title=title or "Untitled Support Doc",
            content=content,
            filename=filename,
            file_type=file_type,
        )
        return Response(DocumentSerializer(doc).data, status=status.HTTP_201_CREATED)


class DocumentDetailView(APIView):
    """Retrieve or delete a specific knowledge-base document."""

    def get(self, request, pk: int):
        doc = get_object_or_404(Document, pk=pk)
        data = DocumentSerializer(doc).data
        data["content"] = doc.content
        return Response(data)

    def delete(self, request, pk: int):
        doc = get_object_or_404(Document, pk=pk)
        doc.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class SeedDocumentsView(APIView):
    """Load built-in sample support documents if not already present."""

    def post(self, request):
        existing_titles = set(Document.objects.values_list("title", flat=True))
        created = []
        for sample in SAMPLE_DOCUMENTS:
            if sample["title"] in existing_titles:
                continue
            doc = index_document(
                title=sample["title"],
                content=sample["content"],
                filename=sample["filename"],
                file_type=sample["file_type"],
            )
            created.append(doc)

        all_docs = Document.objects.all()
        return Response(
            {
                "created_count": len(created),
                "documents": DocumentSerializer(all_docs, many=True).data,
            },
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class ChatSessionListCreateView(APIView):
    """List chat sessions or create a fresh conversation."""

    def get(self, request):
        sessions = ChatSession.objects.all()
        return Response(ChatSessionListSerializer(sessions, many=True).data)

    def post(self, request):
        title = (request.data.get("title") or "").strip() or "New Support Conversation"
        session = ChatSession.objects.create(title=title)
        return Response(
            ChatSessionDetailSerializer(session).data,
            status=status.HTTP_201_CREATED,
        )


class ChatSessionDetailView(APIView):
    """Retrieve full message history or delete a conversation."""

    def get(self, request, pk: int):
        session = get_object_or_404(ChatSession, pk=pk)
        return Response(ChatSessionDetailSerializer(session).data)

    def delete(self, request, pk: int):
        session = get_object_or_404(ChatSession, pk=pk)
        session.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class ChatAskView(APIView):
    """RAG endpoint: retrieve grounded chunks and generate an assistant reply."""

    def post(self, request):
        message = (request.data.get("message") or "").strip()
        if not message:
            return Response(
                {"detail": "Message cannot be empty."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        session_id = request.data.get("session_id")
        if session_id:
            session = get_object_or_404(ChatSession, pk=session_id)
        else:
            auto_title = message[:56] + ("..." if len(message) > 56 else "")
            session = ChatSession.objects.create(title=auto_title)

        top_k = min(max(int(request.data.get("top_k") or 4), 1), 8)
        doc_ids = request.data.get("document_ids") or None
        if isinstance(doc_ids, list):
            doc_ids = [int(d) for d in doc_ids if str(d).isdigit()]
        else:
            doc_ids = None

        history = [
            {"role": m.role, "content": m.content}
            for m in session.messages.order_by("created_at", "id")
        ]

        user_msg = ChatMessage.objects.create(
            session=session,
            role=ChatMessage.ROLE_USER,
            content=message,
        )

        retrieved = search_chunks(query=message, top_k=top_k, document_ids=doc_ids)
        reply_text, model_used = generate_support_reply(
            query=message,
            retrieved_chunks=retrieved,
            history=history,
        )

        sources_payload = [
            {
                "index": idx,
                "document_id": item["document_id"],
                "document_title": item["document_title"],
                "chunk_index": item["chunk_index"],
                "score": item["score"],
                "excerpt": item["content"][:280],
            }
            for idx, item in enumerate(retrieved, start=1)
        ]

        assistant_msg = ChatMessage.objects.create(
            session=session,
            role=ChatMessage.ROLE_ASSISTANT,
            content=reply_text,
            sources=sources_payload,
            model_used=model_used,
        )
        session.save(update_fields=["updated_at"])

        return Response(
            {
                "session": ChatSessionListSerializer(session).data,
                "user_message": ChatMessageSerializer(user_msg).data,
                "assistant_message": ChatMessageSerializer(assistant_msg).data,
            },
            status=status.HTTP_200_OK,
        )
