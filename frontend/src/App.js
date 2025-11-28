import React, { useState, useRef, useEffect } from "react";
import AssistantService from "./AssistantService";
import ReactMarkdown from "react-markdown";
import "./App.css";

const App = () => {
  const [activeTab, setActiveTab] = useState("customer");
  const [supervisorTab, setSupervisorTab] = useState("pending");
  const [uiState, setUiState] = useState("idle");
  const [question, setQuestion] = useState("");
  const [assistantResponse, setAssistantResponse] = useState("");
  const [feedback, setFeedback] = useState("");
  const [threadId, setThreadId] = useState(null);
  const [history, setHistory] = useState([]);
  const [escalationId, setEscalationId] = useState(null);
  const [isDarkMode, setIsDarkMode] = useState(false);

  const [pendingRequests, setPendingRequests] = useState([]);
  const [supervisorHistory, setSupervisorHistory] = useState([]);
  const [knowledgeBase, setKnowledgeBase] = useState([]);
  const [selectedRequest, setSelectedRequest] = useState(null);
  const [supervisorResponse, setSupervisorResponse] = useState("");
  const [confidence, setConfidence] = useState(0.95);
  const [supervisorLoading, setSupervisorLoading] = useState(false);
  const [message, setMessage] = useState("");

  const feedbackInputRef = useRef(null);
  const API_BASE = "http://localhost:8000";

  useEffect(() => {
    if (uiState === "feedback_form" && feedbackInputRef.current) {
      feedbackInputRef.current.focus();
    }
  }, [uiState]);

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", isDarkMode ? "dark" : "light");
  }, [isDarkMode]);

  useEffect(() => {
    if (activeTab === "supervisor") {
      loadSupervisorData();
      const interval = setInterval(loadSupervisorData, 5000);
      return () => clearInterval(interval);
    }
  }, [activeTab]);

  const loadSupervisorData = async () => {
    try {
      const [pending, hist, kb] = await Promise.all([
        fetch(`${API_BASE}/supervisor/pending`).then((r) => r.json()),
        fetch(`${API_BASE}/supervisor/history`).then((r) => r.json()),
        fetch(`${API_BASE}/knowledge/all`).then((r) => r.json()),
      ]);
      setPendingRequests(pending);
      setSupervisorHistory(hist);
      setKnowledgeBase(kb);
    } catch (err) {
      console.error("Failed to load supervisor data:", err);
    }
  };

  const toggleTheme = () => {
    setIsDarkMode(!isDarkMode);
  };

  const handleStart = async () => {
    setUiState("waiting");
    setHistory([
      { role: "user", content: question },
      { role: "assistant", content: null },
    ]);
    try {
      const data = await AssistantService.startConversation(question);
      setAssistantResponse(data.assistant_response);
      setThreadId(data.thread_id);

      const answeredHistory = [
        { role: "user", content: question },
        { role: "assistant", content: data.assistant_response },
      ];

      if (data.run_status === "escalated") {
        setEscalationId(data.escalation_id);
        setUiState("escalated");
        setHistory([
          ...answeredHistory,
          { role: "system", content: "Request escalated to supervisor", type: "escalation" },
        ]);
      } else if (data.run_status === "user_feedback") {
        setUiState("user_feedback");
        setHistory(answeredHistory);
      } else {
        setUiState("idle");
        setHistory(answeredHistory);
      }
    } catch (err) {
      setAssistantResponse("");
      setUiState("idle");
      alert("Failed to contact backend: " + err.message);
    }
  };

  const handleApprove = async () => {
    setUiState("waiting");
    setHistory([...history, { role: "assistant", content: null }]);
    try {
      const data = await AssistantService.submitReview({
        thread_id: threadId,
        review_action: "approved",
      });
      setAssistantResponse(data.assistant_response);
      setUiState("finished");
      setHistory((prev) => [
        ...prev.slice(0, -1),
        { role: "assistant", content: data.assistant_response },
      ]);
    } catch (err) {
      setUiState("idle");
      alert("Failed to contact backend: " + err.message);
    }
  };

  const handleFeedback = async () => {
    setUiState("waiting");
    setHistory([
      ...history,
      { role: "user", content: feedback },
      { role: "assistant", content: null },
    ]);
    try {
      const data = await AssistantService.submitReview({
        thread_id: threadId,
        review_action: "feedback",
        human_comment: feedback,
      });
      setAssistantResponse(data.assistant_response);
      setUiState("idle");
      setHistory((prev) => [
        ...prev.slice(0, -1),
        { role: "assistant", content: data.assistant_response },
      ]);
      setFeedback("");
    } catch (err) {
      setUiState("idle");
      alert("Failed to contact backend: " + err.message);
    }
  };

  const handleResolve = async () => {
    if (!selectedRequest || !supervisorResponse.trim()) {
      setMessage("Please provide a response");
      return;
    }

    setSupervisorLoading(true);
    try {
      const response = await fetch(`${API_BASE}/supervisor/resolve/${selectedRequest.id}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          escalation_id: selectedRequest.id,
          supervisor_response: supervisorResponse,
          confidence: confidence,
        }),
      });

      if (response.ok) {
        setMessage("✓ Request resolved successfully");
        setSelectedRequest(null);
        setSupervisorResponse("");
        setConfidence(0.95);
        setTimeout(() => {
          setMessage("");
          loadSupervisorData();
        }, 2000);
      } else {
        setMessage("Failed to resolve request");
      }
    } catch (err) {
      setMessage("Error: " + err.message);
    }
    setSupervisorLoading(false);
  };

  const resetSession = () => {
    setUiState("idle");
    setQuestion("");
    setAssistantResponse("");
    setFeedback("");
    setThreadId(null);
    setHistory([]);
    setEscalationId(null);
  };

  return (
    <div className="app-container">
      <button className="theme-toggle" onClick={toggleTheme}>
        {isDarkMode ? "☀️" : "🌙"}
      </button>
      <header className="app-header">
        <h1>🤖 AI Support System</h1>
        <p>Unified customer support and supervisor management</p>
      </header>

      <div className="app-content">
        <div className="sidebar">
          <div className="sidebar-card">
            <img src="/hitl-assistent.png" alt="HITL System" className="sidebar-image" />
            <h3>How It Works</h3>
            <p>Our AI handles customer inquiries. Complex issues are escalated to supervisors for expert review.</p>
            <div className="feature-list">
              <div className="feature">✨ AI-Powered Support</div>
              <div className="feature">👥 Supervisor Review</div>
              <div className="feature">⚡ Real-time Escalation</div>
            </div>
          </div>
        </div>

        <div className="main-panel">
          <div className="tabs-container">
            <button
              className={`tab-btn ${activeTab === "customer" ? "active" : ""}`}
              onClick={() => {
                setActiveTab("customer");
                resetSession();
              }}
            >
              Customer
            </button>
            <button
              className={`tab-btn ${activeTab === "supervisor" ? "active" : ""}`}
              onClick={() => setActiveTab("supervisor")}
            >
              Supervisor Dashboard
            </button>
          </div>

          {activeTab === "customer" ? (
            <>
              <div className="panel-header">
                <h2>Ask Your Question</h2>
                {history.length > 0 && (
                  <button onClick={resetSession} className="new-session-btn">
                    ↻ New Session
                  </button>
                )}
              </div>

              {uiState === "idle" && history.length === 0 && (
                <div className="input-section">
                  <input
                    type="text"
                    placeholder="Ask me anything..."
                    value={question}
                    onChange={(e) => setQuestion(e.target.value)}
                    onKeyDown={(e) => {
                      if (e.key === "Enter") handleStart();
                    }}
                    className="question-input"
                  />
                  <button onClick={handleStart} className="send-btn">
                    Send
                  </button>
                </div>
              )}

              {history.length > 0 && (
                <div className="conversation">
                  {history.map((msg, idx) => {
                    if (uiState === "finished" && msg.role === "assistant" && idx === history.length - 1) {
                      return null;
                    }
                    let hint = null;
                    if (msg.role === "user") {
                      hint = idx === 0 ? "Your question" : "Your feedback";
                    }
                    return (
                      <div key={idx} className={`message-container message-${msg.role}`}>
                        {hint && <div className="message-hint">{hint}</div>}
                        <div className="message-bubble">
                          {msg.type === "escalation" ? (
                            <div className="escalation-notice">
                              <div className="escalation-icon">⏳</div>
                              <div className="escalation-text">
                                {msg.content}
                                <p style={{ fontSize: "12px", marginTop: "8px", opacity: 0.7 }}>
                                  A supervisor is reviewing your question and will provide an expert answer shortly.
                                </p>
                              </div>
                            </div>
                          ) : msg.role === "assistant" && msg.content === null ? (
                            <div className="spinner-container">
                              <div className="spinner"></div>
                              <span>AI is thinking...</span>
                            </div>
                          ) : msg.role === "assistant" ? (
                            <div className="markdown-content">
                              <ReactMarkdown>{msg.content}</ReactMarkdown>
                            </div>
                          ) : (
                            <span>{msg.content}</span>
                          )}
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}

              {uiState === "escalated" && (
                <div className="escalation-panel">
                  <div className="escalation-header">
                    <span className="escalation-badge">🔄 Escalated to Supervisor</span>
                  </div>
                  <p>Your question has been escalated to our expert team.</p>
                  <p className="escalation-id">
                    Request ID: <code>{escalationId?.substring(0, 12)}</code>
                  </p>
                </div>
              )}

              {uiState === "user_feedback" && (
                <div className="feedback-panel">
                  <h3>📝 Provide Feedback</h3>
                  <p>Help us improve by providing feedback on the response:</p>
                  <textarea
                    ref={feedbackInputRef}
                    value={feedback}
                    onChange={(e) => setFeedback(e.target.value)}
                    placeholder="Your feedback..."
                    className="feedback-textarea"
                    rows={4}
                  />
                  <div className="feedback-actions">
                    <button onClick={handleFeedback} className="submit-feedback-btn">
                      Submit Feedback
                    </button>
                    <button
                      onClick={() => {
                        setUiState("idle");
                        setFeedback("");
                      }}
                      className="cancel-btn"
                    >
                      Cancel
                    </button>
                  </div>
                </div>
              )}

              {uiState === "idle" && history.length > 0 && assistantResponse && (
                <div className="action-panel">
                  <p className="action-label">How helpful was this response?</p>
                  <div className="action-buttons">
                    <button onClick={handleApprove} className="approve-btn">
                      ✓ Helpful
                    </button>
                    <button onClick={() => setUiState("user_feedback")} className="feedback-btn">
                      💭 Not quite
                    </button>
                  </div>
                </div>
              )}

              {uiState === "finished" && (
                <div className="completion-panel">
                  <div className="completion-header">
                    <span className="completion-badge">✓ Response Approved</span>
                  </div>
                  <div className="final-response">
                    <ReactMarkdown>{assistantResponse}</ReactMarkdown>
                  </div>
                </div>
              )}
            </>
          ) : (
            <div style={{ display: "flex", flexDirection: "column", flex: 1, overflow: "hidden" }}>
              <div className="supervisor-tabs">
                <button
                  className={`supervisor-tab-btn ${supervisorTab === "pending" ? "active" : ""}`}
                  onClick={() => setSupervisorTab("pending")}
                >
                  📋 Pending Requests
                </button>
                <button
                  className={`supervisor-tab-btn ${supervisorTab === "history" ? "active" : ""}`}
                  onClick={() => setSupervisorTab("history")}
                >
                  📊 Request History
                </button>
                <button
                  className={`supervisor-tab-btn ${supervisorTab === "knowledge" ? "active" : ""}`}
                  onClick={() => setSupervisorTab("knowledge")}
                >
                  📚 Knowledge Base
                </button>
              </div>

              {supervisorTab === "pending" ? (
                <div style={{ display: "flex", flex: 1, overflow: "hidden" }}>
                  <div className="requests-list">
                    <h3 style={{ color: "#333", marginBottom: "16px" }}>Pending Requests ({pendingRequests.length})</h3>
                    {pendingRequests.length === 0 ? (
                      <p style={{ color: "#999", fontSize: "14px" }}>No pending requests</p>
                    ) : (
                      pendingRequests.map((req) => (
                        <div
                          key={req.id}
                          className={`request-item ${selectedRequest?.id === req.id ? "selected" : ""}`}
                          onClick={() => {
                            setSelectedRequest(req);
                            setSupervisorResponse("");
                            setMessage("");
                          }}
                        >
                          <div className="request-title">{req.question?.substring(0, 50)}...</div>
                          <div className="request-time">{new Date(req.created_at).toLocaleString()}</div>
                        </div>
                      ))
                    )}
                  </div>

                  {selectedRequest ? (
                    <div className="supervisor-section" style={{ flex: 1, borderLeft: "1px solid #e0e0e0" }}>
                      <h3>Resolve Request</h3>
                      <div className="supervisor-question">
                        <strong>Customer Question:</strong>
                        <p>{selectedRequest.question}</p>
                      </div>
                      <label style={{ display: "block", color: "#333", marginBottom: "8px", fontWeight: 500 }}>
                        Your Response:
                      </label>
                      <textarea
                        value={supervisorResponse}
                        onChange={(e) => setSupervisorResponse(e.target.value)}
                        placeholder="Provide expert response..."
                        className="response-input"
                      />
                      <div className="confidence-slider">
                        <label className="confidence-label">
                          Confidence: {Math.round(confidence * 100)}%
                        </label>
                        <input
                          type="range"
                          min="0"
                          max="1"
                          step="0.05"
                          value={confidence}
                          onChange={(e) => setConfidence(parseFloat(e.target.value))}
                          className="slider"
                        />
                      </div>
                      <div className="supervisor-buttons">
                        <button
                          onClick={handleResolve}
                          disabled={supervisorLoading}
                          className="resolve-btn"
                        >
                          {supervisorLoading ? "Resolving..." : "✓ Resolve"}
                        </button>
                      </div>
                      {message && (
                        <div
                          className={`message-display ${message.startsWith("✓") ? "success" : "error"}`}
                        >
                          {message}
                        </div>
                      )}
                    </div>
                  ) : (
                    <div style={{ flex: 1, display: "flex", alignItems: "center", justifyContent: "center", color: "#999" }}>
                      Select a request to respond
                    </div>
                  )}
                </div>
              ) : supervisorTab === "history" ? (
                <div className="history-section">
                  <h3>Request History</h3>
                  {supervisorHistory.length === 0 ? (
                    <p style={{ color: "#999" }}>No history available</p>
                  ) : (
                    <div className="history-list">
                      {supervisorHistory.map((item) => (
                        <div key={item.id} className="history-item">
                          <div className="history-status">
                            <span className={`status-badge ${item.status}`}>
                              {item.status === "resolved" ? "✓ Resolved" : "⏳ Unresolved"}
                            </span>
                          </div>
                          <div className="history-content">
                            <p><strong>Q:</strong> {item.question}</p>
                            {item.response && <p><strong>A:</strong> {item.response}</p>}
                            <p style={{ fontSize: "12px", color: "#999", marginTop: "8px" }}>
                              Created: {new Date(item.created_at).toLocaleString()}
                              {item.resolved_at && ` | Resolved: ${new Date(item.resolved_at).toLocaleString()}`}
                            </p>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              ) : (
                <div className="knowledge-section">
                  <h3>Knowledge Base</h3>
                  {knowledgeBase.length === 0 ? (
                    <p style={{ color: "#999" }}>No learned answers yet</p>
                  ) : (
                    <div className="knowledge-list">
                      {knowledgeBase.map((entry) => (
                        <div key={entry.id} className="knowledge-item">
                          <div className="knowledge-header">
                            <strong>Q:</strong> {entry.question}
                          </div>
                          <div className="knowledge-body">
                            <p><strong>A:</strong> {entry.answer}</p>
                            <div className="knowledge-meta">
                              <span className="meta-tag">{entry.category}</span>
                              <span className="meta-tag">Confidence: {Math.round(entry.confidence * 100)}%</span>
                              <span className={`meta-tag ${entry.verified ? "verified" : ""}`}>
                                {entry.verified ? "✓ Verified" : "⏳ Pending"}
                              </span>
                            </div>
                            <p style={{ fontSize: "12px", color: "#999", marginTop: "6px" }}>
                              Source: {entry.source} | Created: {new Date(entry.created_at).toLocaleString()}
                            </p>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

export default App;
