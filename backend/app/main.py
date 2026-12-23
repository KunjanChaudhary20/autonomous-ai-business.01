from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from app.core.config import get_settings
from app.schemas.common import HealthResponse

settings = get_settings()
app = FastAPI(title=settings.app_name, version="0.2.0")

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
