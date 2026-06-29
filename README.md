# KMS Team 02 Week 13

This folder is the Week 13 submission package for Dockerized Odoo, PostgreSQL, and the Streamlit RAG chatbot.

## Run

Install Docker Desktop first, then restart PowerShell so the `docker` command is available.

This submission uses Ollama for local LLM generation. Start Ollama on the host machine and pull the configured model before running Compose:

```bash
ollama pull llama3.2:1b
ollama serve
```

```bash
docker compose up --build
```

For a second machine that should pull all runtime images from Docker Hub,
including custom Odoo addons plus the preloaded Odoo database and filestore, run:

```bash
docker compose -f docker-compose.hub.yml pull
docker compose -f docker-compose.hub.yml up -d
```

If your environment uses the older Compose v1 binary, this equivalent command also works:

```bash
docker-compose up --build
```

Open:

```text
Odoo:        http://localhost:8069
Chatbot UI:  http://localhost:8501
RAG API:     http://localhost:8502/health
```

The Docker database has been restored from the latest local Odoo backup, including the website design:

```text
..\odoo-test\odoo17_latest_with_website.dump
..\odoo-test\data\filestore\odoo17
```

If Docker volumes are deleted and Odoo becomes empty again, restore the data with:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\restore_odoo_data.ps1
```

The Docker Hub compose file restores the same dump automatically through the
`odoo-data-restore` service. It runs only once per Odoo data volume and writes a
marker at `/var/lib/odoo/.kms_team_02_data_restored`. To intentionally reset a
machine back to the packaged database, remove the Compose volumes first or run
with `FORCE_RESTORE_ODOO_DATA=true`.

Default restored login:

```text
Database: odoo17
User: admin
Password: admin
```

## Environment

The repository includes `.env.example` with safe placeholders. For real deployment, copy it to `.env` and replace only private values there:

```bash
cp .env.example .env
```

Do not commit `.env`. It is blocked by `.gitignore`.

## Services

| Service | Purpose |
|---|---|
| `db` | PostgreSQL database for Odoo. |
| `odoo` | Odoo 17 with migrated custom addons mounted from `custom_addons/`. |
| `chatbot` | Streamlit RAG UI plus an internal HTTP API for Odoo livechat. |

Migrated Odoo addons:

```text
custom_addons/helpdesk_ce
custom_addons/knowledge_ce
custom_addons/knowledge_dnd
custom_addons/kms_rag_livechat
```

`kms_rag_livechat` calls the chatbot service through Docker networking at `http://chatbot:8502/rag/ask`.

The default `LLM_PROVIDER=ollama` uses the local Ollama endpoint configured by `OLLAMA_BASE_URL` and `OLLAMA_MODEL`. The Odoo Ask AI panel defaults to `KMS_RAG_PROVIDER=mock` for fast deterministic in-app demos, while still using the same vector store and role filters. No external LLM API key is required or used.
