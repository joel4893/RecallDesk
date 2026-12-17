
from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from app.execution import request_demo_refund, verify_demo_refund

from app.agent import (
    respond_to_customer,
    generate_customer_brief,
)

app = FastAPI(
    title="RecallDesk API",
    description="Memory-powered customer support agent",
    version="0.1.0",
)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)


class RefundRequest(BaseModel):
    order_id: str = Field(min_length=1, max_length=64)


@app.get("/health")
def health():
    return {"status": "healthy", "service": "RecallDesk"}


@app.post("/chat")
def chat(request: ChatRequest):
    try:
        return respond_to_customer(request.message)

    except Exception:
        # Log the actual exception server-side.
        import logging
        logging.exception("RecallDesk chat failed")

        raise HTTPException(
            status_code=502,
            detail="Agent processing failed. Check server logs.",
        )


@app.get("/customer-brief")
def customer_brief():
    try:
        return {
            "brief": generate_customer_brief()
        }

    except Exception:
        import logging
        logging.exception("Customer brief generation failed")

        raise HTTPException(
            status_code=502,
            detail="Memory reflection failed. Check server logs.",
        )


# HTTP status for each refund outcome. The response body is unchanged,
# so clients can still read "status" from it.
REFUND_STATUS_CODES = {
    "committed": 200,
    "pending_approval": 202,
    "unknown": 202,
    "rejected": 404,
    "denied": 403,
    "error": 502,
}


@app.post("/demo/refunds/request")
def request_refund(request: RefundRequest):
    try:
        result = request_demo_refund(request.order_id)

    except Exception:
        import logging
        logging.exception("Demo refund request failed")

        raise HTTPException(
            status_code=502,
            detail="Refund execution failed. Check server logs.",
        )

    # An unrecognised status is a bug in our own code, so treat it as a 500.
    status_code = REFUND_STATUS_CODES.get(result.get("status"), 500)
    return JSONResponse(status_code=status_code, content=result)


@app.get("/demo/refunds/{order_id}/verify")
def verify_refund(order_id: str):
    try:
        result = verify_demo_refund(order_id)

    except Exception:
        import logging
        logging.exception("Refund verification failed")

        raise HTTPException(
            status_code=502,
            detail="Refund verification failed.",
        )

    status_code = {
        "confirmed": 200,
        "not_happened": 200,
        "unknown": 202,
        "rejected": 404,
    }.get(result.get("status"), 500)

    return JSONResponse(
        status_code=status_code,
        content=result,
    )
