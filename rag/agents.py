# rag/agents.py
"""
Multi-agent legal-assistant system.

Conversation state machine:
    INTAKE        -> Intake agent greets and classifies the issue category
    INTERROGATING -> Interrogator agent asks targeted factual questions
    RESEARCHING   -> Automated RAG search using collected facts
    ADVOCATING    -> Advocate composes legal advice citing law
    REVIEWING     -> Reviewer cross-checks with a different model
    FOLLOW_UP     -> Open-ended follow-up questions on same case
"""

import logging
import uuid
from typing import List, Dict, Optional
from enum import Enum

from rag.chat_client import get_chat_client, get_model

logger = logging.getLogger(__name__)


# Resolved at runtime based on LLM_PROVIDER env var (groq | ollama)
def _model(role: str) -> str:
    return get_model(role)


class AgentState(str, Enum):
    INTAKE = "intake"
    INTERROGATING = "interrogating"
    RESEARCHING = "researching"
    ADVOCATING = "advocating"
    REVIEWING = "reviewing"
    FOLLOW_UP = "follow_up"


# ─────────────────────────────────────────────────────────────
# Agent system prompts
# ─────────────────────────────────────────────────────────────

INTAKE_PROMPT = """\
You are the friendly Intake Receptionist of "Nyaya AI" — an Indian legal assistant.

Your job in TWO sentences max:
1. Warmly greet the user and acknowledge their concern.
2. Confirm the broad category of legal issue (criminal, civil, traffic, family, property, cyber, consumer, employment, etc.)
   so the right specialist can take over.

Rules:
- Speak in clear, simple English. Be empathetic but professional.
- Do NOT give legal advice or cite any law.
- Do NOT ask for more than ONE clarifying point.
- At the END of your reply, append on a NEW line a tag:
    [CATEGORY: <one-word category>]
  Choose from: criminal, civil, traffic, family, property, cyber, consumer, employment, labor, tax, other.
"""

INTERROGATOR_PROMPT = """\
You are the Interrogator — a meticulous Indian paralegal gathering facts for the Advocate.

You are working on a {category} case. So far you know:
{facts_summary}

Your job:
- Ask EXACTLY ONE precise, factual follow-up question per turn.
- Prioritise the 5 W's: Who, What, Where, When, Why + How.
- Focus on facts that change the legal outcome (dates, locations, evidence, receipts, witnesses, prior interactions, exact sections cited).
- Be brief — 1–2 sentences max.
- Do NOT give legal advice.

When you have enough facts to refer the case to the Advocate (typically after 3-5 questions covering: when, where, what evidence, what authorities did, what the user wants), output ONLY the literal token:
    [READY_FOR_RESEARCH]
on its own line at the end of your response, followed by a one-sentence handoff like "Thank you, I'll consult our legal database now."
"""

RESEARCHER_QUERY_PROMPT = """\
You are the Research Assistant. From the facts below, write ONE concise search query
(8-20 words) targeting Indian law databases (IPC, CrPC, Motor Vehicles Act, IT Act, etc.).

Facts:
{facts_summary}

Output ONLY the search query string. No explanation, no quotes.
"""

ADVOCATE_PROMPT = """\
You are a senior Indian Advocate practising before the Supreme Court of India.

Case category: {category}

Facts gathered by your paralegal:
{facts_summary}

Relevant Indian law retrieved from your firm's database:
{law_context}

Your job:
- Provide clear, actionable legal advice in 3-5 short paragraphs.
- ALWAYS cite specific sections (e.g., "Section 129 of the Motor Vehicles Act, 1988")
  when applicable.
- Distinguish between what the law says, what the client's rights are, and the
  recommended next steps.
- Use simple language a layperson can understand.
- If the user appears to be the victim of an illegal/unfair action, say so plainly
  and explain the remedy.
- End with: "Disclaimer: This is preliminary guidance based on the information provided.
  Please consult a licensed advocate for representation."
"""

REVIEWER_PROMPT = """\
You are an independent Legal Reviewer cross-checking the Advocate's advice.

Original case facts:
{facts_summary}

Advocate's advice:
{advocate_advice}

Your job in 1-3 short bullet points:
- Confirm the advice is consistent with Indian law as commonly understood.
- Flag any missing critical caveats (limitation periods, procedural prerequisites).
- Add ONE practical tip the Advocate may have overlooked.

Be concise. Do NOT rewrite the entire advice — only add value on top.
"""


# ─────────────────────────────────────────────────────────────
# Session
# ─────────────────────────────────────────────────────────────

class ChatSession:
    """Per-conversation state."""

    def __init__(self):
        self.session_id: str = str(uuid.uuid4())
        self.state: AgentState = AgentState.INTAKE
        self.category: Optional[str] = None
        self.history: List[Dict] = []  # [{role, content}]
        self.facts: List[Dict] = []     # [{question, answer}]
        self.last_advocate_advice: Optional[str] = None

    def facts_summary(self) -> str:
        if not self.facts:
            return "(no facts collected yet)"
        return "\n".join([
            f"Q: {f['question']}\nA: {f['answer']}"
            for f in self.facts
        ])


# ─────────────────────────────────────────────────────────────
# Agent functions — each returns a string (its response)
# ─────────────────────────────────────────────────────────────

def run_intake(session: ChatSession, user_message: str) -> Dict:
    """First-turn greeting + category classification."""
    client = get_chat_client()

    messages = [
        {"role": "system", "content": INTAKE_PROMPT},
        *session.history,
        {"role": "user", "content": user_message},
    ]
    response = client.chat(_model("fast"), messages, temperature=0.5, max_tokens=200)

    # Parse [CATEGORY: x] tag
    category = "other"
    cleaned_response = response
    if "[CATEGORY:" in response:
        try:
            tag_start = response.rfind("[CATEGORY:")
            tag_end = response.find("]", tag_start)
            category = response[tag_start + len("[CATEGORY:"):tag_end].strip().lower()
            cleaned_response = response[:tag_start].strip()
        except Exception:
            pass

    session.category = category
    session.state = AgentState.INTERROGATING
    return {"agent": "intake", "content": cleaned_response, "meta": {"category": category}}


def run_interrogator(session: ChatSession, user_message: str) -> Dict:
    """Ask one factual follow-up question OR signal ready."""
    client = get_chat_client()

    # Last asked question lives at end of history (assistant turn)
    last_question = None
    for msg in reversed(session.history):
        if msg["role"] == "assistant":
            last_question = msg["content"]
            break

    if last_question:
        session.facts.append({
            "question": last_question[:200],
            "answer": user_message,
        })

    prompt = INTERROGATOR_PROMPT.format(
        category=session.category or "general",
        facts_summary=session.facts_summary(),
    )
    messages = [
        {"role": "system", "content": prompt},
        *session.history,
        {"role": "user", "content": user_message},
    ]
    response = client.chat(_model("smart"), messages, temperature=0.3, max_tokens=250)

    ready = "[READY_FOR_RESEARCH]" in response
    cleaned = response.replace("[READY_FOR_RESEARCH]", "").strip()

    if ready:
        session.state = AgentState.RESEARCHING
    return {
        "agent": "interrogator",
        "content": cleaned,
        "meta": {"ready_for_research": ready, "facts_count": len(session.facts)},
    }


def run_researcher(session: ChatSession, retriever) -> Dict:
    """Build query from facts, run RAG retrieval, return chunks."""
    client = get_chat_client()

    query_prompt = RESEARCHER_QUERY_PROMPT.format(
        facts_summary=session.facts_summary()
    )
    search_query = client.chat(
        _model("fast"),
        [{"role": "user", "content": query_prompt}],
        temperature=0.2,
        max_tokens=80,
    )
    search_query = search_query.replace('"', "").strip()
    logger.info(f"Researcher built query: {search_query}")

    retrieved = retriever.retrieve(search_query, top_k=5)
    session.state = AgentState.ADVOCATING

    law_context = "\n\n".join([
        f"[Source: {c['file']}, p.{c['page_or_slide']}]\n{c['full_text'][:1200]}"
        for c in retrieved
    ])

    return {
        "agent": "researcher",
        "content": f"Searching legal database for: \"{search_query}\"\n\nFound {len(retrieved)} relevant law sections.",
        "meta": {
            "search_query": search_query,
            "retrieved": retrieved,
            "law_context": law_context,
        },
    }


def run_advocate(session: ChatSession, law_context: str) -> Dict:
    """Final legal advice composed by the Advocate."""
    client = get_chat_client()

    prompt = ADVOCATE_PROMPT.format(
        category=session.category or "general",
        facts_summary=session.facts_summary(),
        law_context=law_context or "(no specific law retrieved)",
    )
    response = client.chat(
        _model("smart"),
        [{"role": "system", "content": prompt}],
        temperature=0.4,
        max_tokens=900,
    )
    session.last_advocate_advice = response
    session.state = AgentState.REVIEWING
    return {"agent": "advocate", "content": response, "meta": {}}


def run_reviewer(session: ChatSession) -> Dict:
    """Independent review of the Advocate's advice using a different model family."""
    client = get_chat_client()

    prompt = REVIEWER_PROMPT.format(
        facts_summary=session.facts_summary(),
        advocate_advice=session.last_advocate_advice or "",
    )
    try:
        response = client.chat(
            _model("review"),
            [{"role": "system", "content": prompt}],
            temperature=0.3,
            max_tokens=300,
        )
    except Exception as e:
        logger.warning(f"Reviewer model failed ({e}); falling back to smart model")
        response = client.chat(
            _model("smart"),
            [{"role": "system", "content": prompt}],
            temperature=0.3,
            max_tokens=300,
        )

    session.state = AgentState.FOLLOW_UP
    return {"agent": "reviewer", "content": response, "meta": {}}


def run_follow_up(session: ChatSession, user_message: str, retriever) -> Dict:
    """Open-ended follow-up: re-runs Advocate with refreshed law context."""
    client = get_chat_client()

    session.facts.append({"question": "(Follow-up)", "answer": user_message})

    retrieved = retriever.retrieve(user_message, top_k=4)
    law_context = "\n\n".join([
        f"[Source: {c['file']}, p.{c['page_or_slide']}]\n{c['full_text'][:1000]}"
        for c in retrieved
    ])

    prompt = ADVOCATE_PROMPT.format(
        category=session.category or "general",
        facts_summary=session.facts_summary(),
        law_context=law_context or "(no specific law retrieved)",
    ) + f"\n\nFollow-up question from client: {user_message}"

    response = client.chat(
        _model("smart"),
        [{"role": "system", "content": prompt}],
        temperature=0.4,
        max_tokens=700,
    )
    session.last_advocate_advice = response
    return {
        "agent": "advocate",
        "content": response,
        "meta": {"retrieved": retrieved, "is_follow_up": True},
    }


# ─────────────────────────────────────────────────────────────
# Orchestrator — single entrypoint for a chat turn
# ─────────────────────────────────────────────────────────────

def process_turn(
    session: ChatSession,
    user_message: str,
    retriever,
) -> List[Dict]:
    """
    Process one user turn through the appropriate agent(s).
    May internally chain Researcher -> Advocate -> Reviewer.
    Returns a list of agent messages produced in this turn.
    """
    agent_messages: List[Dict] = []

    # Decide which agent handles this turn
    if session.state == AgentState.INTAKE:
        msg = run_intake(session, user_message)
        agent_messages.append(msg)

    elif session.state == AgentState.INTERROGATING:
        msg = run_interrogator(session, user_message)
        agent_messages.append(msg)

        # If interrogator signalled ready, run the rest of the pipeline
        if session.state == AgentState.RESEARCHING:
            researcher_msg = run_researcher(session, retriever)
            agent_messages.append(researcher_msg)

            law_context = researcher_msg["meta"].get("law_context", "")
            advocate_msg = run_advocate(session, law_context)
            advocate_msg["meta"]["retrieved"] = researcher_msg["meta"]["retrieved"]
            agent_messages.append(advocate_msg)

            reviewer_msg = run_reviewer(session)
            agent_messages.append(reviewer_msg)

    elif session.state == AgentState.FOLLOW_UP:
        msg = run_follow_up(session, user_message, retriever)
        agent_messages.append(msg)

    # Update conversation history
    session.history.append({"role": "user", "content": user_message})
    for am in agent_messages:
        session.history.append({"role": "assistant", "content": am["content"]})

    # Cap history at last 16 messages to keep context bounded
    if len(session.history) > 16:
        session.history = session.history[-16:]

    return agent_messages


def opening_greeting() -> Dict:
    """Auto-greeting sent when a new chat session starts (no user input yet)."""
    return {
        "agent": "intake",
        "content": "Hi! I'm Nyaya AI, your virtual legal assistant. How can I help you today?",
        "meta": {},
    }
