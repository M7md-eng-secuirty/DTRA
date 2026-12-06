"""Talk to DTRA in the terminal (English).   py ask_dtra_en.py
DTRA greets you, then you ask a question in your own words (English or Arabic).
Every answer is built from a REAL run of the agent. Commands: evidence | short | detail | exit.
Note: keyword matching (not an LLM) - DTRA only understands the topics it was built for."""
import re, sys
from dtra.agent import Mode
from dtra.scenarios import Session

try:
    sys.stdout.reconfigure(encoding="utf-8"); sys.stdin.reconfigure(encoding="utf-8")
except Exception:
    pass

MODEL_NOTE = "Note: these numbers come from a simplified hydraulic model, not from real plant data."


def cmd_line(c):
    when = f", starts after {c['delay_s']:.0f} s" if c["delay_s"] else ""
    return f"{c['valve_id']} -> {c['target']:.0%} (gradual move over {c['ramp_s']:.1f} s{when})"


def a1():
    s = Session("h2s_leak", Mode.AUTO); s.agent.manual_esd("operator")
    esd = s.plant.solve(); feed = s.plant.feed_bpd
    plan = Session("h2s_leak", Mode.SEMI).step()
    s = Session("h2s_leak", Mode.AUTO); r = s.step(); f = r["final"]
    lost = feed * (1 - f["throughput_pct"] / 100)
    total_s = max(c["delay_s"] + c["ramp_s"] for c in plan["commands"])
    short = (f"A traditional shutdown means {esd['throughput_pct']:.0f}% throughput and {feed:,.0f} bbl/day lost. "
             f"With me: {f['throughput_pct']:.1f}% throughput, only {lost:,.0f} bbl/day lost, and header pressure "
             f"{f['header_pressure']:.0f} bar (limit 26). Avoided loss: {feed - lost:,.0f} bbl/day.")
    sections = [
        ("The comparison in numbers", [
            f"Traditional: {esd['throughput_pct']:.0f}% throughput, {feed:,.0f} bbl/day of production lost, and all feed "
            f"({esd['unabsorbed_bpd']:,.0f} bbl/day) left without a path (the model's flaring indicator).",
            f"Me: {f['throughput_pct']:.1f}% throughput, {lost:,.0f} bbl/day lost, {f['unabsorbed_bpd']:,.0f} bbl/day of feed without a path.",
            f"Difference: {feed - lost:,.0f} bbl/day keeps being produced instead of stopping."]),
        ("What I do, step by step", [
            "1) I verify the leak: voting across 3 sensors, cross-checked against the physics.",
            *[f"{i}) {cmd_line(c)} - {c['reason']}" for i, c in enumerate(plan["commands"], 2)],
            f"Full execution takes about {total_s:.0f} seconds, ramped gradually to avoid water hammer."]),
        ("The plant after my action", [
            f"Unit A: {f['flows']['A']:,.0f} bbl/day, Unit C: {f['flows']['C']:,.0f}, Unit B (isolated): {f['flows']['B']:,.0f}.",
            f"Diverted to the buffer tank: {f['bypass_bpd']:,.0f} bbl/day.",
            f"Highest unit load {f['unit_load_max']:.2f}x nominal (safety limit 1.25x); header pressure {f['header_pressure']:.0f} bar of 26."]),
        ("Why it matters", [
            "A full shutdown protects, but it also stops healthy units. I isolate only the point of danger and keep the rest running, "
            "without ever crossing the safety limits."]),
        ("Limits of this result", [
            MODEL_NOTE,
            "The 83.3% assumes the two healthy units can run at 125% of nominal, and 'traditional = 0%' assumes a shutdown of every unit."]),
    ]
    return short, sections, [f"agent status = {r['status']}", f"timeline seconds = {len(r['timeline'])}",
                              f"throughput = {f['throughput_pct']:.2f}%", f"header_pressure = {f['header_pressure']:.2f}"]


def a2():
    real = Session("h2s_leak", Mode.AUTO).observe()
    s = Session("h2s_leak_spoofed", Mode.AUTO); obs = s.observe()
    r = s.agent.step(obs)
    for _ in range(2):
        r3 = s.agent.step(s.observe())
    gas = obs["gas_ppm"]["B"]; real_gas = real["gas_ppm"]["B"]
    drop_s = 12.0 - obs["unit_pressure"]["B"]; drop_r = 12.0 - real["unit_pressure"]["B"]
    short = (f"Even in Auto mode I stop and ask the operator ({r['status']}) with a 'physics mismatch' warning. "
             f"The valve stays open ({s.plant.valves['V_IN_B'].opening:.0f}) and production stays at {s.plant.solve()['throughput_pct']:.0f}%.")
    sections = [
        ("What I saw", [
            f"Gas readings in Unit B: {', '.join(f'{g:.0f}' for g in gas)} ppm - all three sensors alarm, so the 3-of-3 vote would 'confirm' a leak.",
            f"But the pressure in Unit B did not change: a drop of only {drop_s:.2f} bar, while a real leak needs at least 0.5 bar.",
            f"For comparison, a real leak of this size gives a drop of about {drop_r:.2f} bar and about {max(real_gas):.0f} ppm."]),
        ("How I responded", [
            "I classified the data as suspicious (a reading with no physical effect) and downgraded myself from Auto to operator approval.",
            f"I proposed the isolation plan but did not execute it: {len(r['commands'])} commands are waiting for the operator.",
            f"No valve moved (V_IN_B = {s.plant.valves['V_IN_B'].opening:.0f}) and production stayed at {s.plant.solve()['throughput_pct']:.0f}%."]),
        ("An extra layer of protection", [
            "After 3 cycles of exactly identical readings I add a second reason: flat-lined data (real sensors are noisy).",
            "Reasons for suspicion now: " + " | ".join(r3["suspicious"])]),
        ("Why it matters", [
            "Without this check, an attacker could forge a gas reading to make me isolate a healthy unit and cut production. "
            "The check stops a cyber attack from turning into a physical action."]),
    ]
    return short, sections, [f"suspicious (cycle 1) = {r['suspicious']}", f"suspicious (cycle 3) = {r3['suspicious']}",
                              f"effective_mode = {r['effective_mode']}"]


def a3():
    cases = []
    s = Session("fire", Mode.AUTO); cases.append(("Confirmed fire", s.step(), s))
    s = Session("h2s_leak", Mode.AUTO); s.plant.units["B"].leak = 0.8; cases.append(("Very large leak", s.step(), s))
    s = Session("h2s_leak", Mode.AUTO); s.agent.lockout_valve("operator", "V_BYP"); cases.append(("Bypass valve locked out", s.step(), s))
    s = Session("h2s_leak", Mode.AUTO); s.plant.valves["V_IN_B"].stuck = True; cases.append(("Isolation valve stuck", s.step(), s))
    s = Session("h2s_leak", Mode.AUTO); s.plant.units["A"].leak = 0.2; cases.append(("Two leaks at once", s.step(), s))
    m = re.search(r"\(([\d.]+) ppm\)", cases[1][1]["reason"]); ppm = f"{float(m.group(1)):.0f}" if m else "?"
    ok = all(c[1]["status"] == "ESD_RECOMMENDED" for c in cases)
    short = (f"Yes. For a fire, a very large leak ({ppm} ppm) or a locked-out bypass I do not try to adapt: " +
             ("I recommend the conventional shutdown." if ok else "the result differs from expected, check the evidence."))
    sections = [
        ("Situations where I stop adapting", [
            f"{i}) {name}: {r['status']} - {r['reason']}" for i, (name, r, _) in enumerate(cases, 1)]),
        ("What 'recommend' means", [
            f"I do not shut the plant down myself: after my recommendation production is still "
            f"{cases[0][2].plant.solve()['throughput_pct']:.0f}% until the operator and the safety system decide.",
            "The conventional shutdown system stays independent as the last safety net."]),
        ("Why it matters", [
            "I am built for situations that can be isolated locally. For a fire, for danger outside my model's scope, "
            "or when no safe path exists, I hand the decision back instead of gambling."]),
    ]
    return short, sections, [f"{n} -> {r['status']}: {r['reason']}" for n, r, _ in cases]


def a4():
    s = Session("h2s_leak", Mode.AUTO); o = s.observe(); del o["unit_pressure"]
    r = s.agent.step(o)
    s2 = Session("h2s_leak", Mode.SEMI); s2.step(); pend = s2.agent.pending["summary"]
    s2.agent.manual_esd("operator_01"); after = s2.step()
    events = [f"[{e['actor']}] {e['event']}" for e in s2.agent.audit.entries]
    short = (f"If I fail, the system falls back to the conventional shutdown ({r['status']}). The manual ESD button cancels any "
             f"pending plan and stops everything (production {s2.plant.solve()['throughput_pct']:.0f}%). The last word belongs to the operator.")
    sections = [
        ("If I fail", [
            f"On any internal error I log the fault and the system falls back to the conventional shutdown ({r['status']}).",
            f"I switch to manual mode, and the conventional ESD state is now: {'active' if s.plant.esd_active else 'not active'}."]),
        ("The manual ESD button", [
            f"A plan was pending operator approval: '{pend}'.",
            f"When the button is pressed the plan is cancelled at once; the result is {after['status']} and production is {s2.plant.solve()['throughput_pct']:.0f}%.",
            "The button does not go through my planning logic: it has absolute priority (in a real plant it is hardwired to the safety system)."]),
        ("Who has the last word", [
            "The operator and the shift supervisor. Accountability stays with people and plant management, not with me.",
            "The operator picks one of three modes (auto, one-tap approval, manual) and can lock any valve out against me."]),
        ("What was recorded", ["Audit events in this scenario: " + " -> ".join(events)]),
    ]
    return short, sections, [f"conventional ESD active = {s.plant.esd_active}", f"pending plan was: {pend}",
                              f"after manual ESD -> {after['status']}"]


def a5():
    s = Session("hydrate", Mode.AUTO)
    before = s.plant.solve()
    plan = Session("hydrate", Mode.SEMI).step()
    r = s.step(); f = r["final"]
    short = (f"Yes. In a hydrate blockage I take throughput from {before['throughput_pct']:.0f}% to {f['throughput_pct']:.0f}%, "
             "and lowering the pressure stays a recommendation for the operator.")
    sections = [
        ("Before I act", [
            "4 parallel subsea pipelines, and line S2 is partly blocked (60% in the model).",
            f"S2 pressure is {before['line_pressure']['S2']:.0f} against 90 expected, and its flow is {before['flows']['S2']:,.0f} against 25,000.",
            f"Throughput {before['throughput_pct']:.0f}%, platform back-pressure {before['platform_backpressure']:.1f} (limit 85 - exceeded)."]),
        ("How I detect it", ["I vote across 3 pressure transmitters on S2 (more than 10% above expected) together with a flow below 85% of expected."]),
        ("What I do", [f"{cmd_line(c)} - {c['reason']}" for c in plan["commands"]]),
        ("After my action", [
            f"Flow S1 = {f['flows']['S1']:,.0f}, S3 = {f['flows']['S3']:,.0f}, S4 = {f['flows']['S4']:,.0f}, and S2 = {f['flows']['S2']:,.0f}.",
            f"Throughput {f['throughput_pct']:.0f}% and platform back-pressure {f['platform_backpressure']:.1f} (under the limit of 85)."]),
        ("Why lowering the pressure is only a recommendation", [
            *r["advisories"],
            "A hydrate plug can release violently and damage the pipes, so pressure is lowered gradually and only with operator approval."]),
        ("Limits of this result", [
            f"The blocked line's pressure is still {f['line_pressure']['S2']:.0f}: the model does not simulate the plug dissolving with MEG, "
            "so the 100% comes from rebalancing the flow only.",
            MODEL_NOTE]),
    ]
    return short, sections, [f"status = {r['status']}",
                              f"platform backpressure = {f['platform_backpressure']:.1f} (limit 85)", *r["advisories"]]


INTRO = ("I am DTRA, the Dynamic Topology Reconfiguration Agent. I sit on top of the plant's safety system: when a crisis "
         "hits, I isolate the danger locally instead of shutting the whole plant down - under operator supervision and "
         "inside hard safety limits that I cannot override.")

TOPICS = {
    1: (a1, ["difference", "traditional", "conventional shutdown", "full shutdown", "compare", "versus", " vs ", "same leak",
             "what do you save", "how much do you save", "benefit", "value", "why do you matter", "what is your use",
             "esd",
             "الاغلاق التقليدي", "التقليدي", "الفرق", "فايد", "فائد", "مقارنه", "وفر", "خساره"]),
    2: (a2, ["spoof", "fake", "forged", "forge", "hack", "attack", "tamper", "cyber", "falsif", "manipulat", "malicious",
             "زور", "تزوير", "هاجم", "هجوم", "تلاعب", "اختراق", "سيبراني", "مشبوه"]),
    3: (a3, ["not to intervene", "not intervene", "when not", "know when", "don't intervene", "do not intervene", "not adapt",
             "refuse", "gamble", "fire", "large leak", "big leak", "huge leak", "your limits", "limitations",
             "لا يتدخل", "ما يتدخل", "متى لا", "حريق", "تسرب كبير", "يغامر"]),
    4: (a4, ["fail", "crash", "break down", "malfunction", "goes down", "last word", "final say", "final word", "who is in charge",
             "who decides", "who controls", "manual esd", "emergency button", "override", "responsible", "accountab",
             "تعطل", "عطل", "فشل", "الكلمه الاخيره", "المسوول", "المسؤول", "الايقاف اليدوي", "زر الطوارئ"]),
    5: (a5, ["another scenario", "other scenario", "different scenario", "beyond the refinery", "other than the refinery",
             "besides the refinery", "not just the refinery", "outside the refinery", "hydrate", "blockage", "subsea",
             "offshore", "undersea", "generali", "other use case", "other situations",
             "سيناريو اخر", "سيناريو ثاني", "غير المصفاه", "هيدرات", "انسداد", "تحت البحر", "يعمم"]),
}


def norm(t):
    t = t.lower().replace("\u2019", "'")
    t = re.sub(r"[\u064B-\u065F\u0640]", "", t)
    t = re.sub(r"[أإآ]", "ا", t).replace("ى", "ي").replace("ة", "ه").replace("ؤ", "و").replace("ئ", "ي")
    return " " + re.sub(r"[؟?!.,،]", " ", t) + " "


KW = {k: [norm(w).strip() if not w.startswith(" ") else w for w in v[1]] for k, v in TOPICS.items()}


def pick(text):
    t = norm(text)
    scores = {k: sum(len(w.strip()) for w in ws if w in t) for k, ws in KW.items()}
    best = max(scores, key=scores.get)
    return best if scores[best] > 0 else None


def say(short, sections, detailed):
    print(f"\nDTRA: {short}")
    if detailed:
        for title, lines in sections:
            print(f"\n  ■ {title}")
            for ln in lines:
                print(f"     - {ln}")
    print()


def main():
    print("\n" + "=" * 70)
    print("  Hello! " + INTRO)
    print("  Ask me anything about how I handle a crisis. (type 'exit' to leave)")
    print("=" * 70 + "\n")
    last, detailed = None, True
    while True:
        try:
            text = input("You > ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not text:
            continue
        n = norm(text).strip()
        if n in ("exit", "quit", "q", "bye", "خروج"):
            print("\nDTRA: Goodbye. Stay safe out there.\n"); break
        if n in ("short", "brief", "مختصر"):
            detailed = False; print("\nDTRA: Understood - short answers.\n"); continue
        if n in ("detail", "details", "detailed", "تفصيل"):
            detailed = True; print("\nDTRA: Understood - detailed answers.\n"); continue
        if n in ("evidence", "proof", "دليل"):
            print("\nDTRA: Raw output of my last run:\n" + ("\n".join("  " + x for x in last) if last else "  (nothing yet)") + "\n"); continue
        if re.search(r"\b(hi|hello|hey|salam|مرحبا|السلام)\b", n) and len(n.split()) <= 3:
            print("\nDTRA: Hello! I'm listening - ask me anything about how I handle a crisis.\n"); continue
        if re.search(r"who are you|what are you|introduce|your name|من انت|عرف", n):
            print("\nDTRA: " + INTRO + "\n"); continue
        k = pick(text)
        if k is None:
            print("\nDTRA: I couldn't match that to something I can explain yet. I can talk about how I handle leaks and fires, "
                  "spoofed sensor data, my own failure, other scenarios such as hydrate blockage, and what I'm not allowed to do. "
                  "Try rephrasing.\n")
            continue
        short, sections, last = TOPICS[k][0]()
        say(short, sections, detailed)


if __name__ == "__main__":
    main()
