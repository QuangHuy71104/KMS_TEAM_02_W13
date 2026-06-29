# -*- coding: utf-8 -*-
{
    "name": "KMS RAG Livechat",
    "version": "17.0.1.0.0",
    "summary": "Connect KMS Team 02 RAG answers to Odoo livechat and backend Ask AI",
    "category": "Productivity/Knowledge",
    "depends": ["web", "website_livechat"],
    "data": [
        "security/kms_rag_livechat_security.xml",
    ],
    "installable": True,
    "application": False,
    "assets": {
        "web.assets_backend": [
            "kms_rag_livechat/static/src/ask_ai/ask_ai_systray.scss",
            "kms_rag_livechat/static/src/ask_ai/ask_ai_systray.js",
            "kms_rag_livechat/static/src/ask_ai/ask_ai_systray.xml",
        ],
        "im_livechat.assets_embed_core": [
            "kms_rag_livechat/static/src/embed/rag_livechat_patch.js",
            "kms_rag_livechat/static/src/embed/rag_livechat_patch.scss",
            "kms_rag_livechat/static/src/embed/rag_livechat_template_patch.xml",
        ],
    },
    "license": "LGPL-3",
}
