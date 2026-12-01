# Sweden Central Copilot Harness

This isolated azd project provisions only the Foundry resources needed for the
managed Copilot Harness demo. It reuses the existing MCP Function endpoint and
does not provision a second Function, storage account, VNet, or ACR.

## Deployed resources

- Resource group: `rg-contract-harness-swedencentral`
- Foundry account: `cog-kctaaf6ttzh5k`
- Foundry project: `contract-harness-swedencentral`
- Region: `swedencentral`
- Harness model: `gpt-5-mini`
- External agent models: `gpt-4.1-mini` and `gpt-4.1`
- Harness agent: `rsg-contract-assurance-harness`
- External agents: `northstar-data-lookup`, `northstar-risk-summary`
- MCP connection: `rsg-governed-evidence`
- A2A connections: `northstar-lookup-a2a`, `northstar-risk-a2a`
- Skills: `contract-evidence-analysis:1`, `rfp-evidence-analysis:1`,
  `vendor-chart-workflow:2`, `parallel-agent-review:1`

The MCP connection uses the Harness agent identity and authenticates to the
existing Function Easy Auth endpoint. The Function allow-list contains that
agent identity. Both external agents expose incoming A2A endpoints and the
Harness has Foundry Agent Consumer permission on the project.

The customer demo's **Multiple external agents** route selects
`parallel-agent-review` by description and shows two separate A2A calls:

1. `northstar-data-lookup` on `gpt-4.1-mini` retrieves cited source records.
2. `northstar-risk-summary` on `gpt-4.1` summarizes operational implications.

The application adds no orchestration routing code; it only displays the
metadata-only activity returned by Foundry.

## Repository deployment

From this directory:

```powershell
$env:AZURE_DEV_USER_AGENT = "microsoft_foundry_skill"
$env:AZD_ALPHA_ENABLE_AGENTS_MANAGED_HARNESS = "true"
azd provision
azd deploy rsg-contract-assurance-harness
azd deploy northstar-data-lookup
azd deploy northstar-risk-summary
azd ai agent invoke rsg-contract-assurance-harness "Compare this vendor's contract with its RFP commitments for northstar-demo."
```

Provisioning and deployment require the approved MCP connection and a Sweden
Central Foundry environment selected in azd. Do not run these commands against
the repository root, whose environment may target a different deployment.
