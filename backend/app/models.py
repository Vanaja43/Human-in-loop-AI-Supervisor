from pydantic import BaseModel
from typing import Optional, List
from typing import Literal
from datetime import datetime

# --- Start Graph Run ---
class StartRequest(BaseModel):
    human_request: str
    customer_id: Optional[str] = None
    customer_phone: Optional[str] = None

# --- Resume Paused Graph Run ---
class ResumeRequest(BaseModel):
    thread_id: str
    review_action: Literal["approved", "feedback"]
    human_comment: Optional[str] = None

# --- Minimal API Response ---
class GraphResponse(BaseModel):
    thread_id: str
    run_status: Literal["finished", "user_feedback", "escalated"]
    assistant_response: Optional[str] = None
    escalation_id: Optional[str] = None

# --- Escalation Request ---
class EscalationRequest(BaseModel):
    id: str
    thread_id: str
    customer_id: str
    customer_phone: Optional[str]
    question: str
    ai_response: Optional[str]
    status: Literal["pending", "resolved", "unresolved"]
    created_at: datetime
    resolved_at: Optional[datetime] = None
    supervisor_response: Optional[str] = None
    supervisor_id: Optional[str] = None

class EscalationResponse(BaseModel):
    escalation_id: str
    supervisor_response: str
    confidence: Optional[float] = None

# --- Knowledge Base Entry ---
class KnowledgeEntry(BaseModel):
    id: str
    question: str
    answer: str
    category: str
    confidence: float
    created_at: datetime
    updated_at: datetime
    source: Literal["escalation", "manual", "training"]
    verified: bool

class KnowledgeEntryResponse(BaseModel):
    question: str
    answer: str
    category: str

# --- Supervisor Dashboard Models ---
class PendingRequestSummary(BaseModel):
    id: str
    customer_id: str
    question: str
    created_at: datetime
    priority: Literal["high", "medium", "low"]

class RequestHistoryItem(BaseModel):
    id: str
    customer_id: str
    question: str
    response: Optional[str]
    status: Literal["resolved", "unresolved"]
    created_at: datetime
    resolved_at: Optional[datetime]
