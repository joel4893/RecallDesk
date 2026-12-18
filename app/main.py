import logging
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.agent import ServiceUnavailable, generate_customer_brief, respond_to_customer
from app.execution import (
    DEMO_ORDERS,
    get_refund_status,
    request_demo_refund,
    verify_demo_refund,
)
from app.status import check_services

logger = logging.getLogger(__name__)

STATIC_DIR = Path(__file__).resolve().parent / "static"

app = FastAPI(
    title="RecallDesk API",
    description="Memory-powered customer support agent",
    version="0.1.0",
)

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)


class RefundRequest(BaseModel):
    order_id: str = Field(min_length=1, max_length=64)


# HTTP status for each outcome. The response body is unchanged, so clients
# can still read "status" from it. An unrecognised status is a bug in our
# own code, so it maps to 500.
REFUND_STATUS_CODES = {
    "committed": 200,
    "pending_approval": 202,
    "unknown": 202,
    "rejected": 404,
    "denied": 403,
    "error": 502,
}

VERIFY_STATUS_CODES = {
    "confirmed": 200,
    "not_happened": 200,
    "unknown": 202,
    "rejected": 404,
}


@app.get("/", include_in_schema=False)
def desk():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/health")
def health():
    return {"status": "healthy", "service": "RecallDesk"}


@app.get("/demo/services")
def services():
    return check_services()


@app.get("/demo/orders")
def demo_orders():
    return {
        "orders": [
            {
                "order_id": order_id,
                "customer": order["customer"],
                "charge": order["charge"],
                "amount": order["amount"],
                "currency": order["currency"],
            }
            for order_id, order in DEMO_ORDERS.items()
        ],
        "synthetic": True,
    }


@app.post("/chat")
def chat(request: ChatRequest):
    try:
        return respond_to_customer(request.message)

    except ServiceUnavailable as exc:
        # Already logged. The message is fixed text naming the service.
        raise HTTPException(
            status_code=502,
            detail={"service": exc.service, "message": exc.message},
        ) from None

    except Exception:
        # Full details go to the server log, never to the client.
        logger.exception("RecallDesk chat failed")

        raise HTTPException(
            status_code=502,
            detail="Agent processing failed. Check server logs.",
        ) from None


@app.get("/customer-brief")
def customer_brief():
    try:
        return {"brief": generate_customer_brief()}

    except Exception:
        logger.exception("Customer brief generation failed")

        raise HTTPException(
            status_code=502,
            detail="Memory reflection failed. Check server logs.",
        ) from None


@app.post("/demo/refunds/request")
def request_refund(request: RefundRequest):
    try:
        result = request_demo_refund(request.order_id)

    except Exception:
        logger.exception("Demo refund request failed")

        raise HTTPException(
            status_code=502,
            detail="Refund execution failed. Check server logs.",
        ) from None

    status_code = REFUND_STATUS_CODES.get(result.get("status"), 500)
    return JSONResponse(status_code=status_code, content=result)


@app.get("/demo/refunds/{order_id}/verify")
def verify_refund(order_id: str):
    try:
        result = verify_demo_refund(order_id)

    except Exception:
        logger.exception("Refund verification failed")

        raise HTTPException(
            status_code=502,
            detail="Refund verification failed.",
        ) from None

    status_code = VERIFY_STATUS_CODES.get(result.get("status"), 500)
    return JSONResponse(status_code=status_code, content=result)


@app.get("/demo/refunds/{order_id}/status")
def refund_status(order_id: str):
    """Read-only: where a refund stands in Invoke, with its trace stages."""
    try:
        result = get_refund_status(order_id)

    except Exception:
        logger.exception("Refund status lookup failed")

        raise HTTPException(
            status_code=502,
            detail="Refund status lookup failed.",
        ) from None

    # Any state Invoke reports is a successful lookup; only an order that
    # isn't in the demo dataset is an error.
    status_code = 404 if result.get("status") == "rejected" else 200
    return JSONResponse(status_code=status_code, content=result)
