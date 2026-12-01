# Foundry Copilot Harness + Remote MCP Demo

This sample demonstrates a Microsoft Foundry-managed Copilot Harness agent
coordinating versioned Skills, generic subagents, two existing A2A agents, and a
governed remote MCP server.
There is no custom hosted-agent runtime in the deployment path. Azure Functions
owns the MCP endpoint, discovery, protocol lifecycle, hosting, and scaling.
Northstar Cloud Services and all evidence are fictional demo data.

## Architecture

```mermaid
flowchart LR
  U[Browser / Responses client] --> A[Foundry Copilot Harness\nManaged Prompt Agent]
  A --> S[Versioned Skills]
  A --> X[Managed subagent capability]
  A -->|A2A| L[northstar-data-lookup\ngpt-4.1-mini]
  A -->|A2A| R[northstar-risk-summary\ngpt-4.1]
  A -->|Managed identity + Streamable HTTP| P{Optional API Management}
  P --> M[Azure Functions managed MCP extension]
  M --> K[(Read-only governed demo evidence)]
  M --> T[Application Insights / platform telemetry]
```

The deployed Foundry agent is declarative: `kind: prompt` with
`harness.type: microsoft_copilot_preview`. Its only business-data path is the
allowlisted remote MCP tool. Local custom Agent Framework files are retained as
historical implementation assets and are not referenced by `azure.yaml` or the
customer browser flow.

## Components

* **Managed Harness agent** (`azure.yaml`): declarative Foundry Prompt Agent
  running on the Microsoft Copilot Harness.
* **Harness instructions** (`agent/harness-instructions.md`): read-only,
  evidence-grounded coordination policy.
* **Versioned Skills** (`skills/`): contract evidence, RFP evidence,
  parallel-agent review, and chart workflow procedures attached by immutable
  Foundry Skill versions.
* **External A2A agents**: `northstar-data-lookup` on `gpt-4.1-mini` retrieves
  cited records; `northstar-risk-summary` on `gpt-4.1` analyzes operational
  implications. Both are independently deployed and called as Harness tools.
  A model deployment is fixed on each agent definition; the Harness combines
  agents that use different models rather than changing the model of a running
  agent.
* **Browser gateway** (`frontend/harness_client.py`): invokes the managed
  agent through its Foundry project endpoint and emits metadata-only activity.
* **Managed remote MCP server** (`mcp-server/`): Azure Functions
  `mcpToolTrigger` functions. The Functions MCP extension owns Streamable HTTP,
  tool discovery, protocol lifecycle, and endpoint scaling.
* **Legacy HWC business data** (`shared/data.py`): retained for the original
  HWC demo. It can read a OneLake-backed summary view, with synthetic data as
  the local fallback. The Vendor Contract Assurance Harness uses the fictional
  contract/RFP evidence in `shared/contract_assurance.py`, not this data path.
* **Legacy HWC approvals** (`fabric/approval_notebook.py`): retained for the
  original HWC approval workflow. The Harness demo has no approval step and
  never invokes this notebook or writes an approval record.
* **Observability**: the browser surfaces model/tool activity metadata only.
  Azure Functions supplies platform logs for the MCP runtime. No prompt,
  evidence content, or tool result is copied into the browser execution receipt.

## Prerequisites

* Python 3.13
* Azure Functions Core Tools 4.0.7030 or later
* Azure Developer CLI with the Microsoft Foundry extension
* Access to a configured Microsoft Foundry project and `gpt-5-mini` deployment
* Microsoft Entra credentials available through `DefaultAzureCredential`
* An approved Foundry project connection that can reach the remote MCP endpoint
* Immutable versions for the four demo Skills

## Local setup and demo

```powershell
Set-Location C:\workspace\hosted-agent-mcp\foundry-hosted-agent-mcp-demo
Copy-Item mcp-server\local.settings.json.example mcp-server\local.settings.json
agent\.venv\Scripts\python.exe -m pip install -r agent\requirements-copilot-harness.txt
agent\.venv\Scripts\python.exe -m pip install -r mcp-server\requirements.txt
```

Populate the Foundry and Harness values in the repository root `.env`. The
Harness is deployed and hosted by Foundry; there is intentionally no local
agent loop to debug or start. The MCP endpoint must be remotely reachable from
the Foundry project.

### ARM64 and Docker handoff

The current ARM64 Windows/WSL development path does **not** use Docker. The
Azure Functions MCP runtime image and its Python worker are x64. Running that
image on ARM64 through Docker's amd64/QEMU emulation caused the Python worker
to exit and left the MCP endpoint returning HTTP 503.

Use the native FastMCP compatibility server on ARM64. It exposes the same
tools at the same Streamable HTTP URL and delegates to the same business logic
as the Azure Functions implementation. Azure Functions remains the production
deployment transport. Docker remains suitable on an x64 development host or
as part of an approved x64 deployment workflow.

From PowerShell on the ARM64 Windows host:

```powershell
$env:USE_LOCAL_MCP = "1"
agent\.venv\Scripts\python.exe scripts\start_local.py
```

The equivalent commands from WSL are:

```bash
export USE_LOCAL_MCP=1
./agent/.venv-wsl/bin/python scripts/start_local.py
```

The launcher loads the repository root `.env`. Keep `HWC_DATA_SOURCE=fabric`
and the Fabric SQL endpoint, database, schema, and summary-view coordinates in
that file to use the governed OneLake data. Set `HWC_DATA_SOURCE=synthetic`
only when an offline fallback is intentionally required.

On Windows, install the Fabric SQL driver from an elevated terminal if it is
not already available:

```powershell
winget install --id Microsoft.msodbcsql.18 --exact
```

### Demo frontend

Start the customer-facing demo UI from the repository root:

```powershell
agent\.venv\Scripts\python.exe frontend\server.py
```

Open `http://127.0.0.1:5173`. The root URL opens the managed Copilot Harness
review directly. The browser process is local, but the assurance response comes
from the deployed Foundry Harness, which uses deployed MCP and A2A endpoints.
There is no deterministic Harness test double or custom hosted-orchestrator
fallback in this route.

A local MCP process on port 8001 is needed only for the native/local development
path or the legacy HWC endpoints. The Harness deployment must use the remotely
reachable Azure Functions MCP URL in `MCP_SERVER_URL`; Foundry cannot call
`127.0.0.1`.

## Vendor Contract Assurance

The customer demo has one Foundry Harness orchestrator:
`rsg-contract-assurance-harness`. It coordinates the following independently
deployed capabilities:

1. `contract-evidence-analysis` and `rfp-evidence-analysis` Skills.
2. Generic managed subagents with Harness-owned sessions.
3. `northstar-data-lookup` on `gpt-4.1-mini` over A2A.
4. `northstar-risk-summary` on `gpt-4.1` over A2A.
5. The governed MCP evidence and comparison tools.
6. `parallel-agent-review` for a focused, repeatable multi-agent demonstration.
7. `vendor-chart-workflow` and Code Interpreter for script/chart execution.

The Foundry-managed Harness owns semantic selection, conversation state,
parallel coordination, error interpretation, and final synthesis. Routing is
model-driven and therefore not a guaranteed decision tree; the focused
multi-agent Skill narrows the behavior when the demo must show both external
agents. The browser sends the request and renders metadata-only activity; it
does not select a route or fall back to a custom hosted orchestrator.

Northstar Cloud Services is fictional. Its seeded terms are **demo terms, not
customer facts**, contractual interpretation, or legal advice:

| Topic | RFP commitment | Contract clause | Result |
| --- | --- | --- | --- |
| Uptime | 99.95% | 99.5% | Discrepancy |
| Service credit | 10% | 5% | Discrepancy |
| Breach notification | 24 hours | 72 hours | Discrepancy |
| Data residency | EU | EU | Match |

Stable source IDs are `DEMO-NS-RFP-001` through `004` and
`DEMO-NS-CON-001` through `004`, respectively, in table order. Both MCP
transports expose `retrieve_contract_clauses`, `retrieve_rfp_commitments`, and
the chart-ready `retrieve_vendor_comparison` procedure. Missing vendor/topic
evidence returns no clauses; Skills and agents must abstain. Comparison uses
only governed MCP evidence. No tools modify contracts, Fabric records, or
approvals.

### Customer workflow demonstrations

The UI provides four routes:

1. **Multiple external agents** — selects `parallel-agent-review` and invokes
   `northstar-data-lookup` and `northstar-risk-summary` independently, normally
   in parallel. Verified A2A execution receipts should show both calls; prose
   alone is not treated as proof.
2. **Existing agent tool** — routes one request to the separately deployed
   lookup agent and identifies its model.
3. **Skill: script and chart** — selects `vendor-chart-workflow`, writes a
   Python script, and executes it with Code Interpreter. Browser artifact
   download is currently tabled; chart execution itself remains demonstrable.
4. **Custom MCP procedure** — calls `retrieve_vendor_comparison` directly so
   the customer can compare a Skill-driven workflow with a direct tool route.

These routes do not contain application routing code. The Harness interprets
the request and capability descriptions, selects a route, and returns metadata
about actual tool/agent calls. Earlier custom hosted-A2A rejection notes in
historical deployment records do not apply to this Foundry-native A2A demo:
these target agents expose Foundry-managed A2A endpoints and have been
successfully invoked by the Harness. A different customer project must still
validate its MCP domain allowlist, A2A endpoints, tenant, and identity policy.
Generic subagents are explicitly presented as
anonymous platform-managed helpers, not separately deployed named agents.

### Managed Copilot Harness setup

Install the Harness SDK dependencies:

```powershell
agent\.venv\Scripts\python.exe -m pip install -r agent\requirements-copilot-harness.txt
```

Set these values in the repository root `.env`:

```text
FOUNDRY_PROJECT_ENDPOINT=<foundry-project-endpoint>
AZURE_AI_MODEL_DEPLOYMENT_NAME=<model-deployment-name>
HARNESS_AGENT_NAME=rsg-contract-assurance-harness
MCP_SERVER_URL=<remotely-reachable-mcp-endpoint>
HARNESS_MCP_PROJECT_CONNECTION_ID=<project-connection-id>
HARNESS_LOOKUP_CONNECTION_ID=northstar-lookup-a2a
HARNESS_RISK_CONNECTION_ID=northstar-risk-a2a
HARNESS_CONTRACT_SKILL_VERSION=<immutable-version>
HARNESS_RFP_SKILL_VERSION=<immutable-version>
HARNESS_CHART_SKILL_VERSION=<immutable-version>
HARNESS_PARALLEL_SKILL_VERSION=<immutable-version>
```

Validate the local skill files and configuration without provisioning:

```powershell
agent\.venv\Scripts\python.exe scripts\provision_copilot_harness.py --validate-only
```

Only after an administrator has approved the project connection and remote MCP
access, provision the versioned skills and Harness agent:

```powershell
agent\.venv\Scripts\python.exe scripts\provision_copilot_harness.py
```

The production-shaped Sweden Central definition is in
[deployment/copilot-harness-swedencentral/azure.yaml](deployment/copilot-harness-swedencentral/azure.yaml).
Pin the returned versions in all four `HARNESS_*_SKILL_VERSION` variables
before deployment. Scripted provisioning creates/revisions Skills and the
Harness definition; infrastructure deployment remains a separate,
approval-gated `azd` operation.

Then start the browser frontend normally. The root URL opens the Copilot
Harness page directly and uses server-owned conversation IDs and metadata-only
activity receipts. A failed or
timed-out first response leaves the browser session unresolved instead of
claiming that a different prompt or reset succeeded.

Run an explicit live smoke test only when model usage is approved:

```powershell
agent\.venv\Scripts\python.exe scripts\verify_copilot_harness.py --live
```

### Sessions, Authentication, and Activity

Foundry owns Harness conversation state. The browser gateway stores only the
opaque conversation and response IDs in its server-owned session; these IDs are
never returned to the browser. Each browser session is bound to an HttpOnly,
SameSite cookie. If the first Harness request is lost or times out, the gateway
marks the session unresolved and blocks a different prompt or reset rather than
pretending the remote conversation is safe to replace.

The browser process authenticates to Foundry with `DefaultAzureCredential`.
The Harness reaches the MCP server through
`HARNESS_MCP_PROJECT_CONNECTION_ID`; the allowlist exposes the contract, RFP,
and comparison retrieval tools. No credential, prompt, document bytes, or tool result is
added to the activity receipts shown by the UI.

Reset starts a new local conversation reference without making any claim that
remote Foundry history was deleted. The demo does not issue a Foundry
conversation-deletion request, so previously stored Responses/conversation
history remains subject to the Foundry project’s retention policy. For a
production multi-user deployment, replace the loopback demo server with an
authenticated gateway, define deletion semantics, and establish retention and
access policies for the managed Foundry conversation.

## Legacy HWC OneLake configuration

This section belongs to the original HWC exception/approval demonstration. It
is not used by the Vendor Contract Assurance Harness, its Skills, or its A2A
agents. The Harness obtains fictional contract/RFP evidence from the governed
MCP tools instead.

The governed business source uses these configured Fabric objects:

* Workspace: `<fabric-workspace-name>`
* Workspace ID: `<fabric-workspace-id>`
* Lakehouse: `<fabric-lakehouse-name>`
* Lakehouse ID: `<fabric-lakehouse-id>`
* Table: `dbo.<source-table-name>`
* Summary view: `dbo.<summary-view-name>`
* Approval notebook: `<fabric-approval-notebook-id>`

Provide the environment-specific coordinates in `.env` and
`mcp-server/local.settings.json` using the committed examples. Copy the latter
to `mcp-server/local.settings.json` before starting the Functions host. The
local file is ignored by Git because it is the place for runtime secrets and
local overrides.

The identity used to run the host needs read access to the Fabric Lakehouse and
permission to run the configured notebook. Provisioning or updating the
notebook requires Fabric workspace Contributor and `Notebook.ReadWrite.All` or
`Item.ReadWrite.All`. OneLake DFS access uses a Microsoft Entra token for
`https://storage.azure.com/`. A quick connectivity check lists the governed
schema at:

```text
https://onelake.dfs.fabric.microsoft.com/<workspace-id>/<lakehouse-id>/Tables/dbo
```

The expected entries are the configured source table and summary view. Read
access uses that source; approval writes are isolated in the append-only
`action_approvals` table and require an explicit approver identity.

## Tests

```powershell
agent\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Tests cover managed and native MCP registration parity, validation, scoped
comparison behavior, Harness receipt verification, browser-session ownership,
retry/session safeguards, and the legacy deterministic demo evaluations. See [evaluation.md](evaluation.md),
[docs/architecture.md](docs/architecture.md), and [docs/poc-plan.md](docs/poc-plan.md).

## Azure deployment (approval required)

Deployment is not part of local setup. Before any deployment, complete the
resource, identity, networking, observability, SKU, and cost sections in
`.azure/deployment-plan.md`; run Azure validation; review the resulting plan;
and obtain explicit approval. The managed MCP endpoint must be deployed and its
URL configured before deploying the Harness because the managed agent cannot
reach `127.0.0.1`. The deployed path is `/runtime/webhooks/mcp`. The MCP
service's `prepackage` hook stages both the Function source and shared synthetic
data under `.azure/mcp-server`.

Cleanup: first list resources with `az resource list --resource-group
<resource-group> -o table`, confirm the list with the owner, then run
`azd down` only after explicit approval. This repository never deletes Azure
resources automatically.

### Deployment networking note

The project Storage Account may have `publicNetworkAccess: Disabled` because
of an effective organization policy. This is an operational deployment note,
not a limitation of the application. If package upload is unavailable from the
developer machine, use the approved private build path with access to the
Storage private endpoint, or the organization-approved policy exception route.
The Function App's managed identity and data-plane roles remain unchanged.

## Security model and limitations

Microsoft Entra authentication must be enforced at the deployed Functions
ingress, with managed identity and least-privilege RBAC used between services.
The MCP extension webhook is anonymous because platform Easy Auth owns that
boundary; do not deploy it publicly without Easy Auth. The sample approval UI
accepts an approver identifier for demonstration; production must derive that
identity from authenticated claims rather than trusting free-text input.

## Troubleshooting

* `Connection refused`: run `func start --port 8001` from `mcp-server`.
* MCP initialization failure: verify Core Tools is 4.0.7030 or later and
  `MCP_SERVER_URL` ends with `/runtime/webhooks/mcp`.
* `The Azure Functions Python worker does not support windows-arm64`: do not
  run the Functions host directly on Windows ARM64. Use an x64 Windows/Linux
  host or a supported x64 container host. On an ARM64 WSL distribution,
  installing Python 3.13 in a virtualenv is not enough: Core Tools still
  launches its bundled `linux-arm64` Python worker, which cannot load the
  MCP-capable Python 3.13 dependencies.
* `FunctionApp object has no attribute mcp_tool`: install the dependencies
  from `mcp-server/requirements.txt`. The managed MCP decorators require
  `azure-functions==2.3.0`, Python 3.13, and the current Azure Functions Core
  Tools runtime. Keep this version pinned; older 1.x releases do not provide
  the `mcp_tool` decorator.
* `Secret initialization from Blob storage failed`: for local development,
  set `AzureWebJobsSecretStorageType` to `Files` in
  `mcp-server/local.settings.json`. This avoids requiring Azurite or an Azure
  Storage connection just to start the local host.
* `No module named shared` when starting from `mcp-server`: include the repo
  root on `PYTHONPATH`:

  ```bash
  cd mcp-server
  PYTHONPATH=.. func start --port 8001
  ```

  On a Linux or WSL host, install dependencies once before starting:

  ```bash
  python3.13 -m venv .venv-wsl
  .venv-wsl/bin/python -m pip install -r mcp-server/requirements.txt
  ```

* Remote `401`: verify Easy Auth configuration and the agent managed-identity
  token audience.
* Stale demo state: restart the MCP server.
