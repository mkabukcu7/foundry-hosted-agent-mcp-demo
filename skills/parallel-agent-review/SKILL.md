---
name: parallel-agent-review
description: Coordinate two explicitly named external A2A agents in parallel for Northstar vendor evidence and operational-risk analysis, then synthesize both results. Use for requests that ask to compare findings from multiple agents, demonstrate multi-agent routing, or invoke northstar_data_lookup and northstar_risk_summary together.
---

# Parallel external-agent review

1. Call `northstar_data_lookup` and `northstar_risk_summary` as two independent A2A tools.
2. Run both calls in parallel when the requests do not depend on one another.
3. Ask the lookup agent for cited contract and RFP evidence for the requested vendor/topic.
4. Ask the risk agent for operational implications of the same evidence.
5. Do not substitute direct MCP calls for either required A2A agent.
6. Wait for both calls to complete, then synthesize the answers and explicitly name both agents and their models:
   - `northstar_data_lookup`: `gpt-4.1-mini`
   - `northstar_risk_summary`: `gpt-4.1`
7. If either external agent fails, report that agent as unavailable; never claim it ran.
