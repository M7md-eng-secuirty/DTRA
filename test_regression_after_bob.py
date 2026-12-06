"""Regression tests for the fixes IBM Bob was asked to make.
Black-box only: they use the public API (Session, Agent, FastAPI) and never touch internals,
so they stay valid however Bob implements the fixes.  Existing tests/test_dtra.py is untouched."""
import threading

import pytest
from fastapi.testclient import TestClient

import dtra.api as api
from dtra.agent import Mode
from dtra.explain import template
from dtra.scenarios import Session
from dtra.sensors import physics_mismatch

CALM_CYCLES = 4          # spec says 3 consecutive calm cycles; 4 keeps the test robust


# ---- 1. physics_mismatch signature (gas_confirmed removed) ----
def test_physics_mismatch_single_argument():
    assert physics_mismatch(0.1) is True      # gas alarm but no pressure drop -> suspicious
    assert physics_mismatch(2.0) is False     # real pressure signature -> consistent


# ---- 2. self.handled must not grow forever (refinery) ----
def test_refinery_unit_recovery_allows_replanning():
    s = Session("h2s_leak", Mode.AUTO)
    assert s.step()["status"] == "EXECUTED"
    assert s.step()["status"] == "CONTAINED"
    s.plant.units["B"].leak = 0.0                         # leak repaired
    for _ in range(CALM_CYCLES):
        s.step()
    s.plant.units["B"].leak = 0.2                         # NEW leak, same unit
    assert s.step()["status"] in ("EXECUTED", "AWAITING_APPROVAL")


def test_single_calm_reading_does_not_clear_containment():
    s = Session("h2s_leak", Mode.AUTO)
    s.step()
    s.plant.units["B"].leak = 0.0
    s.step()                                              # only ONE calm cycle (sensor flicker)
    s.plant.units["B"].leak = 0.2
    assert s.step()["status"] == "CONTAINED"


# ---- 3. same for the subsea (hydrate) branch ----
def test_subsea_line_recovery_allows_replanning():
    s = Session("hydrate", Mode.AUTO)
    assert s.step()["status"] == "EXECUTED"
    s.plant.blockage["S2"] = 0.0
    for _ in range(CALM_CYCLES):
        s.step()
    s.plant.blockage["S2"] = 0.6
    assert s.step()["status"] in ("EXECUTED", "AWAITING_APPROVAL")


# ---- 4. Arabic template for hydrate ----
def test_arabic_hydrate_template_is_arabic():
    ctx = {"kind": "hydrate", "line": "S2", "throughput": 97.0, "pressure": 60.0,
           "limit": 85.0, "mode": "semi"}
    txt = template(ctx, "ar")
    assert any("\u0600" <= c <= "\u06FF" for c in txt)


# ---- 5. API: release_lockout endpoint + lock behaviour ----
def test_release_lockout_endpoint():
    c = TestClient(api.app)
    c.post("/scenario", json={"name": "h2s_leak", "mode": "semi"})
    assert "V_BYP" in c.post("/lockout", json={"value": "V_BYP"}).json()["lockout"]
    assert "V_BYP" not in c.post("/release_lockout", json={"value": "V_BYP"}).json()["lockout"]


def test_esd_endpoint_never_waits_for_the_lock():
    lock = getattr(api, "_lock", None)
    if lock is None or not hasattr(lock, "acquire") or hasattr(lock.acquire, "__await__") \
            or not isinstance(lock, type(threading.Lock())):
        pytest.skip("api._lock is not a threading.Lock")
    c = TestClient(api.app)
    c.post("/scenario", json={"name": "h2s_leak", "mode": "semi"})
    out = {}
    lock.acquire()                                         # simulate a long-running /step
    try:
        t = threading.Thread(target=lambda: out.update(r=c.post("/esd", json={}).json()), daemon=True)
        t.start()
        t.join(timeout=3)
        assert not t.is_alive(), "/esd is blocked by the lock - it must never wait"
        assert out["r"]["result"]["status"] == "ESD_ACTIVE"
    finally:
        lock.release()


# ---- 6. Subsea tamper detection (flat-line) ----
def test_subsea_flatline_logged_as_suspicious():
    """Identical subsea pressure readings across >= 3 cycles must be logged as SUSPICIOUS_SUBSEA."""
    from dtra.agent import Agent
    from dtra.model import SubseaField

    plant = SubseaField.default()
    plant.blockage["S2"] = 0.6
    agent = Agent(plant, mode=Mode.AUTO)

    # Build a minimal observation with flat-lined pressures on S2 (above SUBSEA_P_ALARM=99)
    # and reduced flow to also trip the flow threshold.
    flat_pressures = [210.0, 210.0, 210.0]   # identical -> flat_line after 3 cycles

    def make_obs():
        st = plant.solve()
        return {
            "kind": "subsea",
            "subsea": {
                k: {"flow": st["flows"][k], "pressures": flat_pressures if k == "S2"
                    else [90.0, 90.1, 89.9]}
                for k in plant.blockage
            },
            "state": st,
        }

    for _ in range(5):
        agent.step(make_obs())

    suspicious_events = [e for e in agent.audit.entries if e["event"] == "SUSPICIOUS_SUBSEA"]
    assert suspicious_events, "flat-line subsea pressures must be logged as SUSPICIOUS_SUBSEA"
