from datetime import datetime
from uuid import uuid4
from typing import Optional, List, Dict
from app.models import (
    EscalationRequest, KnowledgeEntry, PendingRequestSummary, RequestHistoryItem
)

class Database:
    def __init__(self):
        self.escalations: Dict[str, dict] = {}
        self.knowledge_base: Dict[str, dict] = {}
        self.supervisors: Dict[str, dict] = {}
        self.customer_map: Dict[str, str] = {}
        
    # --- Escalation Management ---
    def create_escalation(
        self, 
        thread_id: str, 
        customer_id: str, 
        customer_phone: Optional[str],
        question: str,
        ai_response: Optional[str] = None
    ) -> str:
        escalation_id = str(uuid4())
        self.escalations[escalation_id] = {
            "id": escalation_id,
            "thread_id": thread_id,
            "customer_id": customer_id,
            "customer_phone": customer_phone,
            "question": question,
            "ai_response": ai_response,
            "status": "pending",
            "created_at": datetime.now(),
            "resolved_at": None,
            "supervisor_response": None,
            "supervisor_id": None,
            "priority": "high" if not ai_response else "medium"
        }
        self.customer_map[customer_id] = escalation_id
        return escalation_id
    
    def get_escalation(self, escalation_id: str) -> Optional[dict]:
        return self.escalations.get(escalation_id)
    
    def resolve_escalation(
        self, 
        escalation_id: str, 
        supervisor_response: str,
        supervisor_id: str
    ) -> bool:
        if escalation_id not in self.escalations:
            return False
        
        self.escalations[escalation_id].update({
            "status": "resolved",
            "supervisor_response": supervisor_response,
            "supervisor_id": supervisor_id,
            "resolved_at": datetime.now()
        })
        return True
    
    def get_pending_escalations(self) -> List[PendingRequestSummary]:
        pending = []
        for esc_id, esc in self.escalations.items():
            if esc["status"] == "pending":
                pending.append(PendingRequestSummary(
                    id=esc_id,
                    customer_id=esc["customer_id"],
                    question=esc["question"],
                    created_at=esc["created_at"],
                    priority=esc.get("priority", "medium")
                ))
        return sorted(pending, key=lambda x: x.created_at)
    
    def get_escalation_history(self) -> List[RequestHistoryItem]:
        history = []
        for esc_id, esc in self.escalations.items():
            if esc["status"] in ["resolved", "unresolved"]:
                history.append(RequestHistoryItem(
                    id=esc_id,
                    customer_id=esc["customer_id"],
                    question=esc["question"],
                    response=esc.get("supervisor_response"),
                    status=esc["status"],
                    created_at=esc["created_at"],
                    resolved_at=esc.get("resolved_at")
                ))
        return sorted(history, key=lambda x: x.created_at, reverse=True)
    
    # --- Knowledge Base Management ---
    def add_knowledge_entry(
        self,
        question: str,
        answer: str,
        category: str = "general",
        source: str = "escalation",
        verified: bool = False,
        confidence: float = 0.8
    ) -> str:
        entry_id = str(uuid4())
        now = datetime.now()
        self.knowledge_base[entry_id] = {
            "id": entry_id,
            "question": question,
            "answer": answer,
            "category": category,
            "confidence": confidence,
            "created_at": now,
            "updated_at": now,
            "source": source,
            "verified": verified
        }
        return entry_id
    
    def get_knowledge_entry(self, entry_id: str) -> Optional[dict]:
        return self.knowledge_base.get(entry_id)
    
    def search_knowledge_base(self, query: str) -> List[dict]:
        results = []
        query_lower = query.lower()
        for entry in self.knowledge_base.values():
            if query_lower in entry["question"].lower() or query_lower in entry["answer"].lower():
                results.append(entry)
        return sorted(results, key=lambda x: x["confidence"], reverse=True)
    
    def get_all_knowledge_entries(self) -> List[dict]:
        return list(self.knowledge_base.values())
    
    def verify_knowledge_entry(self, entry_id: str) -> bool:
        if entry_id not in self.knowledge_base:
            return False
        self.knowledge_base[entry_id]["verified"] = True
        self.knowledge_base[entry_id]["updated_at"] = datetime.now()
        return True
    
    # --- Supervisor Management ---
    def register_supervisor(self, supervisor_id: str, name: str, email: str) -> bool:
        if supervisor_id not in self.supervisors:
            self.supervisors[supervisor_id] = {
                "id": supervisor_id,
                "name": name,
                "email": email,
                "registered_at": datetime.now(),
                "responses_count": 0
            }
            return True
        return False
    
    def get_supervisor(self, supervisor_id: str) -> Optional[dict]:
        return self.supervisors.get(supervisor_id)
    
    def get_all_supervisors(self) -> List[dict]:
        return list(self.supervisors.values())

# Global database instance
db = Database()
