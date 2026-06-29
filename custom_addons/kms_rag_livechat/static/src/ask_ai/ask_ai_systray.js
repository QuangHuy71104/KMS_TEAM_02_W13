/** @odoo-module **/

import { Component, onWillStart, useRef, useState } from "@odoo/owl";
import { Dropdown } from "@web/core/dropdown/dropdown";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";

const DEFAULT_ROLE = "public";

const ROLE_SUGGESTIONS = {
    admin: [
        "How should HR handle disciplinary payroll review?",
        "What is the quotation approval process for a high-value product?",
        "What should IT do during a network security incident?",
    ],
    it_staff: [
        "How do we welcome a new developer into the team?",
        "What should IT do during a network security incident?",
        "What access and workstation setup is required for a new engineer?",
    ],
    sales: [
        "What is the quotation approval process for a high-value product?",
        "How should I check CPU/GPU stock reservation before confirming a Sales Order?",
        "What should I do when RAM or SSD delivery becomes a backorder?",
    ],
    hr_manager: [
        "How should HR handle disciplinary payroll review?",
        "What payroll information must remain confidential?",
        "How should HR document disciplinary evidence and follow-ups?",
    ],
    customer_service: [
        "How should customer service handle a delayed order?",
        "Customer says VAT is missing from invoice. What should we say?",
        "What evidence is needed for a defective hardware warranty request?",
    ],
    public: [
        "How should customer service handle a delayed order?",
        "Customer says VAT is missing from invoice. What should we say?",
        "What evidence is needed for a defective hardware warranty request?",
    ],
};

export class KmsAskAISystray extends Component {
    static template = "kms_rag_livechat.KmsAskAISystray";
    static components = { Dropdown };
    static props = [];

    setup() {
        this.rpc = useService("rpc");
        this.notification = useService("notification");
        this.inputRef = useRef("input");
        this.messagesRef = useRef("messages");
        this.nextMessageId = 1;
        this.state = useState({
            input: "",
            loading: false,
            messages: [],
            role: DEFAULT_ROLE,
            provider: "",
        });
        onWillStart(() => this.loadContext());
    }

    get hasMessages() {
        return this.state.messages.length > 0;
    }

    get suggestions() {
        return ROLE_SUGGESTIONS[this.state.role] || ROLE_SUGGESTIONS[DEFAULT_ROLE];
    }

    get canSend() {
        return !this.state.loading && this.state.input.trim().length > 0;
    }

    focusInput() {
        window.setTimeout(() => this.inputRef.el?.focus(), 0);
    }

    scrollToBottom() {
        window.setTimeout(() => {
            const el = this.messagesRef.el;
            if (el) {
                el.scrollTop = el.scrollHeight;
            }
        }, 0);
    }

    clearConversation() {
        this.state.messages = [];
        this.state.input = "";
        this.state.provider = "";
        this.focusInput();
    }

    async loadContext() {
        try {
            const response = await this.rpc("/kms_rag_livechat/context", {}, { silent: true });
            if (response.ok) {
                this.state.role = response.role || DEFAULT_ROLE;
            }
        } catch {
            this.state.role = DEFAULT_ROLE;
        }
    }

    formatScore(score) {
        return typeof score === "number" ? score.toFixed(3) : "n/a";
    }

    onInputKeydown(ev) {
        if (ev.key === "Enter" && !ev.shiftKey) {
            ev.preventDefault();
            this.submit();
        }
    }

    async submit(question = null) {
        const text = (typeof question === "string" ? question : this.state.input || "").trim();
        if (!text || this.state.loading) {
            return;
        }

        this.state.messages.push({
            id: this.nextMessageId++,
            role: "user",
            content: text,
        });
        this.state.input = "";
        this.state.loading = true;
        this.scrollToBottom();

        try {
            const response = await this.rpc(
                "/kms_rag_livechat/ask",
                {
                    question: text,
                    top_k: 4,
                    temperature: 0.2,
                },
                { silent: true }
            );
            if (!response.ok) {
                throw new Error(response.reason || "Ask AI request failed.");
            }
            this.state.role = response.role || "";
            this.state.provider = response.provider || "";
            this.state.messages.push({
                id: this.nextMessageId++,
                role: "assistant",
                content: response.answer || "No answer was returned.",
                fallback: response.fallback,
                fallbackReason: response.fallback_reason || "",
                roleName: response.role || "",
                provider: response.provider || "",
                sources: response.sources || [],
            });
        } catch (error) {
            this.notification.add("Ask AI could not reach the internal RAG service.", {
                title: "Ask AI",
                type: "danger",
            });
            this.state.messages.push({
                id: this.nextMessageId++,
                role: "assistant",
                content:
                    "I could not reach the internal knowledge assistant. Check that the chatbot API is running on port 8502.",
                fallback: true,
                fallbackReason: error.message || "",
                sources: [],
            });
        } finally {
            this.state.loading = false;
            this.scrollToBottom();
            this.focusInput();
        }
    }
}

export const kmsAskAISystray = {
    Component: KmsAskAISystray,
    isDisplayed(env) {
        return Boolean(env.services.user?.userId);
    },
};

registry.category("systray").add("kms_rag_livechat.ask_ai", kmsAskAISystray, {
    sequence: 3,
});
