"""Server-owned browser sessions for the Foundry Copilot Harness agent."""

import ast
from dataclasses import dataclass, field
import json
import secrets
from threading import Lock
import time

def execution_receipts(response):
    receipts = []
    for item in getattr(response, "output", []) or []:
        if getattr(item, "type", None) != "function_call_output":
            continue
        value = getattr(item, "output", None)
        try:
            if isinstance(value, str):
                try:
                    value = json.loads(value)
                except ValueError:
                    value = ast.literal_eval(value)
        except (ValueError, TypeError, SyntaxError):
            continue
        if not isinstance(value, dict):
            continue
        if value.get("status") == "comparison_completed":
            comparisons = value.get("comparisons", [])
            receipts.append({"status": "comparison_completed",
                "discrepancy_topics": [item["topic"] for item in comparisons if item["status"] == "discrepancy"],
                "matching_topics": [item["topic"] for item in comparisons if item["status"] == "match"],
                "insufficient_evidence": sum(item["status"] == "insufficient_evidence" for item in comparisons),
                "sessions": {
                name: {key: value.get(f"{name}_analyst", {}).get(key) for key in ("session_reused", "session_tag")}
                for name in ("contract", "rfp")}})
        elif value.get("status") == "document_validated":
            receipts.append({key: value.get(key) for key in
                ("status", "findings", "annotated", "read_artifact", "annotation_parent", "operation_replayed",
                 "source_ids", "rfp_reused", "rfp_session_tag")})
        elif value.get("specialist_contexts_reset") is True:
            receipts.append({"status": "contexts_reset"})
    return receipts


@dataclass
class BrowserSession:
    owner: str
    previous_response_id: str | None = None
    harness_conversation_id: str | None = None
    unresolved: bool = False
    artifacts: dict = field(default_factory=dict)
    created_at: float = field(default_factory=time.monotonic)
    last_used_at: float = field(default_factory=time.monotonic)
    lock: Lock = field(default_factory=Lock)


class AssuranceGateway:
    SESSION_TTL_SECONDS = 30 * 60
    SESSION_LIMIT = 1024
    ARTIFACT_SESSION_BYTE_LIMIT = 10 * 1024 * 1024
    ARTIFACT_GLOBAL_BYTE_LIMIT = 50 * 1024 * 1024
    ARTIFACT_COUNT_LIMIT = 32

    def __init__(self, harness_client=None):
        self.sessions = {}
        self.lock = Lock()
        self.harness_client = harness_client

    def create_session(self, owner):
        session_id = secrets.token_urlsafe(32)
        with self.lock:
            self._evict_expired_and_excess_sessions()
            self.sessions[session_id] = BrowserSession(owner)
        return session_id

    def _artifact_size(self, session):
        return sum(len(item.get("content", b"")) for item in session.artifacts.values())

    def _global_artifact_size(self):
        return sum(self._artifact_size(session) for session in self.sessions.values())

    def _evict_expired_and_excess_sessions(self):
        now = time.monotonic()
        for session_id, session in list(self.sessions.items()):
            if now - session.last_used_at >= self.SESSION_TTL_SECONDS:
                self.sessions.pop(session_id, None)
        while len(self.sessions) >= self.SESSION_LIMIT:
            oldest = min(self.sessions, key=lambda key: self.sessions[key].last_used_at)
            self.sessions.pop(oldest, None)

    def respond(self, owner, session_id, prompt, reset=False):
        with self.lock:
            self._evict_expired_and_excess_sessions()
            session = self.sessions.get(session_id)
        if not session or not secrets.compare_digest(session.owner, owner):
            raise PermissionError("This assurance session is not owned by this browser.")
        if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 8000:
            raise ValueError("Enter a question of at most 8000 characters.")
        if self.harness_client is None:
            from frontend.harness_client import HarnessAssuranceClient
            self.harness_client = HarnessAssuranceClient()
        if hasattr(self.harness_client, "preflight"):
            self.harness_client.preflight()
        with session.lock:
            session.last_used_at = time.monotonic()
            if session.unresolved:
                raise RuntimeError("A previous Copilot Harness call has an unresolved outcome. Retry the same request or reset after investigating.")
            if reset:
                session.harness_conversation_id = None
                session.previous_response_id = None
                session.artifacts.clear()
                return {
                    "output_text": "Harness conversation reset.",
                    "mode": "live",
                    "backend": "harness",
                    "reset": True,
                    "execution_receipts": [{"status": "contexts_reset"}],
                }
            session.unresolved = True
        try:
            result = self.harness_client.respond(prompt, session.harness_conversation_id)
            public_artifacts = []
            artifact_receipts = []
            with self.lock, session.lock:
                session.harness_conversation_id = result["conversation_id"]
                session.previous_response_id = result["response_id"]
                session.unresolved = False
                for artifact in result.get("artifacts", []):
                    content = artifact.get("content", b"")
                    if len(content) > self.ARTIFACT_SESSION_BYTE_LIMIT:
                        artifact_receipts.append({
                            "status": "artifact_rejected",
                            "filename": artifact["filename"],
                            "reason": "session_byte_limit",
                        })
                        continue
                    while (
                        self._artifact_size(session) + len(content) > self.ARTIFACT_SESSION_BYTE_LIMIT
                        or len(session.artifacts) >= self.ARTIFACT_COUNT_LIMIT
                    ):
                        session.artifacts.pop(next(iter(session.artifacts)))
                    while self._global_artifact_size() + len(content) > self.ARTIFACT_GLOBAL_BYTE_LIMIT:
                        candidates = [
                            item for item in self.sessions.values()
                            if item is not session and item.artifacts
                        ]
                        if not candidates:
                            break
                        oldest_session = min(candidates, key=lambda item: item.last_used_at)
                        oldest_session.artifacts.pop(next(iter(oldest_session.artifacts)))
                    artifact_id = secrets.token_urlsafe(18)
                    session.artifacts[artifact_id] = artifact
                    public_artifacts.append({
                        "artifact_id": artifact_id,
                        "filename": artifact["filename"],
                        "bytes": artifact.get("bytes"),
                        "download_url": (
                            f"/api/assurance/artifact?session_id={session_id}"
                            f"&artifact_id={artifact_id}"
                        ),
                    })
            return {
                key: value
                for key, value in result.items()
                if key not in {"conversation_id", "response_id", "artifacts", "execution_receipts"}
            } | {
                "reset": False,
                "artifacts": public_artifacts,
                "execution_receipts": result.get("execution_receipts", []) + artifact_receipts,
            }
        except Exception:
            # A lost response may have reached the harness. Keep the session
            # unresolved instead of replaying or silently discarding context.
            with session.lock:
                session.unresolved = True
            raise

    def download_artifact(self, owner, session_id, artifact_id):
        with self.lock:
            self._evict_expired_and_excess_sessions()
            session = self.sessions.get(session_id)
        if not session or not secrets.compare_digest(session.owner, owner):
            raise PermissionError("This assurance session is not owned by this browser.")
        with session.lock:
            session.last_used_at = time.monotonic()
            artifact = session.artifacts.get(artifact_id)
        if artifact is None:
            raise ValueError("Unknown or expired artifact.")
        if self.harness_client is None:
            from frontend.harness_client import HarnessAssuranceClient
            self.harness_client = HarnessAssuranceClient()
        if "content" in artifact:
            return artifact, artifact["content"]
        return artifact, self.harness_client.download_artifact(
            artifact["container_id"], artifact["file_id"]
        )
