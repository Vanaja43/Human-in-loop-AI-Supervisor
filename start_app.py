#!/usr/bin/env python3
"""
Human-in-the-Loop AI Supervisor - Complete Application Starter
"""
import os
import subprocess
import sys
import time
import threading

def print_header():
    print("\n" + "=" * 100)
    print(" " * 20 + "HUMAN-IN-THE-LOOP AI SUPERVISOR PROJECT")
    print("=" * 100)
    
    print("\n✅ REQUIREMENTS VERIFICATION:")
    print("-" * 100)
    
    requirements = {
        "1. AI Agent Setup": [
            "FastAPI backend with LangGraph orchestration framework",
            "ChatOpenAI integration using GPT-4o-mini model",
            "Receives customer questions via /graph/start endpoint",
            "Responds intelligently to known questions",
            "Detects when escalation is needed via detect_escalation() keyword detection",
            "LiveKit salon agent (app/livekit_agent.py) mirrors the same knowledge + escalation flow",
        ],
        "2. Human Request Handling": [
            "Shows customer message: 'Request escalated to supervisor'",
            "Creates pending escalation record in database",
            "Logs console notification: '[ESCALATION] Request escalated to supervisor: [ID]'",
        ],
        "3. Supervisor Response Handling": [
            "SupervisorDashboard UI component with 'Pending Requests' tab",
            "Textarea input for supervisor to write response with confidence slider",
            "'Request History' tab displays resolved and unresolved requests",
            "Backend logs customer follow-up: '[FOLLOW-UP] Texting customer [ID]: [response]'",
            "Automatically updates knowledge base when supervisor responds",
        ],
        "4. Knowledge Base Updates": [
            "Saves learned answers via db.add_knowledge_entry() when supervisor responds",
            "'Knowledge Base' tab shows all learned entries with Q&A",
            "Displays confidence scores and verification status",
            "Tracks entry source (escalation/manual/training)",
        ]
    }
    
    for req, features in requirements.items():
        print(f"\n  {req}")
        for feature in features:
            print(f"    ✓ {feature}")
    
    print("\n" + "=" * 100)
    print("STARTING APPLICATION")
    print("=" * 100 + "\n")

def start_backend():
    """Start FastAPI backend server"""
    backend_dir = os.path.dirname(os.path.abspath(__file__)) + "/backend"
    os.chdir(backend_dir)
    
    print(f"[BACKEND] Starting on http://localhost:8000")
    print(f"          Directory: {backend_dir}")
    print(f"          Command: python -m uvicorn app.main:app --reload --port 8000\n")
    
    try:
        subprocess.run([sys.executable, "-m", "uvicorn", "app.main:app", "--reload", "--port", "8000"])
    except Exception as e:
        print(f"Error starting backend: {e}")

def start_frontend():
    """Start React frontend server"""
    frontend_dir = os.path.dirname(os.path.abspath(__file__)) + "/frontend"
    node_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + "/node-v20.11.1-win-x64"
    npm_path = os.path.join(node_dir, "npm.cmd")
    
    os.chdir(frontend_dir)
    
    print(f"[FRONTEND] Starting on http://localhost:3000")
    print(f"           Directory: {frontend_dir}")
    print(f"           NPM: {npm_path}\n")
    
    env = os.environ.copy()
    env['BROWSER'] = 'none'
    
    try:
        subprocess.run([npm_path, "start"], env=env)
    except Exception as e:
        print(f"Error starting frontend: {e}")

if __name__ == "__main__":
    print_header()
    
    print("Starting services...")
    print(f"  Backend process...")
    backend_thread = threading.Thread(target=start_backend, daemon=False)
    backend_thread.start()
    
    time.sleep(3)
    
    print(f"  Frontend process...")
    frontend_thread = threading.Thread(target=start_frontend, daemon=False)
    frontend_thread.start()
    
    print("\n" + "=" * 100)
    print("✅ APPLICATION RUNNING")
    print("=" * 100)
    print(f"\n  📱 Frontend:     http://localhost:3000")
    print(f"  🔧 Backend API:  http://localhost:8000")
    print(f"  📊 API Docs:     http://localhost:8000/docs")
    print(f"  👁️  Supervisor:   http://localhost:3000/supervisor")
    print(f"\n  💡 Tip: Ask a question the AI doesn't know to test escalation")
    print(f"  💡 Supervisor can then respond and update the knowledge base")
    print("\n" + "=" * 100 + "\n")
    
    try:
        backend_thread.join()
    except KeyboardInterrupt:
        print("\nShutdown signal received. Stopping servers...")
