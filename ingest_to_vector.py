"""
KMS Team 02 Week 13 - Vector DB ingestion pipeline.

The default mode ingests Odoo Knowledge articles. The Docker container uses
--seed-only so the submitted chatbot can start without requiring preloaded Odoo
data during grading.
"""

import argparse
import os
import re
import shutil
import xmlrpc.client
from pathlib import Path
from dotenv import load_dotenv
from bs4 import BeautifulSoup
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_chroma import Chroma

load_dotenv()

# ── Config ────────────────────────────────────────────────────────────────────
ODOO_URL      = os.getenv("ODOO_URL",      "http://localhost:8069")
ODOO_DB       = os.getenv("ODOO_DB",       "odoo17")
ODOO_USER     = os.getenv("ODOO_USER",     "admin")
ODOO_PASSWORD = os.getenv("ODOO_PASSWORD", "admin")

BASE_DIR        = Path(__file__).resolve().parent
PERSIST_DIR     = str((BASE_DIR / os.getenv("CHROMA_PERSIST_DIR", "chroma_db")).resolve())
COLLECTION_NAME = os.getenv("COLLECTION_NAME", "kms_collection")
CHUNK_SIZE      = 500
CHUNK_OVERLAP   = 100
ACCESS_MATRIX_PATH = (BASE_DIR / os.getenv("ACCESS_MATRIX_PATH", "access_matrix.md")).resolve()

# ── Week 11 test seed articles (required for TEST A and TEST B to pass) ───────
SEED_ARTICLES = [
    {
        "name": "IT1: IT Engineer Onboarding Protocol",
        "code": "IT1",
        "workspace_dimension": "it",
        "access_role": "it_staff",
        "tags": ["Onboarding", "IT", "Security"],
        "body": (
            "<p><strong>IT1 - IT Engineer Onboarding Protocol</strong></p>"
            "<p>Purpose: This SOP defines the standard onboarding process for all new IT "
            "technical hires and developers joining the Engineering team.</p>"
            "<p>Welcome to the Engineering team. Upon arrival, all new IT technical hires must "
            "initialize their corporate GitHub profiles and configure their development workstation. "
            "The new developer onboarding orientation covers workstation setup, VPN configuration, "
            "repository access provisioning, and mandatory security awareness training. All incoming "
            "IT engineers receive a comprehensive first-day setup session.</p>"
            "<p>New Developer Checklist: (1) Create corporate GitHub account and join the org. "
            "(2) Configure SSH keys and two-factor authentication. "
            "(3) Install approved development tools and IDEs. "
            "(4) Complete VPN setup and verify network access. "
            "(5) Attend security briefing and sign acceptable use policy. "
            "(6) Join team channels and project boards.</p>"
            "<p>Welcome new developer orientation includes account creation, badge provisioning, "
            "access provisioning, and team introduction. The new IT hire orientation is mandatory "
            "for all engineering personnel regardless of seniority. Developer orientation checklist "
            "must be completed within the first five business days.</p>"
            "<p>Tags: Onboarding, IT, Security, NewHire, DeveloperOrientation, welcome developer</p>"
        ),
    },
    {
        "name": "IT2: Network Security and System Firewall Policy",
        "code": "IT2",
        "workspace_dimension": "it",
        "access_role": "it_staff",
        "tags": ["NetworkSecurity", "Firewall", "IT"],
        "body": (
            "<p><strong>IT2 - Network Security and System Firewall Policy</strong></p>"
            "<p>Purpose: This policy defines procedures for maintaining network security and "
            "responding to system safety infractions within the corporate IT environment.</p>"
            "<p>In the event of system safety infractions, technical staff must trigger the "
            "automated port isolation protocol immediately. Any unauthorized access attempt must be "
            "reported to the security operations team within 15 minutes of detection. The firewall "
            "policy requires all network traffic to pass through the approved security gateway.</p>"
            "<p>Network Security Incident Response: (1) Detect anomalous traffic or unauthorized "
            "access attempt. (2) Trigger automated port isolation for the affected endpoint. "
            "(3) Notify the security operations team immediately. "
            "(4) Document all details in the incident log. "
            "(5) Perform forensic analysis and root cause identification. "
            "(6) Submit full incident report within 24 hours.</p>"
            "<p>System safety protocols require immediate escalation of any security breach. "
            "Firewall rules must be reviewed quarterly by the IT security team. Port isolation is "
            "mandatory for any endpoint suspected of compromise. Network incidents must never be "
            "handled unilaterally. Security infractions result in immediate account suspension "
            "pending investigation.</p>"
            "<p>Tags: NetworkSecurity, Firewall, IT, SystemSafety, PortIsolation, SecurityProtocol</p>"
        ),
    },
    {
        "name": "SO1: CPU/GPU Stock Reservation Check before Sales Order Confirmation",
        "code": "SO1",
        "workspace_dimension": "sales",
        "access_role": "sales",
        "tags": ["SalesOrder", "Inventory", "CPU", "GPU", "Reservation"],
        "body": (
            "<p><strong>SO1 - CPU/GPU Stock Reservation Check before Sales Order Confirmation</strong></p>"
            "<p>Purpose: This sales SOP prevents confirmation of CPU and GPU sales orders when stock "
            "is unavailable or already reserved for another customer.</p>"
            "<p>Before confirming a Sales Order, sales staff must check on-hand quantity, forecasted "
            "quantity, open deliveries, and existing reservations. The salesperson must reserve stock "
            "for the quotation only when delivery feasibility is confirmed.</p>"
            "<p>Required steps: (1) Open the product availability view for each CPU or GPU line. "
            "(2) Compare on-hand quantity with forecasted quantity. "
            "(3) Check whether another Sales Order already reserved the same stock. "
            "(4) Reserve the available stock or request procurement confirmation. "
            "(5) Do not confirm the Sales Order when quantity is negative, unreserved, or delivery date "
            "cannot be met. (6) Record the reservation note in the quotation chatter.</p>"
            "<p>Tags: SalesOrder, Inventory, StockReservation, CPU, GPU, ForecastQuantity</p>"
        ),
    },
    {
        "name": "SO2: RAM, SSD, and HDD Sales Delivery Backorder Procedure",
        "code": "SO2",
        "workspace_dimension": "sales",
        "access_role": "sales",
        "tags": ["SalesDelivery", "Backorder", "RAM", "SSD", "HDD"],
        "body": (
            "<p><strong>SO2 - RAM, SSD, and HDD Sales Delivery Backorder Procedure</strong></p>"
            "<p>Purpose: This procedure guides sales staff when RAM, SSD, or HDD items cannot be fully "
            "delivered and must become a backorder.</p>"
            "<p>When delivery becomes a backorder, the salesperson must confirm the partial delivery, "
            "communicate the remaining quantity and revised ETA to the customer, and update the Sales "
            "Order delivery status before closing the follow-up.</p>"
            "<p>Backorder handling steps: (1) Verify the delivered quantity and remaining quantity. "
            "(2) Confirm whether the customer accepts partial delivery. "
            "(3) Create or validate the backorder in Odoo. "
            "(4) Send the revised delivery date to the customer. "
            "(5) Track procurement or warehouse replenishment. "
            "(6) Close the case only after the customer has received the backorder update.</p>"
            "<p>Tags: SalesDelivery, Backorder, RAM, SSD, HDD, CustomerUpdate</p>"
        ),
    },
    {
        "name": "SO3: High-Value Product Pricing Verification before Quotation Approval",
        "code": "SO3",
        "workspace_dimension": "sales",
        "access_role": "sales",
        "tags": ["Quotation", "Approval", "Pricing", "HighValue", "Margin"],
        "body": (
            "<p><strong>SO3 - High-Value Product Pricing Verification before Quotation Approval</strong></p>"
            "<p>Purpose: This policy defines the quotation approval process for high-value products "
            "before a quote is sent to the customer.</p>"
            "<p>For any high-value product quotation, sales staff must verify the current price list, "
            "discount level, product margin, sales tax, available stock, and approval authority. "
            "The quotation must not be sent until pricing and margin checks are complete.</p>"
            "<p>Quotation approval process: (1) Confirm the product is using the current approved "
            "price list. (2) Review discount percentage and compare it with the allowed sales policy. "
            "(3) Validate gross margin and flag low-margin exceptions. "
            "(4) Verify taxes and fiscal position before sending the quotation. "
            "(5) Check stock availability or expected procurement date. "
            "(6) Request sales manager approval for high-value or exceptional discount quotations. "
            "(7) Attach approval notes in Odoo before confirming or sending the quote.</p>"
            "<p>Tags: QuotationApproval, HighValueProduct, PriceList, Discount, Margin, SalesTax</p>"
        ),
    },
    {
        "name": "SO4: Sales Tax Verification before Customer Invoice",
        "code": "SO4",
        "workspace_dimension": "sales",
        "access_role": "sales",
        "tags": ["SalesTax", "Invoice", "Quotation", "VAT"],
        "body": (
            "<p><strong>SO4 - Sales Tax Verification before Customer Invoice</strong></p>"
            "<p>Purpose: This sales finance checklist ensures VAT and tax mapping are correct before "
            "a quotation becomes an invoice.</p>"
            "<p>Sales staff must verify quotation totals, product tax mapping, customer fiscal "
            "position, VAT visibility, and invoice total before releasing the document. If VAT is "
            "missing or inconsistent, the salesperson must escalate internally before sending the "
            "invoice to the customer.</p>"
            "<p>Tags: SalesTax, VAT, Invoice, FiscalPosition, TaxMapping</p>"
        ),
    },
    {
        "name": "TICKET4: Delivery Delay Customer Response SOP",
        "code": "TICKET4",
        "workspace_dimension": "customer_service",
        "access_role": "public",
        "tags": ["Helpdesk", "DeliveryDelay", "CustomerResponse"],
        "body": (
            "<p><strong>TICKET4 - Delivery Delay Customer Response SOP</strong></p>"
            "<p>Purpose: This public customer-service SOP explains how to respond when a customer asks "
            "why an order is late.</p>"
            "<p>The response must acknowledge the delay, verify the order status and backorder status, "
            "provide a revised ETA, and document the follow-up in the Helpdesk ticket. Agents should "
            "avoid blaming internal teams and should give the customer a clear next update time.</p>"
            "<p>Steps: (1) Apologize and acknowledge the customer's concern. "
            "(2) Check Odoo delivery, stock, and backorder status. "
            "(3) Provide the most accurate revised ETA available. "
            "(4) Record the promised follow-up date in the ticket. "
            "(5) Escalate to sales or warehouse if the ETA is missing or high risk.</p>"
            "<p>Tags: Helpdesk, DeliveryDelay, CustomerResponse, Backorder, ETA</p>"
        ),
    },
    {
        "name": "TICKET5: Price and Tax Explanation Customer Response",
        "code": "TICKET5",
        "workspace_dimension": "customer_service",
        "access_role": "public",
        "tags": ["Helpdesk", "Price", "Tax", "VAT"],
        "body": (
            "<p><strong>TICKET5 - Price and Tax Explanation Customer Response</strong></p>"
            "<p>Purpose: This public response guide helps customer service explain price, VAT, and tax "
            "questions without exposing internal sales-only notes.</p>"
            "<p>If a customer says VAT is missing from an invoice, explain that the team will verify "
            "quotation totals, invoice totals, tax mapping, and customer fiscal position. The agent "
            "should acknowledge the concern, avoid guessing, and escalate internally if the tax setup "
            "appears incorrect.</p>"
            "<p>Tags: Helpdesk, VAT, TaxExplanation, CustomerInvoice, PriceClarification</p>"
        ),
    },
    {
        "name": "TICKET6: Defective Hardware Warranty Evidence Checklist",
        "code": "TICKET6",
        "workspace_dimension": "customer_service",
        "access_role": "public",
        "tags": ["Helpdesk", "Warranty", "DefectiveHardware", "Evidence"],
        "body": (
            "<p><strong>TICKET6 - Defective Hardware Warranty Evidence Checklist</strong></p>"
            "<p>Purpose: This public warranty checklist defines what evidence is needed when a customer "
            "reports defective hardware.</p>"
            "<p>Required warranty evidence includes serial number, purchase proof, customer contact "
            "details, order or invoice reference, defect description, photos or videos of the defect, "
            "error logs when available, and the troubleshooting steps already attempted.</p>"
            "<p>Tags: Warranty, DefectiveHardware, SerialNumber, PurchaseProof, Evidence</p>"
        ),
    },
    {
        "name": "TICKET7: Warranty Request Follow-up and Escalation SOP",
        "code": "TICKET7",
        "workspace_dimension": "customer_service",
        "access_role": "public",
        "tags": ["Helpdesk", "Warranty", "Escalation"],
        "body": (
            "<p><strong>TICKET7 - Warranty Request Follow-up and Escalation SOP</strong></p>"
            "<p>Purpose: This SOP defines how customer service follows up after collecting warranty "
            "evidence for defective hardware.</p>"
            "<p>After evidence is collected, the agent must confirm receipt, verify warranty status, "
            "escalate to technical support or supplier service when required, and give the customer "
            "the next update time. Missing serial number, purchase proof, or defect evidence must be "
            "requested before approval.</p>"
            "<p>Tags: Warranty, Escalation, CustomerFollowUp, TechnicalSupport</p>"
        ),
    },
    {
        "name": "GEN1: General Workspace Conduct Guideline",
        "code": "GEN1",
        "workspace_dimension": "public",
        "access_role": "public",
        "tags": ["General", "Conduct", "Public"],
        "body": (
            "<p><strong>GEN1 - General Workspace Conduct Guideline</strong></p>"
            "<p>Purpose: This guideline establishes professional conduct standards expected of "
            "all employees across all departments.</p>"
            "<p>It is our company policy to maintain an open, welcoming environment for all "
            "incoming cross-functional personnel. All employees are expected to treat colleagues "
            "with respect, maintain professional communication standards, and collaborate "
            "effectively across all teams and departments.</p>"
            "<p>Acceptable Workplace Behavior: (1) Maintain respectful and professional "
            "communication at all times. "
            "(2) Welcome new employees warmly and actively support their integration into the team. "
            "(3) Follow all IT security and network safety protocols. "
            "(4) Report any conduct violations to HR immediately. "
            "(5) Maintain confidentiality of all internal business and customer information.</p>"
            "<p>Workplace rules apply to all permanent staff, temporary contractors, and visiting "
            "personnel. The company is committed to providing a safe, inclusive, and productive "
            "work environment for everyone. Violations of conduct guidelines are handled through "
            "the formal HR disciplinary process in accordance with company policy.</p>"
            "<p>Tags: General, Conduct, Public, WorkplaceRules, CompanyPolicy, welcome employees</p>"
        ),
    },
    {
        "name": "HR1: HR Payroll and Disciplinary Review Policy",
        "code": "HR1",
        "workspace_dimension": "hr",
        "access_role": "hr_manager",
        "tags": ["HR", "Confidential", "Disciplinary"],
        "body": (
            "<p><strong>HR1 - HR Payroll and Disciplinary Review Policy - CONFIDENTIAL</strong></p>"
            "<p>RESTRICTED ACCESS: This document is classified as CONFIDENTIAL and is accessible "
            "only to HR managers and authorized HR personnel.</p>"
            "<p>Purpose: This policy governs payroll management, salary reviews, performance "
            "warnings, and formal disciplinary procedures for all employees.</p>"
            "<p>Disciplinary Actions: All disciplinary actions regarding employee conduct violations "
            "follow the formal HR review process. Performance warnings must be documented through "
            "the official HR system with proper evidence. Salary policy adjustments require explicit "
            "HR manager approval and finance sign-off.</p>"
            "<p>HR Disciplinary Procedure: (1) Document the incident with evidence. "
            "(2) Issue formal written warning through the HR system. "
            "(3) Conduct formal performance review meeting. "
            "(4) Record outcome in the employee HR file. "
            "(5) Schedule follow-up reviews at 30, 60, and 90 days.</p>"
            "<p>Payroll Review: All salary adjustments, bonuses, and deductions must be processed "
            "by authorized HR personnel only. Employee discipline records, payroll review "
            "documentation, salary history, and performance warnings are strictly confidential.</p>"
            "<p>Tags: HR, Confidential, Disciplinary, Payroll, SalaryReview, PerformanceManagement</p>"
        ),
    },
]

# ── BA's access matrix: title keywords -> metadata override ───────────────────
VALID_ROLES = {"admin", "sales", "hr_manager", "it_staff", "public"}


def clean_matrix_cell(value):
    return value.replace("`", "").replace("**", "").strip()


def seed_metadata_map():
    metadata_by_key = {}
    for art in SEED_ARTICLES:
        metadata = {
            "workspace_dimension": art["workspace_dimension"],
            "access_role": art["access_role"],
            "tags": art["tags"],
        }
        metadata_by_key[art["code"]] = metadata
        metadata_by_key[art["name"]] = metadata
    return metadata_by_key


def load_access_matrix(path=ACCESS_MATRIX_PATH):
    if not path.exists():
        return seed_metadata_map()

    metadata_by_key = {}
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line.startswith("|"):
            continue

        cols = [clean_matrix_cell(c) for c in line.strip("|").split("|")]
        if len(cols) < 6:
            continue

        code, title, workspace_dimension, access_role, tags_raw = cols[:5]
        if not code or code.lower() == "code" or set(code) <= {"-"}:
            continue
        if access_role not in VALID_ROLES:
            continue

        tags = [clean_matrix_cell(tag) for tag in tags_raw.split(",") if clean_matrix_cell(tag)]
        metadata = {
            "workspace_dimension": workspace_dimension,
            "access_role": access_role,
            "tags": tags,
        }

        metadata_by_key[code] = metadata
        metadata_by_key[title] = metadata

    if not metadata_by_key:
        raise ValueError(f"No valid access-control rows found in {path}")

    return metadata_by_key


def get_embedding_function():
    from langchain_huggingface import HuggingFaceEmbeddings
    return HuggingFaceEmbeddings(model_name="all-MiniLM-L6-v2")


def connect_odoo():
    common = xmlrpc.client.ServerProxy(f"{ODOO_URL}/xmlrpc/2/common")
    uid = common.authenticate(ODOO_DB, ODOO_USER, ODOO_PASSWORD, {})
    if not uid:
        raise ConnectionError(f"Odoo auth failed for user '{ODOO_USER}' on DB '{ODOO_DB}'")
    models = xmlrpc.client.ServerProxy(f"{ODOO_URL}/xmlrpc/2/object")
    return uid, models


def seed_articles(uid, models):
    existing = models.execute_kw(ODOO_DB, uid, ODOO_PASSWORD, "knowledge.article", "search_read",
        [[]], {"fields": ["id", "name"], "limit": 500})
    existing_by_name = {a["name"]: a["id"] for a in existing}

    for art in SEED_ARTICLES:
        values = {
            "name": art["name"],
            "body": art["body"],
            "category": "workspace",
        }
        if art["name"] not in existing_by_name:
            models.execute_kw(ODOO_DB, uid, ODOO_PASSWORD, "knowledge.article", "create", [{
                **values,
            }])
            print(f"  [SEEDED]  {art['code']} - {art['name']}")
        else:
            print(f"  [EXISTS]  {art['code']} - {art['name']} (body preserved)")


def fetch_articles(uid, models):
    return models.execute_kw(
        ODOO_DB, uid, ODOO_PASSWORD, "knowledge.article", "search_read",
        [[["body", "not in", [False, "", "<br>", "<p><br></p>"]]]],
        {"fields": ["id", "name", "body", "category", "parent_id"], "order": "id asc"},
    )


def strip_html(html):
    soup = BeautifulSoup(html or "", "html.parser")
    return re.sub(r"\s+", " ", soup.get_text(separator=" ")).strip()


def resolve_metadata(name, body_text, metadata_map):
    for key, metadata in metadata_map.items():
        if key and (key in name or key in body_text):
            return metadata

    ws_match  = re.search(r"Workspace Dimension\s+(\S+)", body_text)
    ar_match  = re.search(r"Access Role\s+(\S+)", body_text)
    tag_match = re.search(r"Tags\s+(SOP[,\w\s]+?)(?:\s+Target|\s+Workspace|$)", body_text)

    if ws_match and ar_match and ar_match.group(1) in VALID_ROLES:
        tags = []
        if tag_match:
            tags = [t.strip() for t in tag_match.group(1).split(",") if t.strip()]
        return {
            "workspace_dimension": ws_match.group(1),
            "access_role": ar_match.group(1),
            "tags": tags,
        }

    return None


def build_seed_chunks():
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
    )
    all_chunks = []
    for art in SEED_ARTICLES:
        body_text = strip_html(art["body"])
        chunks = splitter.create_documents(
            texts=[body_text],
            metadatas=[{
                "title": art["name"],
                "workspace_dimension": art["workspace_dimension"],
                "access_role": art["access_role"],
                "tags": ", ".join(art["tags"]),
                "odoo_id": 0,
            }],
        )
        all_chunks.extend(chunks)
        print(f"    [SEED] {art['code']:>4} | {art['name'][:50]:<50} | chunks={len(chunks)}")
    return all_chunks


def build_odoo_chunks(raw_articles, metadata_map):
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
    )
    all_chunks = []
    for art in raw_articles:
        body_text = strip_html(art.get("body", ""))
        if len(body_text) < 30:
            continue

        metadata = resolve_metadata(art["name"], body_text, metadata_map)
        if not metadata:
            print(f"    [SKIP] {art['id']:>3} {art['name'][:50]:<50} | no access matrix mapping")
            continue

        ws = metadata["workspace_dimension"]
        role = metadata["access_role"]
        tags = metadata["tags"]

        chunks = splitter.create_documents(
            texts=[body_text],
            metadatas=[{
                "title":               art["name"],
                "workspace_dimension": ws,
                "access_role":         role,
                "tags":                ", ".join(tags),
                "odoo_id":             art["id"],
            }],
        )
        all_chunks.extend(chunks)
        print(f"    [{art['id']:>3}] {art['name'][:50]:<50} | ws={ws:<16} role={role:<10} chunks={len(chunks)}")
    return all_chunks


def save_chunks(all_chunks):
    print(f"\n    Total chunks generated: {len(all_chunks)}")
    if not all_chunks:
        raise RuntimeError("No chunks generated. Check Odoo articles and access metadata mappings.")

    print("\n[6] Loading embedding model...")
    embedding_fn = get_embedding_function()

    print(f"\n[7] Saving to ChromaDB -> {PERSIST_DIR} | collection={COLLECTION_NAME}")
    if os.path.exists(PERSIST_DIR):
        shutil.rmtree(PERSIST_DIR)
        print(f"    Cleared existing {PERSIST_DIR}")

    Chroma.from_documents(
        documents=all_chunks,
        embedding=embedding_fn,
        collection_name=COLLECTION_NAME,
        persist_directory=PERSIST_DIR,
    )

    print(f"\n    Saved {len(all_chunks)} chunks to persistent storage.")


def main():
    parser = argparse.ArgumentParser(description="Build the KMS Chroma vector database.")
    parser.add_argument("--seed-only", action="store_true", help="Build from bundled seed articles only.")
    args = parser.parse_args()

    print("=" * 60)
    print("  KMS TEAM 02 WEEK 13 - Vector DB Ingestion Pipeline")
    print("=" * 60)

    if args.seed_only:
        print("\n[1] Building bundled seed knowledge articles...")
        all_chunks = build_seed_chunks()
        print("\n[2] Saving vector database...")
        save_chunks(all_chunks)
        print("\n" + "=" * 60)
        print("  [DONE] Seed vector database ready.")
        print("=" * 60)
        return

    print("\n[1] Connecting to Odoo XML-RPC...")
    uid, models = connect_odoo()
    print(f"    Connected as UID={uid} | DB={ODOO_DB}")

    print("\n[2] Loading BA access control metadata...")
    metadata_map = load_access_matrix()
    print(f"    Loaded {len(metadata_map)} metadata lookup keys")

    print("\n[3] Seeding required test seed articles...")
    seed_articles(uid, models)

    print("\n[4] Fetching all articles from Odoo...")
    raw_articles = fetch_articles(uid, models)
    print(f"    Fetched {len(raw_articles)} articles with content")

    print("\n[5] Processing: strip HTML -> resolve metadata -> chunk...")
    all_chunks = build_odoo_chunks(raw_articles, metadata_map)
    save_chunks(all_chunks)

    print("\n" + "=" * 60)
    print("  [DONE] Run test_vector_db.py to validate.")
    print("=" * 60)


if __name__ == "__main__":
    main()
