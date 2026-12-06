"""CLI demo:  python run_demo.py [scenario] [auto|semi|manual]"""
import json, sys
from dtra.agent import Mode
from dtra.scenarios import SCENARIOS, Session


def show(title, r):
    r = {k: v for k, v in r.items() if k != "timeline"}
    print(f"\n=== {title} ===\n{json.dumps(r, indent=2, default=str, ensure_ascii=False)}")


def main():
    names = [sys.argv[1]] if len(sys.argv) > 1 else [n for n in SCENARIOS if n != "normal"]
    mode = Mode(sys.argv[2]) if len(sys.argv) > 2 else Mode.SEMI
    for n in names:
        s = Session(n, mode)
        before = s.plant.solve()
        print(f"\n######## {n} | mode={mode.value} | throughput before: {before['throughput_pct']:.1f}%")
        r = s.step(); show("agent", r)
        if r["status"] == "AWAITING_APPROVAL":
            if r.get("suspicious"):
                show("operator rejects (suspicious data)",
                     s.agent.reject("operator_01", "suspicious sensor data"))
            else:
                show("operator approves", s.agent.approve("operator_01"))
        print("audit chain valid:", s.agent.audit.verify(), f"({len(s.agent.audit.entries)} entries)")


if __name__ == "__main__":
    main()
