# Customer Support Ticket Triage AI Agent

An AI-powered customer support system for an e-commerce business. It classifies customer tickets, retrieves answers from a knowledge base, checks order and refund information, generates support reply drafts, and escalates unsupported questions to human support agents.

## 1. Project Overview

This project demonstrates how AI and automation can improve customer support operations.

The system supports three roles:

- **Customer:** Submit support questions, check orders, ask about refunds, and interact with the AI assistant.
- **Support Agent:** View assigned tickets, classify tickets, prepare and edit AI-generated replies, and approve eligible refund requests.
- **Support Lead:** Monitor support tickets and review high-value refund requests.

The application uses a human-in-the-loop approach. AI can assist with decisions, but approval-sensitive actions remain under staff control.

## 2. Technology Stack

| Component | Technology |
|---|---|
| Backend | Python, FastAPI |
| Frontend | HTML, CSS, JavaScript, Jinja2 |
| Database | PostgreSQL |
| Vector Search | pgvector |
| ORM | SQLAlchemy |
| Database Migrations | Alembic |
| AI Chat Model | Ollama |
| Embedding Model | nomic-embed-text |
| Authentication | JWT, Argon2 |
| Automation | n8n |
| Testing | pytest |
| Code Quality | Ruff |
| API Documentation | Swagger / OpenAPI |

## 3. Architecture

```text
Customer / Support Agent / Support Lead
                  |
                  v
           Jinja2 Web UI
                  |
                  v
             FastAPI
                  |
       +----------+-----------+
       |          |           |
       v          v           v
   Ticket       AI Agent    Refund
  Management  Orchestrator  Management
       |          |           |
       |          +-----+-----+
       |                |
       |          Knowledge Base
       |          RAG + pgvector
       |                |
       +----------------+
                |
                v
            PostgreSQL
                |
                v
          Audit Logging

        FastAPI Workflow Events
                |
                v
               n8n
```

## 4. Main Features

### Ticket Management
- Create and manage support tickets.
- Classify ticket intent, urgency, and sentiment.
- View tickets based on user role and access permissions.
- Escalate questions that the knowledge base cannot answer reliably.

### AI Customer Support Assistant
- Understand customer questions.
- Retrieve relevant order information.
- Check refund eligibility.
- Answer help-related questions using the knowledge base.
- Escalate unsupported questions by creating a support ticket.

### Knowledge Base and RAG
- Store help-center articles in Markdown format.
- Extract and split article content into semantic chunks.
- Generate embeddings using Ollama.
- Store embeddings in PostgreSQL using pgvector.
- Retrieve relevant information using vector similarity search.
- Include knowledge-base citations in AI responses.

### Order Management
- Create and retrieve order information.
- Provide order details to authorized users.
- Restrict customers to their own orders.

### Refund Management
- Check refund eligibility using defined business rules.
- Create refund requests.
- Support agent and support lead approval workflows.
- Enforce the support agent approval limit.
- Require support lead approval for higher-value refunds.

**Note:** Refund approval is implemented, but actual payment processing and money transfers are not implemented.

### AI Reply Assistant
- Generate support reply drafts.
- Allow support staff to edit drafts.
- Approve and record replies.
- Keep approval separate from actual email delivery.

### Authentication and Authorization
- JWT-based authentication.
- Password hashing using Argon2.
- Role-based access control.
- Customer, support agent, and support lead permissions.
- Ticket, order, and refund access restrictions.

### Audit Logging
- Record important system activities.
- Track refund and approval-related actions.

### n8n Automation
- Receive workflow events through a webhook.
- Identify urgent ticket classification events.
- Identify high-value refund request events.
- Prepare notification data using n8n workflow nodes.

**Note:** The current n8n workflow prepares notification data. Actual email, SMS, or Slack delivery is not configured.

## 5. Project Structure

```text
customer-support-ai/
│
├── alembic/
│   └── versions/
│
├── app/
│   ├── api/
│   ├── core/
│   ├── infrastructure/
│   │   └── database/
│   ├── modules/
│   │   ├── agent/
│   │   ├── approvals/
│   │   ├── knowledge/
│   │   ├── orders/
│   │   ├── refunds/
│   │   ├── tickets/
│   │   └── users/
│   ├── services/
│   ├── web/
│   ├── templates/
│   ├── static/
│   └── main.py
│
├── data/
│   └── knowledge_base/
│       ├── accounts/
│       ├── orders/
│       ├── payments/
│       ├── refunds/
│       ├── shipping/
│       └── support/
│
├── scripts/
│   ├── ingest_knowledge.py
│   ├── set_user_password.py
│   └── verify_knowledge_ingestion.py
│
├── tests/
│   └── unit/
│
├── .env.example
├── .gitignore
├── alembic.ini
├── docker-compose.yml
├── pyproject.toml
├── requirements.txt
└── README.md
```

## 6. Prerequisites

Install the following before running the application:

- Python 3.12
- Docker and Docker Compose
- Ollama
- Git (optional)

## 7. Installation and Setup

### Step 1: Clone the repository

```bash
git clone <your-repository-url>
cd customer-support-ai
```

If you already have the project locally, navigate to its folder instead.

### Step 2: Create and activate a virtual environment

```bash
python3.12 -m venv venv
source venv/bin/activate
```

### Step 3: Install dependencies

```bash
pip install -r requirements.txt
```

### Step 4: Configure environment variables

Create a `.env` file in the project root using `.env.example` as a reference.

For the local Ollama setup, configure the relevant settings:

```env
APP_NAME=Customer Support AI
APP_ENV=development
DEBUG=true

DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/customer_support

LLM_PROVIDER=ollama
OLLAMA_CHAT_MODEL=qwen3.5:2b
OLLAMA_BASE_URL=http://localhost:11434
LLM_TIMEOUT_SECONDS=60

EMBEDDING_PROVIDER=ollama
EMBEDDING_MODEL=nomic-embed-text:latest
EMBEDDING_DIMENSIONS=768

JWT_SECRET_KEY=replace-with-a-strong-random-secret
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30

AGENT_REFUND_LIMIT=5000

N8N_WEBHOOK_URL=http://localhost:5678/webhook/customer-support-events
N8N_WEBHOOK_TIMEOUT=10

LOG_LEVEL=INFO
```

Use a strong, unique secret for `JWT_SECRET_KEY`. Never commit `.env` or expose credentials.

### Step 5: Start PostgreSQL

```bash
docker compose up -d
```

This starts PostgreSQL with the pgvector extension.

### Step 6: Start Ollama and download models

Make sure Ollama is running, then execute:

```bash
ollama pull qwen3.5:2b
ollama pull nomic-embed-text
```

### Step 7: Run database migrations

```bash
alembic upgrade head
```

### Step 8: Ingest knowledge-base articles

```bash
python scripts/ingest_knowledge.py
```

Verify ingestion:

```bash
python scripts/verify_knowledge_ingestion.py
```

### Step 9: Start the application

```bash
uvicorn app.main:app --reload
```

## 8. Application URLs

| Page | URL |
|---|---|
| Application | http://localhost:8000 |
| Login | http://localhost:8000/login |
| API Documentation | http://localhost:8000/docs |
| Health Check | http://localhost:8000/health |
| n8n | http://localhost:5678 |

## 9. Testing

Run the complete test suite:

```bash
pytest -v
```

Run code-quality checks:

```bash
ruff check app/ tests/
```

The project has passed the implemented automated test suite, including 120 tests at the latest recorded validation.

## 10. Important Demo Scenarios

The application supports demonstrations of the following scenarios:

1. Customer asks about a delayed order.
2. Customer asks whether an order is eligible for a refund.
3. Support agent attempts to approve a high-value refund and is blocked.
4. Support lead reviews and approves a high-value refund.
5. Customer asks about a question not covered by the knowledge base.
6. The AI assistant creates an escalation ticket for human support.
7. Support staff generate, edit, and approve an AI reply draft.
8. Customers cannot access another customer's order or ticket information.

## 11. Current Implementation Limitations

- Actual payment refunds and money transfers are not implemented.
- Approved reply drafts are recorded but are not automatically emailed to customers.
- n8n prepares notification data but does not currently send real notifications.
- Production deployment requires HTTPS and additional security hardening, including CSRF protection for cookie-authenticated state-changing requests.
- The vector retrieval similarity threshold is a starting configuration and requires calibration against a larger evaluation dataset.

## 12. Future Enhancements

- Integrate real email and notification services.
- Connect to a payment gateway for refund processing.
- Add production-grade deployment and monitoring.
- Improve RAG evaluation and retrieval accuracy.
- Add reporting dashboards and support analytics.
- Add additional integration workflows.

## 13. Project Objective

The objective of this project is to demonstrate an end-to-end AI-assisted customer support platform combining ticket triage, retrieval-augmented generation, order and refund workflows, role-based access control, human approval, audit logging, and workflow automation.

The system is designed to reduce repetitive support work while keeping important customer-service decisions controlled and auditable.