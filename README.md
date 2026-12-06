# DTRA - Dynamic Topology Reconfiguration Agent (MVP)

Working MVP of the proposal: an AI agent layer above the safety system that, on a verified threat,
re-routes flow locally instead of shutting down the whole plant, under operator supervision.

## What the MVP implements (mapped to the proposal)
| Proposal section | In code |
|---|---|
| 2 Sensing & verification (2oo3 voting) | `dtra/sensors.py`, `Agent._refinery` |
| 2 Decision within Safety Envelope | `Agent._plan_leak` (searches bypass openings, picks max throughput / min pressure) |
| 2 Valve stroke time / water hammer | `CommandValidator.required_ramp`, `safety.execute` (second-by-second ramp) |
| 3 Scenario 1: H2S leak | `Session("h2s_leak")` -> isolate unit B + bypass -> ~83% throughput |
| 3 Scenario 2: hydrate blockage | `Session("hydrate")` -> redistribute + max MEG; depressurisation advisory only |
| 5 Auto / Operator-Approval / Manual, lockout, manual ESD, audit | `Agent.set_mode/lockout_valve/manual_esd`, `audit.py` |
| 6 Spoofed data -> human approval; independent validator; allowlist | `h2s_leak_spoofed` scenario, `safety.py` |
| 7 BPCS vs SIS (agent never touches ESDV) | allowlist excludes `esdv` |
| 8 When NOT to adapt (fire, large leak, no safe path) | `ESD_RECOMMENDED` outcomes |
| 10 Explainability | `explain.py` (watsonx.ai Granite or offline template) |

**Not in the MVP (honest scope):** the plant is a simplified hydraulic surrogate (not Navier-Stokes/PINN),
no real DCS/SCADA/OPC UA link, no HAZOP/SIL certification. Numbers (e.g. 83%) are simulation outputs of
this toy model, not validated results.

## Run locally
```bash
pip install -r requirements.txt
pytest -q                      # 12 tests
python run_demo.py             # all scenarios in the terminal
python run_demo.py h2s_leak auto
uvicorn dtra.api:app --port 8000   # operator console at http://localhost:8000
```
Try in the console: load `h2s_leak` (semi) -> Run step -> Approve. Then `h2s_leak_spoofed` in **auto**
(agent downgrades to approval). Lock out `V_BYP` before a step to see the ESD recommendation.

## Run with IBM watsonx / IBM Bob
1. **IBM Bob:** open this folder as the workspace; add `BOB_CONTEXT.md` as project rules/instructions so
   Bob respects the safety architecture when extending the code. Ask Bob to run `pytest` and explain/extend modules.
2. **watsonx.ai (LLM explanations):** create a watsonx.ai project, copy `.env.example` to `.env`, fill in
   API key + project ID (check the model ID is available in your region), then:
   ```bash
   export $(grep -v '^#' .env | xargs) && uvicorn dtra.api:app --port 8000
   ```
   Without credentials the agent works offline using template explanations.
3. **Deployment:** the API is a standard FastAPI app (`dtra.api:app`) - deploy on IBM Code Engine / OpenShift,
   or call the endpoints (`/step`, `/approve`, `/mode`, `/lockout`, `/esd`, `/audit`) from a watsonx Orchestrate skill.

## Layout
```
dtra/model.py      plant + subsea surrogates     dtra/safety.py   envelope, validator, ramped executor
dtra/agent.py      verify/decide/modes/failsafe   dtra/sensors.py  voting, physics check, flat-line
dtra/audit.py      hash-chained log               dtra/explain.py  watsonx.ai explainer (+ fallback)
dtra/scenarios.py  scenarios + Session            dtra/api.py + static/index.html  console
tests/test_dtra.py run_demo.py  BOB_CONTEXT.md
```
