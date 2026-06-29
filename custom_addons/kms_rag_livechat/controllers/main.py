import json
import os
import re
import urllib.error
import urllib.request

from markupsafe import Markup, escape

from odoo import http
from odoo.http import request
from odoo.tools import html2plaintext, plaintext2html


RAG_API_URL = os.getenv("KMS_RAG_API_URL", "http://chatbot:8502/rag/ask")
RAG_API_TIMEOUT = int(os.getenv("KMS_RAG_API_TIMEOUT", "120"))

RAG_FALLBACK = (
    "I do not have enough approved corporate knowledge context to answer that. "
    "Please check the official Odoo Knowledge base or ask the responsible owner."
)
VALID_RAG_ROLES = {"admin", "sales", "public", "customer_service", "it_staff", "hr_manager"}


class KmsRagLivechatController(http.Controller):
    def _has_group(self, user, xmlid):
        try:
            return bool(user.has_group(xmlid))
        except Exception:
            return False

    def _resolve_employee_role(self):
        user = request.env.user
        if self._has_group(user, "base.group_system") or self._has_group(
            user, "knowledge_ce.knowledge_group_manager"
        ):
            return "admin"
        if self._has_group(user, "kms_rag_livechat.group_kms_it_staff"):
            return "it_staff"
        if self._has_group(user, "kms_rag_livechat.group_kms_hr_manager"):
            return "hr_manager"
        if self._has_group(user, "kms_rag_livechat.group_kms_sales"):
            return "sales"
        if self._has_group(user, "hr.group_hr_manager") or self._has_group(
            user, "hr.group_hr_user"
        ):
            return "hr_manager"
        if self._has_group(user, "sales_team.group_sale_manager") or self._has_group(
            user, "sales_team.group_sale_salesman"
        ):
            return "sales"
        if self._has_group(user, "helpdesk_ce.group_helpdesk_manager") or self._has_group(
            user, "helpdesk_ce.group_helpdesk_user"
        ):
            return "customer_service"
        return "public"

    def _get_bot_partner(self):
        partner_model = request.env["res.partner"].sudo()
        bot_partner = partner_model.search([("email", "=", "kms-rag-bot@example.local")], limit=1)
        if bot_partner:
            return bot_partner

        return partner_model.create(
            {
                "name": "KMS RAG Bot",
                "email": "kms-rag-bot@example.local",
                "comment": "Technical partner used by the KMS Team 02 RAG livechat demo.",
            }
        )

    def _looks_vietnamese(self, text):
        normalized = f" {text.lower()} "
        vietnamese_chars = "ăâđêôơưáàảãạấầẩẫậắằẳẵặéèẻẽẹếềểễệíìỉĩịóòỏõọốồổỗộớờởỡợúùủũụứừửữựýỳỷỹỵ"
        vietnamese_terms = [
            " tôi ",
            " mình ",
            " bạn ",
            " không ",
            " được ",
            " giúp ",
            " như thế nào ",
            " làm sao ",
        ]
        return any(char in normalized for char in vietnamese_chars) or any(
            term in normalized for term in vietnamese_terms
        )

    def _source_titles(self, sources, limit=3):
        titles = []
        for source in sources:
            title = source.get("title")
            if title and title not in titles:
                titles.append(title)
        return titles[:limit]

    def _snippet_points(self, source, limit=3):
        title = (source.get("title") or "").strip().lower()
        snippet = re.sub(r"\s+", " ", source.get("snippet", "")).strip()
        snippet = re.sub(r"^[A-Z0-9-]+\s+-\s+", "", snippet)
        snippet = re.sub(r"\b(Purpose|Problem|Root Cause|Analysis|Solution|Steps?|Checklist):", r". \1:", snippet)
        raw_parts = re.split(r"(?<=[.!?])\s+", snippet)
        points = []
        for index, part in enumerate(raw_parts):
            part = part.strip()
            if index == len(raw_parts) - 1 and not re.search(r"[.!?]$", part):
                continue
            part = part.strip(" .;-")
            if len(part) < 24 or part.lower() == title:
                continue
            if len(part) > 180:
                part = part[:177].rstrip() + "..."
            if not part.endswith((".", "!", "?")):
                part += "."
            points.append(part)
            if len(points) >= limit:
                break
        return points

    def _format_livechat_payload(self, question, payload):
        sources = payload.get("sources") or []
        answer = (payload.get("answer") or RAG_FALLBACK).replace("Mock grounded answer: ", "", 1).strip()
        return Markup(plaintext2html(answer))
        fallback = bool(payload.get("fallback")) or RAG_FALLBACK in answer
        is_vi = self._looks_vietnamese(question)

        if fallback or not sources:
            text = (
                "Mình chưa có đủ dữ liệu đã được duyệt để trả lời câu này. "
                "Vui lòng kiểm tra Odoo Knowledge hoặc hỏi người phụ trách."
                if is_vi
                else RAG_FALLBACK
            )
            reason = payload.get("fallback_reason")
            if reason:
                text = f"{text}\n\nReason: {reason}"
            return Markup(plaintext2html(text))

        titles = self._source_titles(sources)
        first_source = sources[0]
        points = self._snippet_points(first_source)
        internal_terms = ["developer", "onboarding", "new engineer", "it staff", "nhân viên", "lập trình viên"]
        public_only_note = any(term in question.lower() for term in internal_terms)

        if is_vi:
            intro = (
                "Khung chat website chỉ dùng dữ liệu public. Nếu cần quy trình IT nội bộ đầy đủ, "
                "hãy dùng chatbot nội bộ với role it_staff."
                if public_only_note
                else "Mình trả lời dựa trên dữ liệu public đã được duyệt."
            )
            main_label = "Nguồn chính"
            points_label = "Ý chính"
            sources_label = "Nguồn tham khảo"
        else:
            intro = (
                "This website chat only uses public knowledge. For full IT onboarding steps, "
                "use the internal chatbot with the it_staff role."
                if public_only_note
                else "I can answer from the approved public knowledge base."
            )
            main_label = "Main source"
            points_label = "Key points"
            sources_label = "Sources"

        html = [f"<p>{escape(intro)}</p>"]
        html.append(f"<p><strong>{escape(main_label)}:</strong><br>{escape(first_source.get('title', 'Untitled'))}</p>")
        if points:
            html.append(f"<p><strong>{escape(points_label)}:</strong></p><ul>")
            html.extend(f"<li>{escape(point)}</li>" for point in points)
            html.append("</ul>")
        if titles:
            html.append(f"<p><strong>{escape(sources_label)}:</strong></p><ul>")
            html.extend(f"<li>{escape(title)}</li>" for title in titles)
            html.append("</ul>")
        return Markup("".join(str(part) for part in html))

    def _call_rag_engine(self, question, user_role="public", top_k=4, temperature=0.2):
        clean_role = user_role if user_role in VALID_RAG_ROLES else "public"
        provider = (os.getenv("KMS_RAG_PROVIDER", "mock") or "mock").strip().lower()
        body = json.dumps(
            {
                "question": question,
                "user_role": clean_role,
                "top_k": int(top_k or 4),
                "temperature": float(temperature if temperature is not None else 0.2),
                "provider": provider,
                "model": os.getenv("KMS_RAG_MODEL") or None,
            }
        ).encode("utf-8")
        http_request = urllib.request.Request(
            RAG_API_URL,
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(http_request, timeout=RAG_API_TIMEOUT) as response:
                return json.loads(response.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, OSError, ValueError, json.JSONDecodeError) as exc:
            return {
                "answer": RAG_FALLBACK,
                "fallback": True,
                "fallback_reason": f"RAG API request failed: {exc}",
                "sources": [],
            }

    @http.route(
        "/kms_rag_livechat/ask",
        methods=["POST"],
        type="json",
        auth="user",
        csrf=False,
    )
    def ask_employee(self, question=None, top_k=4, temperature=0.2, user_role=None, **kwargs):
        clean_question = (question or "").strip()
        if not clean_question:
            return {
                "ok": False,
                "reason": "Missing question.",
                "answer": RAG_FALLBACK,
                "sources": [],
            }

        resolved_role = user_role if user_role in VALID_RAG_ROLES else "public"
        try:
            resolved_role = self._resolve_employee_role()
            if resolved_role == "admin" and user_role in VALID_RAG_ROLES:
                resolved_role = user_role

            payload = self._call_rag_engine(
                clean_question,
                user_role=resolved_role,
                top_k=top_k,
                temperature=temperature,
            )
            return {
                "ok": True,
                "answer": payload.get("answer") or RAG_FALLBACK,
                "fallback": bool(payload.get("fallback")),
                "fallback_reason": payload.get("fallback_reason") or "",
                "provider": payload.get("provider") or "",
                "role": resolved_role,
                "sources": payload.get("sources") or [],
            }
        except Exception as exc:
            return {
                "ok": True,
                "answer": RAG_FALLBACK,
                "fallback": True,
                "fallback_reason": f"Ask AI controller error: {exc}",
                "provider": "",
                "role": resolved_role,
                "sources": [],
            }

    @http.route(
        "/kms_rag_livechat/context",
        methods=["POST"],
        type="json",
        auth="user",
        csrf=False,
    )
    def context(self, **kwargs):
        return {
            "ok": True,
            "role": self._resolve_employee_role(),
        }

    @http.route(
        "/kms_rag_livechat/respond",
        methods=["POST"],
        type="json",
        auth="public",
        csrf=False,
    )
    def respond(self, thread_id=None, message_body=None, **kwargs):
        question = html2plaintext(message_body or "").strip()
        if not thread_id or not question:
            return {"ok": False, "reason": "Missing thread_id or message_body."}

        channel = request.env["discuss.channel"].sudo().browse(int(thread_id)).exists()
        if not channel or channel.channel_type != "livechat":
            return {"ok": False, "reason": "Not a livechat channel."}

        payload = self._call_rag_engine(question, user_role="customer_service")
        answer_html = self._format_livechat_payload(question, payload)
        author = self._get_bot_partner()
        message = channel.with_context(mail_create_nosubscribe=True).sudo().message_post(
            author_id=author.id,
            body=answer_html,
            message_type="comment",
            subtype_xmlid="mail.mt_comment",
        )
        return {"ok": True, "message": message.message_format()[0]}
