from typing import Literal, Optional
from langgraph.graph import StateGraph, MessagesState, START, END
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.checkpoint.memory import MemorySaver
import json

# --- Model Definition ---
# OpenAI API key configured in .env file
model = ChatOpenAI(model="gpt-4o-mini")

ESCALATION_KEYWORDS = [
    "i don't know",
    "unclear",
    "not sure",
    "unable to",
    "help needed",
    "escalate",
    "supervisor",
    "complicated"
]

# --- Graph State Definition ---
class DraftReviewState(MessagesState):
    human_request: str
    customer_id: Optional[str]
    customer_phone: Optional[str]
    human_comment: Optional[str]
    status: Literal["approved", "feedback", "escalated"]
    assistant_response: str
    should_escalate: bool = False
    confidence_score: float = 0.8


def detect_escalation(response_text: str) -> tuple[bool, float]:
    response_lower = response_text.lower()
    
    for keyword in ESCALATION_KEYWORDS:
        if keyword in response_lower:
            return True, 0.4
    
    if any(phrase in response_lower for phrase in ["i'm not sure", "i'm unsure", "uncertain"]):
        return True, 0.5
    
    if "i don't have" in response_lower or "i cannot" in response_lower:
        return True, 0.6
        
    return False, 0.85

# --- Graph Nodes Definition ---
def assistant_draft(state: DraftReviewState) -> DraftReviewState:
    user_message = HumanMessage(content=state["human_request"])
    status = state.get("status", "approved")

    if (status == "feedback" and state.get("human_comment")):
        human_comment = HumanMessage(content=state["human_comment"])

        system_message = SystemMessage(content=(f"""
        You are an AI assistant revising your previous draft. Carefully review the human's 
        feedback and update your reply accordingly. Address all comments, corrections, 
        or suggestions provided by the human. Ensure your revised response fully 
        integrates the feedback, improves clarity, and resolves any issues raised.
        """))

        messages = [user_message] + state["messages"] + [system_message, human_comment]
        all_messages = state["messages"] + [human_comment]

    else:
        system_message = SystemMessage(content=("""
        You are an AI assistant for a business (e.g., a salon). Your goal is to fully understand 
        and fulfill the user's request by preparing a relevant, clear, and helpful draft reply. 
        Focus on addressing the user's needs directly and comprehensively. If you don't know 
        something, be honest about it.
        """))
        messages = [system_message, user_message]
        all_messages = state["messages"]
    
    response = model.invoke(messages)
    all_messages = all_messages + [response]
    
    should_escalate, confidence = detect_escalation(response.content)

    return {
        **state,
        "messages": all_messages,
        "assistant_response": response.content,
        "should_escalate": should_escalate,
        "confidence_score": confidence
    }


def human_feedback(state: DraftReviewState):
    pass


def escalation_node(state: DraftReviewState) -> DraftReviewState:
    return {
        **state,
        "status": "escalated"
    }


def assistant_finalize(state: DraftReviewState) -> DraftReviewState:
    system_message = """
    You are an AI assistant. The user has approved your draft. Carefully 
    review your reply and make any final improvements to clarity, tone, and 
    completeness. Ensure the response is polished, professional, and ready 
    to be delivered as the final answer.
    """
    messages = [system_message] + state["messages"]
    response = model.invoke(messages)

    all_messages = state['messages'] + [response]

    return {
        **state,
        "messages": all_messages,
        "assistant_response": response.content
    }
    

# --- Router Functions ---
def draft_router(state: DraftReviewState) -> str:
    if state.get("should_escalate", False):
        return "escalation_node"
    return "human_feedback"

def feedback_router(state: DraftReviewState) -> str:
    if state['status'] == 'approved':
        return 'assistant_finalize'
    elif state['status'] == 'escalated':
        return 'escalation_node'
    else:
        return 'assistant_draft'

# --- Graph Construction ---
builder = StateGraph(DraftReviewState)

builder.add_node('assistant_draft', assistant_draft)
builder.add_node('human_feedback', human_feedback)
builder.add_node('escalation_node', escalation_node)
builder.add_node('assistant_finalize', assistant_finalize)

builder.add_edge(START, 'assistant_draft')
builder.add_conditional_edges('assistant_draft', draft_router, 
    {'human_feedback': 'human_feedback', 'escalation_node': 'escalation_node'})
builder.add_conditional_edges('human_feedback', feedback_router, 
    {'assistant_finalize': 'assistant_finalize', 'assistant_draft': 'assistant_draft', 'escalation_node': 'escalation_node'})
builder.add_edge('escalation_node', END)
builder.add_edge('assistant_finalize', END)

memory = MemorySaver()
graph = builder.compile(interrupt_before=["human_feedback"], checkpointer=memory)

# --- Exports ---
__all__ = ["graph", "DraftReviewState"]
