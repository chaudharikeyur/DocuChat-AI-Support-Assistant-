from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from rest_framework import status
from rest_framework.test import APITestCase

from assistant.models import Document


class DocuChatAPITests(APITestCase):
    def test_health_endpoint(self):
        response = self.client.get("/api/health/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["status"], "ok")
        self.assertIn("gemini_configured", response.data)

    def test_seed_documents_and_chat_fallback(self):
        seed_res = self.client.post("/api/documents/seed/")
        self.assertEqual(seed_res.status_code, status.HTTP_201_CREATED)
        self.assertGreaterEqual(seed_res.data["created_count"], 3)

        chat_res = self.client.post(
            "/api/chat/",
            {"message": "What is the refund policy within 14 days?"},
            format="json",
        )
        self.assertEqual(chat_res.status_code, status.HTTP_200_OK)
        assistant_msg = chat_res.data["assistant_message"]
        self.assertTrue(len(assistant_msg["sources"]) >= 1)
        self.assertIn("Billing", assistant_msg["sources"][0]["document_title"])

    def test_file_upload_and_delete(self):
        uploaded = SimpleUploadedFile(
            "sso-guide.md",
            b"# SAML SSO\nConfigure your identity provider under Settings > Security.",
            content_type="text/markdown",
        )
        upload_res = self.client.post("/api/documents/", {"file": uploaded}, format="multipart")
        self.assertEqual(upload_res.status_code, status.HTTP_201_CREATED)
        doc_id = upload_res.data["id"]
        self.assertEqual(Document.objects.count(), 1)

        del_res = self.client.delete(f"/api/documents/{doc_id}/")
        self.assertEqual(del_res.status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(Document.objects.count(), 0)

    @override_settings(GEMINI_API_KEY="test-key-123")
    @patch("assistant.services.gemini_client._chat_with_rest", return_value="Refunds take 5-7 days [Source 1].")
    @patch("assistant.services.gemini_client._embed_with_rest", return_value=[[0.5, 0.5, 0.0]])
    def test_chat_uses_gemini_when_configured(self, _mock_embed, _mock_chat):
        self.client.post(
            "/api/documents/",
            {
                "title": "Refund FAQ",
                "content": "Refunds process back within 5-7 business days.",
            },
            format="json",
        )
        res = self.client.post(
            "/api/chat/",
            {"message": "How long do refunds take?"},
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data["assistant_message"]["content"], "Refunds take 5-7 days [Source 1].")
