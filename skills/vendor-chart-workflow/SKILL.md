---
name: vendor-chart-workflow
description: Turn a request for a vendor contract/RFP comparison chart into a repeatable evidence lookup, script, execution, and downloadable chart artifact. Use when the user asks to visualize, chart, script, plot, generate a file, or demonstrate the full analysis workflow.
---

# Vendor comparison chart workflow

1. Interpret the request and identify the fictional `vendor_id` and optional topic. Use `northstar-demo` when the user says "this vendor".
2. Call the `retrieve_vendor_comparison` MCP procedure. Treat its comparison rows and source IDs as the only business evidence.
3. Write a Python script that creates a chart from the returned numeric/category fields. Do not hard-code retrieved values.
4. Run the script with Code Interpreter and save:
   - `vendor_comparison.py`
   - `vendor_comparison.png`
5. After execution, read the two files and print one bounded handoff marker per file so the browser gateway can decode and offer the artifact:
   `HARNESS_ARTIFACT:<filename>:<base64-content>`
   Keep each file below 5 MB. Do not repeat the encoded payload in the answer text.
6. Return the script file and chart artifact. In the written summary, explain the chart and cite every source ID used by the comparison.
7. Never claim a script or artifact exists unless Code Interpreter created it successfully.
8. Keep the workflow read-only. Do not alter contracts, RFP records, approvals, or production systems.
