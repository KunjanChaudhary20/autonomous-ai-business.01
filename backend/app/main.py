from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from app.core.config import get_settings
from app.schemas.common import HealthResponse
from app.integrations.shopify import router as shopify_router

settings = get_settings()
app = FastAPI(title=settings.app_name, version="0.3.0")
app.include_router(shopify_router)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
)


class SupportDraftRequest(BaseModel):
    customer_message: str = Field(min_length=5, max_length=4000)
    customer_name: str = Field(default="there", max_length=100)


class SupportDraftResponse(BaseModel):
    agent: str = "customer-support"
    category: str
    priority: str
    summary: str
    draft_reply: str
    requires_human_approval: bool = True
    mode: str = "rule-based-demo"


def create_support_draft(message: str, customer_name: str) -> SupportDraftResponse:
    text = message.lower()
    if any(word in text for word in ("refund", "return", "money back", "cancel")):
        category = "Refund or cancellation"
        priority = "high"
        reply = (
            f"Hi {customer_name}, thanks for contacting us. I'm sorry this has been "
            "frustrating. We can review your refund or cancellation request. Please share "
            "your order or invoice number and the purchase date so our team can check the "
            "applicable policy and update you. No refund has been initiated."
        )
    elif any(word in text for word in ("late", "delay", "delivery", "tracking", "where is")):
        category = "Delivery or order status"
        priority = "normal"
        reply = (
            f"Hi {customer_name}, thanks for reaching out. I'm sorry your order hasn't "
            "arrived as expected. Please share your order number and delivery postcode so "
            "our team can check the latest status and get back to you."
        )
    elif any(word in text for word in ("broken", "damaged", "not working", "defect", "fault")):
        category = "Damaged or faulty product"
        priority = "high"
        reply = (
            f"Hi {customer_name}, I'm sorry to hear there is a problem with the product. "
            "Please share your order number and, if possible, a brief description or photo "
            "of the issue. Our team will review the details and advise on the next steps."
        )
    else:
        category = "General enquiry"
        priority = "normal"
        reply = (
            f"Hi {customer_name}, thanks for contacting us. We would be happy to help. "
            "Could you please share a little more detail about your question, along with "
            "any relevant order or reference number? Our team will review it and respond."
        )

    summary = "Customer is asking about " + category.lower() + "."
    return SupportDraftResponse(
        category=category,
        priority=priority,
        summary=summary,
        draft_reply=reply,
    )


class AgentRunRequest(BaseModel):
    input_text: str = Field(min_length=3, max_length=8000)


class AgentRunResponse(BaseModel):
    agent: str
    title: str
    summary: str
    findings: list[str]
    recommendations: list[str]
    requires_human_approval: bool = True
    mode: str = "rule-based-demo"


def run_demo_agent(agent: str, raw: str) -> AgentRunResponse:
    lines = [line.strip() for line in raw.splitlines() if line.strip()]
    text = raw.lower()
    if agent == "finance":
        income = expense = 0.0
        parsed = 0
        for line in lines:
            parts = [part.strip() for part in line.replace("|", ",").split(",")]
            if len(parts) < 2:
                continue
            try:
                amount = abs(float(parts[-1].replace("₹", "").replace("$", "").replace(",", "")))
            except ValueError:
                continue
            kind = " ".join(parts[:-1]).lower()
            if any(w in kind for w in ("income", "sale", "revenue", "credit")):
                income += amount
            elif any(w in kind for w in ("expense", "cost", "purchase", "debit")):
                expense += amount
            else:
                continue
            parsed += 1
        findings = [f"Parsed {parsed} transaction line(s).", f"Income total: {income:,.2f}.", f"Expense total: {expense:,.2f}.", f"Net: {income-expense:,.2f}."] if parsed else ["No structured transactions could be parsed."]
        recommendations = ["Verify entries against invoices and bank records.", "Have an authorized person review totals before financial decisions."] if parsed else ["Use one line per entry, e.g. income,Sales,1500 or expense,Packaging,250."]
        title = "Finance overview"
    elif agent == "business-analyst":
        words = [w for w in ("sales", "revenue", "cost", "customer", "inventory", "profit", "growth", "decline") if w in text]
        findings = [f"Received {len(lines)} data line(s) and {len(raw.split())} word(s).", "Live business databases are not connected.", "Topics detected: " + (", ".join(words) if words else "No common business metric keywords") + "."]
        recommendations = ["Provide dated numeric metrics for comparison.", "Validate trends against source records before acting."]
        title = "Business analysis"
    elif agent == "task-management":
        urgent = [x for x in lines if any(w in x.lower() for w in ("urgent", "asap", "today", "overdue", "critical", "blocked"))]
        normal = [x for x in lines if x not in urgent]
        findings = [f"Tasks detected: {len(lines)}.", f"High-priority suggestions: {len(urgent)}.", f"Normal-priority suggestions: {len(normal)}."]
        recommendations = ["Start with: " + x for x in urgent[:5]] + ["Then schedule: " + x for x in normal[:5]] + ["Confirm owners, deadlines and dependencies."]
        title = "Task plan"
    else:
        risky = [w for w in ("delete", "transfer", "payment", "refund", "password", "credential", "admin", "export", "personal data", "disable", "permission") if w in text]
        findings = ["Proposed action received for review.", "Potential risk indicators: " + (", ".join(risky) if risky else "No common high-risk keywords detected") + "."]
        recommendations = ["Verify requester identity and authorization.", "Check company policy and applicable law.", "Require human approval before sensitive or irreversible actions."]
        title = "Security and compliance review"
    return AgentRunResponse(agent=agent, title=title, summary=findings[0], findings=findings, recommendations=recommendations)


@app.post("/api/agents/{agent}/run", response_model=AgentRunResponse, tags=["agents"])
async def run_agent(agent: str, request: AgentRunRequest) -> AgentRunResponse:
    """Run a deterministic demo workflow; it does not modify external systems."""
    if agent not in {"finance", "business-analyst", "task-management", "security-compliance"}:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Agent not found")
    return run_demo_agent(agent, request.input_text)


@app.get("/", tags=["operations"])
async def root() -> dict[str, str]:
    return {
        "name": settings.app_name,
        "message": "AABOP API scaffold is running.",
        "docs": "/docs",
        "health": "/health",
    }


@app.get("/health", response_model=HealthResponse, tags=["operations"])
async def health() -> HealthResponse:
    return HealthResponse(status="ok", service=settings.app_name)


@app.get("/ready", response_model=HealthResponse, tags=["operations"])
async def ready() -> HealthResponse:
    return HealthResponse(status="ready", service=settings.app_name)


@app.post(
    "/api/agents/customer-support/draft",
    response_model=SupportDraftResponse,
    tags=["customer-support"],
)
async def draft_customer_support_reply(
    request: SupportDraftRequest,
) -> SupportDraftResponse:
    """Create a safe demo reply draft; this endpoint never sends a customer message."""
    return create_support_draft(request.customer_message, request.customer_name.strip() or "there")
