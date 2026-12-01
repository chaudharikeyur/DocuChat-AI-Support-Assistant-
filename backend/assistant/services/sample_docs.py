"""Built-in sample support documents for instant onboarding and testing."""

SAMPLE_DOCUMENTS = [
    {
        "title": "Workspace Onboarding & Quick Start",
        "filename": "onboarding-guide.md",
        "file_type": "md",
        "content": (
            "# DocuChat Workspace Onboarding\n\n"
            "Welcome to DocuChat! Follow these steps to set up your support knowledge base:\n"
            "1. Upload product manuals, FAQs, or troubleshooting guides in `.md`, `.txt`, `.csv`, `.json`, or `.pdf` format.\n"
            "2. Enable Single Sign-On (SSO) from **Settings > Security > SAML 2.0** on Enterprise plans.\n"
            "3. Invite team members via **Settings > Team Members**. Admins can assign Viewer, Editor, or Owner roles.\n"
            "4. Support hours for live human escalation are Monday to Friday, 9:00 AM to 6:00 PM UTC.\n"
        ),
    },
    {
        "title": "Billing, Plans & Refund Policy",
        "filename": "billing-refund-policy.md",
        "file_type": "md",
        "content": (
            "# Billing, Subscriptions & Refunds\n\n"
            "## Plans\n"
            "- **Starter Plan**: Free for up to 10 documents and 100 queries per month.\n"
            "- **Pro Plan**: $29/month per seat with unlimited documents and priority Gemini indexing.\n"
            "- **Enterprise Plan**: Custom pricing with SAML SSO, audit logs, and dedicated SLA.\n\n"
            "## Refund Policy\n"
            "Annual and monthly Pro subscriptions are eligible for a full refund within **14 days** of initial purchase "
            "if fewer than 500 AI responses have been generated. To request a refund, email billing@docuchat.example "
            "with your workspace ID and invoice number. Refunds process back to the original payment method within 5-7 business days.\n"
        ),
    },
    {
        "title": "API Rate Limits & Troubleshooting",
        "filename": "api-troubleshooting.md",
        "file_type": "md",
        "content": (
            "# API & Webhook Troubleshooting\n\n"
            "## Common HTTP Errors\n"
            "- **401 Unauthorized**: Verify your API bearer token has not expired and belongs to the active workspace.\n"
            "- **413 Payload Too Large**: Individual document uploads must be under 15 MB.\n"
            "- **429 Too Many Requests**: Standard workspaces allow 60 requests per minute. Implement exponential backoff "
            "starting at 1 second when receiving a 429 response.\n"
            "- **503 Gemini Upstream Timeout**: Retry after 2-3 seconds; check status.docuchat.example for upstream incidents.\n"
        ),
    },
]
