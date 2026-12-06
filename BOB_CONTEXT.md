# Context for IBM Bob (paste into Bob's rules/custom instructions, or keep in repo root)

Project: Dynamic Topology Reconfiguration Agent (DTRA) - an agentic layer ABOVE a refinery/subsea
safety system. It verifies a threat, plans a local re-route within a safety envelope, and executes only
through an independent validator, under operator supervision. It never replaces SIS/ESD.

Non-negotiable architecture rules (do not violate when editing):
1. dtra/safety.py must NOT import from dtra/agent.py (independence of the validator).
2. The agent may only command valves in the allowlist (category "control"/"bypass"); never "esdv".
3. The LLM (watsonx.ai Granite, dtra/explain.py) only EXPLAINS; it never decides or issues commands.
4. Suspicious data (physics mismatch / flat-line / failed voting) -> downgrade to operator approval.
5. Agent fault -> fail-safe to conventional ESD. Operator ESD button bypasses the agent entirely.
6. Every decision and operator action goes to the hash-chained audit log.
7. Keep `pytest` green.

Suggested next tasks for Bob:
- Replace dtra/model.py hydraulics with a PINN / surrogate model trained on simulator data (watsonx.ai Studio).
- Add real data connectors (OPC UA Secure) behind the same observe()/solve() interface.
- Add shadow-mode runner (propose only, log operator decision for comparison) - proposal section 12.
- Add HAZOP/LOPA traceability tags to each plan type.
