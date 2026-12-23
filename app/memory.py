import threading
import time
import uuid
from collections import OrderedDict
from dataclasses import dataclass

MAX_TURNS_SHOWN = 5
MAX_TURNS_STORED = 20
MAX_SESSIONS = 200
SESSION_SECONDS = 2 * 60 * 60
ANSWER_LIMIT = 600
CODE_LIMIT = 800


@dataclass
class Turn:
    filename: str
    question: str
    answer: str
    code: str | None = None


def cut(text, limit):
    return text if len(text) <= limit else text[:limit] + "..."


class ConversationStore:
    """Keeps the last few questions and answers of each conversation, in memory."""

    def __init__(self, max_sessions=MAX_SESSIONS, ttl_seconds=SESSION_SECONDS, clock=time.monotonic):
        self.max_sessions = max_sessions
        self.ttl_seconds = ttl_seconds
        self.clock = clock
        self._sessions = OrderedDict()
        self._lock = threading.Lock()

    @staticmethod
    def new_session_id():
        return uuid.uuid4().hex[:12]

    def _drop_expired(self):
        now = self.clock()
        expired = [sid for sid, s in self._sessions.items() if now - s["updated"] > self.ttl_seconds]
        for session_id in expired:
            del self._sessions[session_id]

    def history(self, session_id, filename):
        """The last few turns of this conversation that were about this file."""
        with self._lock:
            self._drop_expired()
            session = self._sessions.get(session_id)
            if not session:
                return []
            same_file = [turn for turn in session["turns"] if turn.filename == filename]
            return same_file[-MAX_TURNS_SHOWN:]

    def add(self, session_id, turn):
        with self._lock:
            self._drop_expired()
            session = self._sessions.setdefault(session_id, {"updated": self.clock(), "turns": []})
            session["turns"].append(turn)
            session["turns"] = session["turns"][-MAX_TURNS_STORED:]
            session["updated"] = self.clock()
            self._sessions.move_to_end(session_id)
            while len(self._sessions) > self.max_sessions:
                self._sessions.popitem(last=False)


def format_history(turns):
    parts = ["Earlier in this conversation about the same file (for reference only):"]
    for number, turn in enumerate(turns, start=1):
        parts.append(f"Question {number}: {turn.question}")
        parts.append(f"Answer {number}: {turn.answer}")
        if turn.code:
            parts.append(f"Code that produced answer {number}:\n{turn.code}")
    return "\n".join(parts)


def contextual_question(turns, question):
    """The text we send to the agent: earlier turns (if any) plus the new question."""
    if not turns:
        return question
    return f"{format_history(turns)}\n\nNew question: {question}"


def make_turn(filename, question, result):
    """Remember the question, a short answer and the last code that worked."""
    code = None
    for step in result["steps"]:
        if step["tool"] == "run_python" and step["success"] and step["code"]:
            code = step["code"]
    return Turn(
        filename=filename,
        question=question,
        answer=cut(result["answer"], ANSWER_LIMIT),
        code=cut(code, CODE_LIMIT) if code else None,
    )


def worth_remembering(result):
    return not result["answer"].startswith("I could not finish")