# HWC Architecture Discussion

## Operating Model

Microsoft Foundry owns the Copilot Harness runtime, model connection, scaling,
managed agent loop, and agent lifecycle. The Azure Functions MCP extension
owns the Streamable HTTP endpoint, discovery, protocol lifecycle, hosting, and
scaling. HWC owns the agent instructions, tool logic, source-system
authorization, data classification, evaluations, and approval policy. Platform
teams retain control of network ingress, identity, API policy, telemetry
retention, and incident response.

## Trust Boundaries

```mermaid
flowchart LR
  U[Authorized HWC user] -->|Entra token| F[Microsoft Foundry]
  F -->|Project connection or managed identity| G{API Management optional}
   G -->|Validated MCP request| M[Azure Functions managed MCP extension]
  M -->|Workload identity and least privilege| D[(HWC data services)]
  F --> O[Application Insights]
  M --> O
```

1. **User to Foundry:** Microsoft Entra authenticates the caller. Foundry RBAC
   controls who can invoke, edit, evaluate, or administer the agent.
2. **Foundry to MCP:** The hosted agent uses a managed identity. Functions Easy
   Auth validates audience and issuer before the managed MCP webhook receives
   the request.
3. **MCP to data:** Each connector receives only the read or proposal permission
   required by its tool. The MCP service does not inherit broad user credentials.
4. **Action boundary:** Read tools may return governed records. Write-like tools
   create proposals only; a separate human approval and execution service is
   required before production actions exist.
5. **Telemetry boundary:** Operational metadata flows to Application Insights.
   Prompts, completions, tool arguments, and results remain disabled unless HWC
   approves their classification, redaction, access, and retention controls.

## API Management

API Management is optional for the pilot and useful when HWC needs a stable
enterprise endpoint, JWT and managed-identity policy, rate limits, quotas,
request-size controls, private ingress, version routing, or centralized audit.
It does not replace authorization inside a tool: the MCP server must still
enforce entity and operation-level access.

## OneLake Alignment

The MCP contract should remain stable while synthetic repositories are replaced
with governed adapters. A future OneLake adapter can query curated shortcuts,
lakehouses, or warehouse views using workload identity and existing Fabric
permissions. Return source identifiers and freshness metadata, avoid exposing
raw zones directly, and apply row/column security in the serving layer rather
than relying on agent instructions. SharePoint or business APIs remain separate
adapters behind the same policy and telemetry boundary.

## Contract Assurance Extension

The optional contract-assurance path is separate from the HWC deterministic UI:

```mermaid
flowchart LR
   UI[Assurance browser client] -->|Responses API| H[Foundry Copilot Harness]
   H -->|Managed subagent capability| C[Contract Evidence Skill]
   H -->|Managed subagent capability| R[RFP Evidence Skill]
   H -->|Allowlisted read-only MCP| M[Governed evidence server]
   M --> CT[(Fictional contract clauses)]
   M --> RT[(Fictional RFP commitments)]
```

The Harness owns conversation history and selects the versioned Skills or
managed subagents needed for each request. The browser gateway retains the
server-owned conversation ID, checks browser ownership, and exposes metadata-only
MCP activity. There is no alternate custom hosted-agent transport in the active
deployment or browser path. A lost first response leaves the session unresolved
rather than creating a replacement conversation and hiding the ambiguity.

## Production Decisions

- Public versus private MCP ingress and DNS resolution from Foundry
- Managed identities, token audiences, and exact RBAC assignments
- APIM requirement, tier, policies, and ownership
- Data classification, residency, retention, and telemetry sampling
- OneLake/Fabric capacity, serving endpoint, and security model
- Availability target, regional strategy, quotas, budget, and support ownership