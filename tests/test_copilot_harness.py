import unittest
from collections import Counter
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import yaml

from frontend.assurance_client import AssuranceGateway
from frontend.harness_client import HarnessAssuranceClient, activity_receipts, generated_artifacts
from scripts import provision_copilot_harness
from scripts.verify_copilot_harness import validate_receipts


class HarnessClientTests(unittest.TestCase):
    def test_root_and_sweden_manifests_keep_the_same_capabilities(self):
        root = Path(__file__).resolve().parents[1]
        root_manifest = yaml.safe_load((root / "azure.yaml").read_text(encoding="utf-8"))
        sweden_manifest = yaml.safe_load(
            (root / "deployment" / "copilot-harness-swedencentral" / "azure.yaml").read_text(
                encoding="utf-8"
            )
        )
        root_service = root_manifest["services"]["rsg-contract-assurance-harness"]
        sweden_service = sweden_manifest["services"]["rsg-contract-assurance-harness"]

        self.assertEqual(root_service["kind"], "prompt")
        self.assertEqual(root_service["harness"], sweden_service["harness"])
        self.assertEqual(root_service["project"], ".")
        self.assertEqual(
            Counter(tool["type"] for tool in root_service["tools"]),
            Counter(tool["type"] for tool in sweden_service["tools"]),
        )
        self.assertEqual(
            sum(tool["type"] == "a2a_preview" for tool in root_service["tools"]),
            2,
        )
        self.assertEqual(
            {skill["name"] for skill in root_service["skills"]},
            {skill["name"] for skill in sweden_service["skills"]},
        )
        self.assertIn("foundry-project", root_service["uses"])

    def test_scripted_provisioning_references_all_demo_skills(self):
        self.assertEqual(
            {path.parent.name for path in provision_copilot_harness.SKILL_PATHS},
            {
                "contract-evidence-analysis",
                "rfp-evidence-analysis",
                "vendor-chart-workflow",
                "parallel-agent-review",
            },
        )

    def test_activity_receipts_are_metadata_only(self):
        response = SimpleNamespace(output=[
            SimpleNamespace(type="a2a_preview_call", id="a2a-1",
                            name="northstar-lookup-a2a___SendMessage", status="completed"),
            SimpleNamespace(type="mcp_call", id="call-1", name="retrieve_contract_clauses",
                            server_label="rsg-governed-evidence", status="completed"),
            SimpleNamespace(type="message", content=[SimpleNamespace(type="output_text",
                                                                     text="private text")]),
        ])
        receipts = activity_receipts(response)
        self.assertEqual(receipts, [{
            "status": "harness_activity",
            "activity": "a2a_preview_call",
            "sequence": 1,
            "id": "a2a-1",
            "name": "northstar-lookup-a2a___SendMessage",
            "activity_status": "completed",
        }, {
            "status": "harness_activity",
            "activity": "mcp_call",
            "sequence": 2,
            "id": "call-1",
            "name": "retrieve_contract_clauses",
            "server_label": "rsg-governed-evidence",
            "activity_status": "completed",
        }])
        self.assertNotIn("text", str(receipts))
        self.assertNotIn("private text", str(receipts))

    def test_harness_client_requires_explicit_configuration(self):
        client = HarnessAssuranceClient()
        with patch.dict("os.environ", {"FOUNDRY_PROJECT_ENDPOINT": "", "HARNESS_AGENT_NAME": ""}, clear=False):
            with self.assertRaisesRegex(RuntimeError, "requires FOUNDRY_PROJECT_ENDPOINT"):
                client.respond("Compare")

    def test_generated_artifacts_are_metadata_only(self):
        response = SimpleNamespace(output=[
            SimpleNamespace(
                type="code_interpreter_call",
                container_id="container-1",
                outputs=[SimpleNamespace(
                    type="logs",
                    logs="HARNESS_ARTIFACT:chart.png:aGFybmVzcyBhcnRpZmFjdA==",
                )],
            ),
        ])
        client = SimpleNamespace()
        self.assertEqual(generated_artifacts(response, client), [{
            "filename": "chart.png",
            "bytes": 16,
            "content": b"harness artifact",
        }])

    def test_harness_response_contract(self):
        class Context:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

        class OpenAIClient(Context):
            pass

        project = Context()
        credential = Context()
        conversation = SimpleNamespace(id="conversation-1")
        openai_client = OpenAIClient()
        openai_client.conversations = SimpleNamespace(create=lambda: conversation)
        openai_client.responses = SimpleNamespace(create=lambda **kwargs: SimpleNamespace(
            status="completed",
            output_text="Evidence result",
            id="response-1",
            output=[],
        ))
        get_openai_client_calls = []
        project.get_openai_client = lambda **kwargs: (
            get_openai_client_calls.append(kwargs) or openai_client
        )

        def project_factory(**kwargs):
            return project

        def credential_factory():
            return credential

        client = HarnessAssuranceClient(project_factory, credential_factory)
        with patch.dict("os.environ", {
            "FOUNDRY_PROJECT_ENDPOINT": "https://example.services.ai.azure.com/api/projects/demo",
            "HARNESS_AGENT_NAME": "demo-harness",
        }, clear=False):
            result = client.respond("Compare")
        self.assertEqual(result["mode"], "live")
        self.assertEqual(result["backend"], "harness")
        self.assertEqual(result["conversation_id"], "conversation-1")
        self.assertEqual(result["output_text"], "Evidence result")
        self.assertEqual(get_openai_client_calls, [{
            "agent_name": "demo-harness",
            "max_retries": 0,
        }])

    def test_live_verifier_requires_expected_successful_receipts(self):
        valid = {
            0: [{
                "activity": "function_call",
                "name": "skill",
                "activity_status": "completed",
            }],
            1: [
                {
                    "activity": "a2a_preview_call",
                    "name": "northstar-lookup-a2a___SendMessage",
                    "activity_status": "completed",
                },
                {
                    "activity": "a2a_preview_call",
                    "name": "northstar-risk-a2a___SendMessage",
                    "activity_status": "completed",
                },
            ],
            2: [{
                "activity": "mcp_call",
                "name": "rsg-governed-evidence___retrieve_vendor_comparison",
                "activity_status": "completed",
            }],
        }
        for turn_index, receipts in valid.items():
            validate_receipts(turn_index, receipts)
            with self.assertRaisesRegex(RuntimeError, "required successful execution receipts"):
                validate_receipts(turn_index, [])

    def test_gateway_keeps_foundry_continuation_ids_server_side(self):
        client = SimpleNamespace(respond=lambda prompt, conversation_id: {
            "output_text": "Evidence result",
            "mode": "live",
            "backend": "harness",
            "conversation_id": "conversation-1",
            "response_id": "response-1",
            "execution_receipts": [],
        })
        gateway = AssuranceGateway(harness_client=client)
        session_id = gateway.create_session("owner")

        result = gateway.respond("owner", session_id, "Compare")

        self.assertNotIn("conversation_id", result)
        self.assertNotIn("response_id", result)
        self.assertEqual(gateway.sessions[session_id].harness_conversation_id, "conversation-1")
        self.assertEqual(gateway.sessions[session_id].previous_response_id, "response-1")

    def test_gateway_wraps_harness_artifacts_with_session_owned_ids(self):
        client = SimpleNamespace(
            respond=lambda prompt, conversation_id: {
                "output_text": "Chart generated",
                "mode": "live",
                "backend": "harness",
                "conversation_id": "conversation-1",
                "response_id": "response-1",
                "execution_receipts": [],
                "artifacts": [{
                    "content": b"chart-data",
                    "filename": "chart.png",
                    "bytes": 10,
                }],
            }
        )
        gateway = AssuranceGateway(harness_client=client)
        session_id = gateway.create_session("owner")
        result = gateway.respond("owner", session_id, "Chart")
        public = result["artifacts"][0]
        self.assertNotIn("container_id", public)
        self.assertNotIn("file_id", public)
        self.assertIn(public["artifact_id"], gateway.sessions[session_id].artifacts)


class HarnessGatewayTests(unittest.TestCase):
    def test_local_preflight_failure_does_not_mark_session_unresolved(self):
        class InvalidClient:
            def preflight(self):
                raise RuntimeError("Harness mode requires configuration")

        gateway = AssuranceGateway(harness_client=InvalidClient())
        session_id = gateway.create_session("owner")
        with self.assertRaisesRegex(RuntimeError, "requires configuration"):
            gateway.respond("owner", session_id, "Compare")
        self.assertFalse(gateway.sessions[session_id].unresolved)

    def test_artifact_storage_is_bounded_and_sessions_expire(self):
        gateway = AssuranceGateway(harness_client=SimpleNamespace(
            respond=lambda prompt, conversation_id: {
                "output_text": "Chart generated",
                "mode": "live",
                "backend": "harness",
                "conversation_id": "conversation-1",
                "response_id": "response-1",
                "execution_receipts": [],
                "artifacts": [{
                    "content": b"x" * 100,
                    "filename": "chart.png",
                    "bytes": 100,
                }],
            }
        ))
        gateway.ARTIFACT_SESSION_BYTE_LIMIT = 150
        gateway.SESSION_TTL_SECONDS = 1
        session_id = gateway.create_session("owner")
        gateway.respond("owner", session_id, "Chart 1")
        gateway.respond("owner", session_id, "Chart 2")
        self.assertLessEqual(len(gateway.sessions[session_id].artifacts), 1)
        gateway.sessions[session_id].last_used_at -= 2
        with self.assertRaises(PermissionError):
            gateway.respond("owner", session_id, "Expired")

    def test_reset_clears_local_harness_conversation_without_previous_call(self):
        gateway = AssuranceGateway(harness_client=SimpleNamespace())
        session_id = gateway.create_session("owner")
        result = gateway.respond("owner", session_id, "Reset", reset=True)
        self.assertTrue(result["reset"])
        self.assertEqual(result["backend"], "harness")
        self.assertEqual(result["execution_receipts"], [{"status": "contexts_reset"}])

    def test_failed_first_harness_call_blocks_replay_and_reset(self):
        class BrokenClient:
            def respond(self, prompt, conversation_id):
                raise TimeoutError("response lost")

        gateway = AssuranceGateway(harness_client=BrokenClient())
        session_id = gateway.create_session("owner")
        with self.assertRaises(TimeoutError):
            gateway.respond("owner", session_id, "Compare")
        with self.assertRaisesRegex(RuntimeError, "unresolved"):
            gateway.respond("owner", session_id, "Different question")
        with self.assertRaisesRegex(RuntimeError, "unresolved"):
            gateway.respond("owner", session_id, "Reset", reset=True)
        self.assertTrue(gateway.sessions[session_id].unresolved)


if __name__ == "__main__":
    unittest.main()
