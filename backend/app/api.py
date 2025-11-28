from fastapi import APIRouter, HTTPException
from uuid import uuid4
from app.models import (
    StartRequest, GraphResponse, ResumeRequest, EscalationResponse,
    PendingRequestSummary, RequestHistoryItem, KnowledgeEntry
)
from app.graph import graph
from app.database import db

router = APIRouter()


def run_graph_and_response(input_state, config):
    result = graph.invoke(input_state, config)
    state = graph.get_state(config)
    next_nodes = state.next
    thread_id = config["configurable"]["thread_id"]

    escalation_id = None
    run_status = "finished"
    assistant_message = result.get("assistant_response")
    supervisor_help_text = "Let me check with my supervisor and get back to you."

    if result.get("should_escalate", False):
        customer_id = result.get("customer_id", f"customer_{uuid4()}")
        customer_phone = result.get("customer_phone")
        question = result.get("human_request", "")
        ai_response = result.get("assistant_response")

        escalation_id = db.create_escalation(
            thread_id=thread_id,
            customer_id=customer_id,
            customer_phone=customer_phone,
            question=question,
            ai_response=ai_response
        )
        run_status = "escalated"
        assistant_message = supervisor_help_text
        print(f"[ESCALATION] Request escalated to supervisor: {escalation_id}")
        print(f"[SUPERVISOR-ALERT] Hey, I need help answering '{question}'.")
        if customer_phone:
            print(f"[CALLER-NOTIFY] Texting {customer_phone}: {supervisor_help_text}")
    elif next_nodes and "human_feedback" in next_nodes:
        run_status = "user_feedback"
    elif run_status == "finished" and not assistant_message:
        assistant_message = supervisor_help_text

    return GraphResponse(
        thread_id=thread_id,
        run_status=run_status,
        assistant_response=assistant_message,
        escalation_id=escalation_id
    )


@router.post("/graph/start", response_model=GraphResponse)
def start_graph(request: StartRequest):
    thread_id = str(uuid4())
    config = {"configurable": {"thread_id": thread_id}}
    initial_state = {
        "human_request": request.human_request,
        "customer_id": request.customer_id or f"customer_{uuid4()}",
        "customer_phone": request.customer_phone
    }

    return run_graph_and_response(initial_state, config)


@router.post("/graph/resume", response_model=GraphResponse)
def resume_graph(request: ResumeRequest):
    config = {"configurable": {"thread_id": request.thread_id}}
    state = {"status": request.review_action}
    if request.human_comment is not None:
        state["human_comment"] = request.human_comment
    print(f"State to update: {state}")
    graph.update_state(config, state)

    return run_graph_and_response(None, config)


# --- Escalation & Supervisor Endpoints ---

@router.get("/supervisor/pending", response_model=list[PendingRequestSummary])
def get_pending_requests():
    return db.get_pending_escalations()


@router.get("/supervisor/history", response_model=list[RequestHistoryItem])
def get_request_history():
    return db.get_escalation_history()


@router.get("/supervisor/request/{escalation_id}")
def get_escalation_details(escalation_id: str):
    escalation = db.get_escalation(escalation_id)
    if not escalation:
        raise HTTPException(status_code=404, detail="Escalation not found")
    return escalation


@router.post("/supervisor/resolve/{escalation_id}")
def resolve_escalation(escalation_id: str, response: EscalationResponse):
    if not db.resolve_escalation(escalation_id, response.supervisor_response, "supervisor_1"):
        raise HTTPException(status_code=404, detail="Escalation not found")
    
    escalation = db.get_escalation(escalation_id)
    
    db.add_knowledge_entry(
        question=escalation["question"],
        answer=response.supervisor_response,
        category="learned",
        source="escalation",
        verified=True,
        confidence=response.confidence or 0.95
    )
    
    print(f"[FOLLOW-UP] Texting customer {escalation['customer_id']}: {response.supervisor_response}")
    
    return {"status": "resolved", "message": "Customer will be notified of the answer"}


# --- Knowledge Base Endpoints ---

@router.get("/knowledge/all", response_model=list[dict])
def get_knowledge_base():
    return db.get_all_knowledge_entries()


@router.get("/knowledge/search")
def search_knowledge(query: str):
    return db.search_knowledge_base(query)


@router.post("/knowledge/verify/{entry_id}")
def verify_entry(entry_id: str):
    if db.verify_knowledge_entry(entry_id):
        return {"status": "verified"}
    raise HTTPException(status_code=404, detail="Entry not found")
