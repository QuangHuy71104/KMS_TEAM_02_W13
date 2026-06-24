"""
Small HTTP API for the Dockerized RAG chatbot.

Odoo calls this service over the Docker network. Streamlit remains the human UI
on port 8501, while this API exposes the same rag_engine.ask() function on 8502.
"""

from __future__ import annotations

import argparse
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from rag_engine import FALLBACK_ANSWER, ask


def _json_response(handler: BaseHTTPRequestHandler, status: int, payload: dict) -> None:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Length", str(len(body)))
    handler.end_headers()
    handler.wfile.write(body)


class RagApiHandler(BaseHTTPRequestHandler):
    server_version = "KMSRagApi/1.0"

    def do_GET(self) -> None:
        if self.path == "/health":
            _json_response(self, 200, {"ok": True})
            return
        _json_response(self, 404, {"ok": False, "error": "Not found"})

    def do_POST(self) -> None:
        if self.path != "/rag/ask":
            _json_response(self, 404, {"ok": False, "error": "Not found"})
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
            raw_body = self.rfile.read(length).decode("utf-8")
            payload = json.loads(raw_body or "{}")
        except Exception as exc:
            _json_response(self, 400, {"ok": False, "error": f"Invalid JSON payload: {exc}"})
            return

        question = str(payload.get("question") or "").strip()
        if not question:
            _json_response(
                self,
                200,
                {
                    "ok": True,
                    "answer": FALLBACK_ANSWER,
                    "fallback": True,
                    "fallback_reason": "Empty question.",
                    "provider": os.getenv("LLM_PROVIDER", "ollama"),
                    "sources": [],
                },
            )
            return

        try:
            response = ask(
                question=question,
                user_role=str(payload.get("user_role") or "public"),
                top_k=int(payload.get("top_k") or 4),
                temperature=float(payload.get("temperature") or 0.2),
                provider=payload.get("provider") or os.getenv("LLM_PROVIDER", "ollama"),
                model=payload.get("model") or None,
            )
            _json_response(
                self,
                200,
                {
                    "ok": True,
                    "answer": response.answer,
                    "fallback": response.fallback,
                    "fallback_reason": response.fallback_reason,
                    "provider": response.provider,
                    "sources": response.sources,
                },
            )
        except Exception as exc:
            _json_response(
                self,
                200,
                {
                    "ok": True,
                    "answer": FALLBACK_ANSWER,
                    "fallback": True,
                    "fallback_reason": f"RAG API failed: {exc}",
                    "provider": os.getenv("LLM_PROVIDER", "ollama"),
                    "sources": [],
                },
            )

    def log_message(self, format: str, *args) -> None:
        print("%s - - %s" % (self.address_string(), format % args), flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the KMS RAG HTTP API.")
    parser.add_argument("--host", default=os.getenv("RAG_API_HOST", "0.0.0.0"))
    parser.add_argument("--port", type=int, default=int(os.getenv("RAG_API_PORT", "8502")))
    args = parser.parse_args()

    server = ThreadingHTTPServer((args.host, args.port), RagApiHandler)
    print(f"KMS RAG API listening on http://{args.host}:{args.port}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
