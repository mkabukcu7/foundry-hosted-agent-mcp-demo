"""Run the demo prompts against a real provisioned Copilot Harness agent."""

import argparse
import json
import os
from pathlib import Path
import sys

from dotenv import load_dotenv


ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env", override=False)
sys.path.insert(0, str(ROOT))

from frontend.harness_client import HarnessAssuranceClient


PROMPTS = (
    "Compare this vendor's contract with its RFP commitments using the matching evidence Skills.",
    "Use the parallel-agent-review skill for northstar-demo service-credit evidence and operational risk. Invoke both external agents and do not substitute direct MCP.",
    "Call retrieve_vendor_comparison directly for northstar-demo. Do not select a chart Skill.",
)

EXPECTED_RECEIPTS = (
    lambda receipts: any(
        receipt.get("activity") == "function_call"
        and receipt.get("name") == "skill"
        and receipt.get("activity_status") == "completed"
        for receipt in receipts
    ),
    lambda receipts: {
        receipt.get("name")
        for receipt in receipts
        if receipt.get("activity") == "a2a_preview_call"
        and receipt.get("activity_status") == "completed"
    } >= {
        "northstar-lookup-a2a___SendMessage",
        "northstar-risk-a2a___SendMessage",
    },
    lambda receipts: any(
        receipt.get("activity") == "mcp_call"
        and receipt.get("name") == "rsg-governed-evidence___retrieve_vendor_comparison"
        and receipt.get("activity_status") == "completed"
        for receipt in receipts
    ),
)


def validate_receipts(turn_index: int, receipts: list[dict]) -> None:
    if not EXPECTED_RECEIPTS[turn_index](receipts):
        raise RuntimeError(
            f"Turn {turn_index + 1} completed without its required successful execution receipts."
        )


def verify(client=None) -> dict:
    required = ("FOUNDRY_PROJECT_ENDPOINT", "HARNESS_AGENT_NAME")
    missing = [name for name in required if not os.getenv(name, "").strip()]
    if missing:
        raise RuntimeError("Missing required environment: " + ", ".join(missing))

    client = client or HarnessAssuranceClient()
    conversation_id = None
    turns = []
    for turn_index, prompt in enumerate(PROMPTS):
        result = client.respond(prompt, conversation_id)
        conversation_id = result["conversation_id"]
        validate_receipts(turn_index, result.get("execution_receipts", []))
        turns.append({
            "prompt": prompt,
            "output_text": result["output_text"],
            "response_id": result["response_id"],
            "execution_receipts": result["execution_receipts"],
        })
    return {"status": "completed", "conversation_id": conversation_id,
            "turns": turns, "reset": "Browser-style reset discards the local conversation ID."}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="Authorize real Foundry model usage.")
    args = parser.parse_args()
    if not args.live:
        print("NOT RUN: pass --live to invoke the real Foundry Copilot Harness.")
        return 0
    try:
        print(json.dumps(verify(), indent=2))
        return 0
    except (OSError, RuntimeError, ValueError) as error:
        print(f"Harness verification failed: {error}", file=__import__("sys").stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
