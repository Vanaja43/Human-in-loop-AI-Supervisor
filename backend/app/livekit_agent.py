"""
LiveKit-powered salon agent with a lightweight simulation layer.

This module wires the LiveKit Python SDK to the existing FastAPI/React stack so
the same business rules are available to both the realtime phone agent and the
web experience.  The agent keeps a small FAQ for known answers, looks up
resolved supervisor responses from the in-memory database, and escalates any
unknown question into the standard supervisor workflow.
"""

from __future__ import annotations

import argparse
import asyncio
import os
from dataclasses import dataclass
from typing import Literal, Optional
from uuid import uuid4

from app.database import db

HELP_MESSAGE = "Let me check with my supervisor and get back to you."

SALON_PROFILE = """
You are the friendly receptionist for Aurora Glow Salon. Aurora Glow specializes
in balayage coloring, protective styles, special event makeup, and spa add-ons
for wedding parties. The salon address is 42 Market Street, Seattle and the main
number is (425) 555-0117. Regular hours are 9am-7pm Tuesday–Saturday with
limited walk-in availability on Sundays. Mention that stylists require 24 hours
notice for cancellations and that bridal trials must be booked two weeks before
the event.
""".strip()

DEFAULT_FAQ = [
    {
        "keywords": ["hour", "open", "close", "schedule"],
        "answer": "We are open Tuesday through Saturday from 9am to 7pm and host a shortened "
        "walk-in block on Sundays. Give us a call if you need an after-hours bridal prep.",
    },
    {
        "keywords": ["address", "located", "where"],
        "answer": "Aurora Glow Salon is at 42 Market Street in Seattle. Underground parking is "
        "validated after each appointment.",
    },
    {
        "keywords": ["cancel", "policy"],
        "answer": "We ask for 24 hours notice for cancellations so our stylists can rebook the slot.",
    },
    {
        "keywords": ["bridal", "wedding", "trial"],
        "answer": "Bridal trials should be scheduled at least two weeks before the big day. We also "
        "offer on-site makeup and hair for wedding parties.",
    },
]

try:  # Optional imports so the rest of the app can run without LiveKit installed
    from livekit import agents, rtc
    from livekit.agents.voice import Agent as VoiceAgent
except ImportError:  # pragma: no cover - LiveKit is installed via backend/requirements.txt
    agents = None
    rtc = None
    VoiceAgent = object  # type: ignore[misc,assignment]


@dataclass
class CallResult:
    status: Literal["answered", "escalated"]
    reply: str
    escalation_id: Optional[str] = None


class SalonVoiceAgent(VoiceAgent if isinstance(VoiceAgent, type) else object):
    """
    Thin LiveKit voice agent wrapper so we can register the proper prompt/instructions.

    When the LiveKit SDK is unavailable (e.g., frontend-only workflows), this class
    gracefully falls back to a no-op object while still exposing the instructions used
    for simulations.
    """

    def __init__(self, enable_livekit: bool) -> None:
        if isinstance(VoiceAgent, type) and enable_livekit:
            super().__init__(
                instructions=SALON_PROFILE,
                llm=os.getenv("LIVEKIT_REALTIME_MODEL", "gpt-4o-realtime-preview"),
                stt=os.getenv("LIVEKIT_STT_MODEL", "openai/whisper-1"),
                tts=os.getenv("LIVEKIT_TTS_MODEL", "openai/gpt-4o-mini-tts"),
            )
        else:
            self.prompt = SALON_PROFILE


class LiveKitSalonAgent:
    """
    Facade around LiveKit that shares knowledge with the FastAPI workflow.

    - When run in simulation mode, it simply reuses the same FAQ/knowledge-base lookup.
    - When run as a worker, the LiveKit SDK is used to subscribe to data messages and
      respond (or escalate) in realtime.
    """

    def __init__(self) -> None:
        self.livekit_url = os.getenv("LIVEKIT_URL")
        self.livekit_api_key = os.getenv("LIVEKIT_API_KEY")
        self.livekit_api_secret = os.getenv("LIVEKIT_API_SECRET")
        self.livekit_ready = bool(
            agents and rtc and self.livekit_url and self.livekit_api_key and self.livekit_api_secret
        )
        self.voice_agent = SalonVoiceAgent(enable_livekit=self.livekit_ready)

    def _lookup_answer(self, question: str) -> Optional[str]:
        """Check the in-memory knowledge base first, then fall back to the preset FAQ."""
        if not question:
            return None

        matches = db.search_knowledge_base(question)
        if matches:
            # highest confidence entry first
            sorted_matches = sorted(matches, key=lambda entry: entry.get("confidence", 0), reverse=True)
            return sorted_matches[0].get("answer")

        question_lower = question.lower()
        for entry in DEFAULT_FAQ:
            if any(keyword in question_lower for keyword in entry["keywords"]):
                return entry["answer"]

        return None

    def _create_escalation(self, question: str, caller_id: str, caller_phone: Optional[str]) -> str:
        escalation_id = db.create_escalation(
            thread_id=f"livekit_thread_{uuid4().hex}",
            customer_id=caller_id,
            customer_phone=caller_phone,
            question=question,
            ai_response=None,
        )
        print(f"[LIVEKIT][ESCALATION] Stored pending request {escalation_id} for '{question}'.")
        print(f"[LIVEKIT][SUPERVISOR] Hey, I need help answering '{question}'.")
        return escalation_id

    async def simulate_call(
        self,
        question: str,
        *,
        caller_id: Optional[str] = None,
        caller_phone: Optional[str] = None,
    ) -> CallResult:
        """
        Mimic an incoming call so we can regression-test the escalation flow without dialing in.
        """
        caller_id = caller_id or f"caller_{uuid4().hex[:8]}"
        answer = self._lookup_answer(question)

        if answer:
            print(f"[LIVEKIT][ANSWER] ({caller_id}) -> {answer}")
            return CallResult(status="answered", reply=answer)

        escalation_id = self._create_escalation(question, caller_id, caller_phone)
        return CallResult(status="escalated", reply=HELP_MESSAGE, escalation_id=escalation_id)

    async def _handle_livekit_question(self, ctx: agents.JobContext, packet: rtc.DataPacket) -> None:
        """
        Convert LiveKit data messages into the same request-handling flow as simulate_call().
        """
        question = packet.data.decode("utf-8")
        caller_id = packet.participant.identity if packet.participant else f"caller_{uuid4().hex[:8]}"
        caller_phone = packet.participant.attributes.get("phone") if packet.participant else None

        result = await self.simulate_call(question, caller_id=caller_id, caller_phone=caller_phone)
        response_payload = result.reply.encode("utf-8")
        ctx.room.local_participant.publish_data(response_payload, rtc.DataPacketKind.RELIABLE, topic="salon-agent")

        if result.status == "escalated":
            print(f"[LIVEKIT][CALLER] {caller_id} informed: {HELP_MESSAGE}")

    def run_worker(self) -> None:
        """
        Launch a LiveKit worker that listens for SIP/phone calls.

        The worker subscribes to textual data messages (so we can test without full audio)
        and routes them through the same escalation logic as the FastAPI LangGraph agent.
        """
        if not self.livekit_ready:
            raise RuntimeError(
                "LiveKit credentials are missing. Set LIVEKIT_URL, LIVEKIT_API_KEY, and LIVEKIT_API_SECRET."
            )

        from livekit.agents.worker import Worker, WorkerOptions  # type: ignore

        async def entrypoint(ctx: agents.JobContext) -> None:
            await ctx.connect(auto_subscribe=agents.AutoSubscribe.AUDIO_ONLY)

            def _on_packet(packet: rtc.DataPacket) -> None:
                asyncio.create_task(self._handle_livekit_question(ctx, packet))

            ctx.room.on("data_received", _on_packet)
            print("[LIVEKIT][READY] Salon agent connected and waiting for calls...")
            await asyncio.Future()  # keep process alive

        worker = Worker(
            entrypoint,
            WorkerOptions(
                ws_url=self.livekit_url,
                api_key=self.livekit_api_key,
                api_secret=self.livekit_api_secret,
                agent_name="aurora-glow-salon-agent",
                auto_subscribe=agents.AutoSubscribe.AUDIO_ONLY,
            ),
        )
        worker.run()


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Aurora Glow Salon LiveKit agent utilities")
    parser.add_argument("--simulate", type=str, help="Question to send through the simulated call flow")
    parser.add_argument("--caller-id", type=str, help="Optional caller identifier for simulations")
    parser.add_argument("--caller-phone", type=str, help="Optional phone number for simulations")
    parser.add_argument(
        "--start-worker",
        action="store_true",
        help="Start a LiveKit worker that can receive realtime calls (requires LiveKit credentials).",
    )
    return parser


async def _simulate_from_cli(args: argparse.Namespace) -> None:
    agent = LiveKitSalonAgent()
    result = await agent.simulate_call(
        args.simulate,
        caller_id=args.caller_id,
        caller_phone=args.caller_phone,
    )
    if result.status == "answered":
        print(f"[SIMULATION] Responded immediately: {result.reply}")
    else:
        print(f"[SIMULATION] Escalated: ticket={result.escalation_id} message='{result.reply}'")


def main() -> None:
    parser = _build_arg_parser()
    args = parser.parse_args()

    if args.simulate:
        asyncio.run(_simulate_from_cli(args))
        return

    if args.start_worker:
        LiveKitSalonAgent().run_worker()
        return

    parser.print_help()


if __name__ == "__main__":
    main()

