"""Responses client for the managed Foundry Copilot Harness agent."""

import base64
import binascii
import os
import re
from typing import Any


NON_ACTIVITY_TYPES = {
    "a2a_preview_call_output",
    "function_call_output",
    "mcp_call_output",
    "message",
    "reasoning",
}


def _dict_value(item: Any) -> dict:
    if isinstance(item, dict):
        return item
    if hasattr(item, "model_dump"):
        return item.model_dump(exclude_none=True)
    values = {}
    for name in (
        "type", "id", "name", "server_label", "status", "tool_name",
        "container_id", "path", "bytes", "outputs", "logs",
    ):
        if hasattr(item, name):
            values[name] = getattr(item, name)
    return values


def activity_receipts(response: Any) -> list[dict]:
    """Return metadata-only observations; never include model or tool content."""
    receipts = []
    for sequence, item in enumerate(getattr(response, "output", []) or [], start=1):
        values = _dict_value(item)
        item_type = values.get("type")
        is_tool_event = item_type.endswith("call") or item_type.endswith("call_failed") or item_type.endswith("_tools")
        if not item_type or item_type in NON_ACTIVITY_TYPES or not is_tool_event:
            continue
        receipt = {"status": "harness_activity", "activity": item_type, "sequence": sequence}
        for key in ("id", "name", "server_label", "tool_name", "status"):
            if values.get(key) is not None:
                receipt["activity_status" if key == "status" else key] = values[key]
        receipts.append(receipt)
    return receipts


def generated_artifacts(response: Any, client: Any) -> list[dict]:
    artifacts = []
    seen = set()
    for item in getattr(response, "output", []) or []:
        values = _dict_value(item)
        container_id = values.get("container_id")
        if values.get("type") != "code_interpreter_call":
            continue
        for output in values.get("outputs", []):
            output_values = _dict_value(output)
            if output_values.get("type") != "logs":
                continue
            logs = str(output_values.get("logs") or "")
            for filename, encoded in re.findall(
                r"HARNESS_ARTIFACT:([A-Za-z0-9._-]+):([A-Za-z0-9+/=]+)", logs
            ):
                if filename in seen:
                    continue
                try:
                    content = base64.b64decode(encoded, validate=True)
                except (binascii.Error, ValueError):
                    continue
                if not content or len(content) > 5 * 1024 * 1024:
                    continue
                seen.add(filename)
                artifacts.append({
                    "filename": filename,
                    "bytes": len(content),
                    "content": content,
                })
    return artifacts


class HarnessAssuranceClient:
    """Invoke a declarative prompt agent without implementing an agent loop."""

    def __init__(self, project_factory=None, credential_factory=None):
        self.project_factory = project_factory
        self.credential_factory = credential_factory

    def _factories(self):
        if self.project_factory is not None and self.credential_factory is not None:
            return self.project_factory, self.credential_factory
        from azure.ai.projects import AIProjectClient
        from azure.identity import DefaultAzureCredential
        return AIProjectClient, DefaultAzureCredential

    def respond(self, prompt: str, conversation_id: str | None = None) -> dict:
        endpoint = os.getenv("FOUNDRY_PROJECT_ENDPOINT", "").strip()
        agent_name = os.getenv("HARNESS_AGENT_NAME", "").strip()
        if not endpoint or not agent_name:
            raise RuntimeError(
                "Harness mode requires FOUNDRY_PROJECT_ENDPOINT and HARNESS_AGENT_NAME; no fallback is used."
            )
        project_factory, credential_factory = self._factories()
        with credential_factory() as credential, project_factory(
            endpoint=endpoint, credential=credential, allow_preview=True
        ) as project:
            with project.get_openai_client(agent_name=agent_name) as client:
                if conversation_id is None:
                    conversation_id = client.conversations.create().id
                response = client.responses.create(conversation=conversation_id, input=prompt)
                artifacts = generated_artifacts(response, client)
        if getattr(response, "status", None) != "completed":
            raise RuntimeError("The Foundry Copilot Harness did not complete; no mock result was substituted.")
        return {
            "output_text": response.output_text,
            "mode": "live",
            "backend": "harness",
            "conversation_id": conversation_id,
            "execution_receipts": activity_receipts(response),
            "artifacts": artifacts,
            "response_id": response.id,
        }

    def download_artifact(self, container_id: str, file_id: str) -> bytes:
        endpoint = os.getenv("FOUNDRY_PROJECT_ENDPOINT", "").strip()
        agent_name = os.getenv("HARNESS_AGENT_NAME", "").strip()
        if not endpoint or not agent_name:
            raise RuntimeError(
                "Harness mode requires FOUNDRY_PROJECT_ENDPOINT and HARNESS_AGENT_NAME; no fallback is used."
            )
        project_factory, credential_factory = self._factories()
        with credential_factory() as credential, project_factory(
            endpoint=endpoint, credential=credential, allow_preview=True
        ) as project:
            with project.get_openai_client(agent_name=agent_name) as client:
                content = client.containers.files.content.retrieve(file_id, container_id=container_id)
        return content.read()
