"""DTRA - interactive Q&A for the 5 demo questions (DETAILED answers).   py ask_dtra_demo.py
Type a question (or its number, or your own wording). DTRA RUNS the real agent and builds the answer
from the real output. Commands: قائمة | دليل | مختصر | تفصيل | خروج.
Note: keyword matching (not an LLM) - it understands only these 5 topics."""
import re, sys
from dtra.agent import Mode
from dtra.scenarios import Session

try:
    sys.stdout.reconfigure(encoding="utf-8"); sys.stdin.reconfigure(encoding="utf-8")
except Exception:
    pass

STEP_NOTE = "ملاحظة صريحة: الأرقام من نموذج هيدروليكي مبسّط وليست بيانات منشأة حقيقية."

AR = {
    "divert surplus feed to buffer tank": "تحويل فائض اللقيم إلى الخزان المؤقت",
    "absorb redistributed flow": "استيعاب التدفق المعاد توزيعه",
    "increase hydrate inhibitor (MEG) injection": "زيادة حقن مثبّط الهيدرات (MEG)",
    "confirmed fire - outside model scope": "حريق مؤكد - خارج نطاق النموذج",
    "no safe alternative path within the safety envelope": "لا يوجد مسار بديل آمن ضمن حدود الأمان",
    "multiple simultaneous leaks - outside model scope": "تسربات متزامنة - خارج نطاق النموذج",
    "gas alarm without pressure signature in the same unit (physics mismatch)":
        "إنذار غاز بلا أثر ضغط في الوحدة نفسها (physics mismatch)",
    "gas readings flat-lined (possible tampering)": "قراءات الغاز ثابتة تمامًا (احتمال تلاعب)",
    "Depressurisation to dissolve the plug is NOT executed by the agent: gradual, operator-approved only.":
        "لا ينفّذ الوكيل خفض الضغط لإذابة السد: يتم تدريجيًا وبموافقة المشغّل فقط.",
}


def ar(t):
    t = re.sub(r"micro-isolate unit (\w+)", r"عزل الوحدة \1 موضعيًا", t)
    t = re.sub(r"large leak \(([\d.]+) ppm\) - outside model scope", r"تسرب كبير (\1 ppm) - خارج نطاق النموذج", t)
    return AR.get(t, t)



def cmd_line(c):
    when = f"، يبدأ بعد {c['delay_s']:.0f}ث" if c["delay_s"] else ""
    return f"{c['valve_id']} ← {c['target']:.0%} (حركة تدريجية خلال {c['ramp_s']:.1f}ث{when})"


def a1():
    s = Session("h2s_leak", Mode.AUTO); s.agent.manual_esd("operator")
    esd = s.plant.solve(); feed = s.plant.feed_bpd
    plan = Session("h2s_leak", Mode.SEMI).step()            # to read the proposed commands
    s = Session("h2s_leak", Mode.AUTO); r = s.step(); f = r["final"]
    lost = feed * (1 - f["throughput_pct"] / 100)
    total_s = max(c["delay_s"] + c["ramp_s"] for c in plan["commands"])
    short = (f"الإغلاق التقليدي: إنتاجية {esd['throughput_pct']:.0f}% وخسارة {feed:,.0f} برميل يوميًا. "
             f"الوكيل: {f['throughput_pct']:.1f}% وخسارة {lost:,.0f} فقط والضغط {f['header_pressure']:.0f} بار (الحد 26). "
             f"الخسارة المتجنَّبة: {feed - lost:,.0f} برميلًا يوميًا")
    sections = [
        ("المقارنة بالأرقام", [
            f"التقليدي: الإنتاجية {esd['throughput_pct']:.0f}%، المنتج المفقود {feed:,.0f} برميل/يوم، "
            f"وكل اللقيم ({esd['unabsorbed_bpd']:,.0f} برميل/يوم) بلا مسار (مؤشر الحرق في النموذج).",
            f"الوكيل: الإنتاجية {f['throughput_pct']:.1f}%، المفقود {lost:,.0f} برميل/يوم، واللقيم بلا مسار {f['unabsorbed_bpd']:,.0f}.",
            f"الفرق: {feed - lost:,.0f} برميل/يوم يستمر إنتاجها بدل أن يتوقف."]),
        ("ماذا فعل الوكيل خطوة بخطوة", [
            "1) تحقق من التسرب (التصويت بين 3 حساسات) وتأكد من مطابقته للفيزياء.",
            *[f"{i}) {cmd_line(c)} - {ar(c['reason'])}" for i, c in enumerate(plan["commands"], 2)],
            f"زمن التنفيذ الكامل ≈ {total_s:.0f} ثانية، لتفادي المطرقة المائية."]),
        ("وضع المنشأة بعد التنفيذ", [
            f"الوحدة A: {f['flows']['A']:,.0f} برميل/يوم، الوحدة C: {f['flows']['C']:,.0f}، الوحدة B (المعزولة): {f['flows']['B']:,.0f}.",
            f"محوَّل إلى خزان التخزين المؤقت: {f['bypass_bpd']:,.0f} برميل/يوم.",
            f"حمل أعلى وحدة {f['unit_load_max']:.2f}× من طاقتها الاسمية (حد الأمان 1.25×)، وضغط الهيدر {f['header_pressure']:.0f} بار من 26."]),
        ("لماذا هذا مهم", [
            "الإغلاق الشامل يحمي لكنه يوقف وحدات سليمة. الوكيل يعزل موضع الخطر فقط ويبقي الباقي شغّالًا، دون تجاوز حدود الأمان."]),
        ("حدود النتيجة", [
            STEP_NOTE,
            "الرقم 83.3% يفترض أن الوحدتين السليمتين تتحملان 125% من طاقتهما، وأن مقارنة «التقليدي = 0%» تفترض إغلاق كل الوحدات كما تصف الورقة."]),
    ]
    return short, sections, [f"agent status = {r['status']}", f"timeline seconds = {len(r['timeline'])}",
                              f"throughput = {f['throughput_pct']:.2f}%", f"header_pressure = {f['header_pressure']:.2f}"]


def a2():
    real = Session("h2s_leak", Mode.AUTO).observe()
    s = Session("h2s_leak_spoofed", Mode.AUTO); obs = s.observe()
    r = s.agent.step(obs)
    plan_cmds = r["commands"]
    for _ in range(2):
        r3 = s.agent.step(s.observe())
    gas = obs["gas_ppm"]["B"]; real_gas = real["gas_ppm"]["B"]
    drop_s = 12.0 - obs["unit_pressure"]["B"]; drop_r = 12.0 - real["unit_pressure"]["B"]
    short = (f"في وضع Auto ينزل إلى انتظار موافقة المشغّل ({r['status']}) مع تحذير \"physics mismatch\"، "
             f"والصمام يبقى مفتوحًا ({s.plant.valves['V_IN_B'].opening:.0f}) والإنتاج {s.plant.solve()['throughput_pct']:.0f}%")
    sections = [
        ("ما الذي شاهده الوكيل", [
            f"قراءات الغاز في الوحدة B: {gas} ppm - الحساسات الثلاثة تنذر، فالتصويت 3 من 3 «يؤكد» التسرب.",
            f"لكن ضغط الوحدة B لم يتغير: هبوط {drop_s:.2f} بار فقط، والمطلوب في تسرب حقيقي ≥ 0.5 بار.",
            f"للمقارنة، في تسرب حقيقي بنفس الحجم الهبوط ≈ {drop_r:.2f} بار والغاز ≈ {max(real_gas):.0f} ppm."]),
        ("كيف تصرّف", [
            "صنّف البيانات «مشبوهة» (قراءة بلا أثر فيزيائي) وخفّض وضعه من Auto إلى «موافقة المشغّل».",
            f"اقترح خطة العزل لكن لم ينفّذها: {len(plan_cmds)} أوامر بانتظار قرار خالد.",
            f"الصمامات لم تتحرك (V_IN_B = {s.plant.valves['V_IN_B'].opening:.0f}) والإنتاج بقي {s.plant.solve()['throughput_pct']:.0f}%."]),
        ("طبقة حماية إضافية", [
            "بعد 3 دورات بقراءات متطابقة تمامًا يضيف سببًا ثانيًا: «قراءات ثابتة» (الحساسات الحقيقية فيها ضوضاء).",
            "أسباب الشك الآن: " + " | ".join(ar(x) for x in r3["suspicious"])]),
        ("لماذا هذا مهم", [
            "لو نفّذ الوكيل بدون هذا الفحص، لقدر مهاجم على تزوير قراءة غاز لعزل وحدة سليمة وخفض الإنتاج. الفحص يمنع الهجوم من التحول إلى فعل مادي."]),
    ]
    return short, sections, [f"suspicious (cycle 1) = {r['suspicious']}", f"suspicious (cycle 3) = {r3['suspicious']}",
                              f"effective_mode = {r['effective_mode']}"]


def a3():
    cases = []
    s = Session("fire", Mode.AUTO); cases.append(("حريق مؤكد", s.step(), s))
    s = Session("h2s_leak", Mode.AUTO); s.plant.units["B"].leak = 0.8; cases.append(("تسرب كبير", s.step(), s))
    s = Session("h2s_leak", Mode.AUTO); s.agent.lockout_valve("operator", "V_BYP"); cases.append(("قفل التحويل", s.step(), s))
    s = Session("h2s_leak", Mode.AUTO); s.plant.valves["V_IN_B"].stuck = True; cases.append(("صمام عزل متعطل", s.step(), s))
    s = Session("h2s_leak", Mode.AUTO); s.plant.units["A"].leak = 0.2; cases.append(("تسربان في وقت واحد", s.step(), s))
    big = cases[1][1]["reason"]
    m = re.search(r"\(([\d.]+) ppm\)", big); ppm = f"{float(m.group(1)):.0f}" if m else "؟"
    ok = all(c[1]["status"] == "ESD_RECOMMENDED" for c in cases)
    short = (f"الحريق وتسرب كبير ({ppm} ppm) وقفل التحويل: " +
             ("كلها توصية بالإغلاق التقليدي" if ok else "النتيجة تختلف عن المتوقع، راجع الدليل"))
    sections = [
        ("الحالات التي يتوقف فيها الوكيل عن التكيّف", [
            f"{i}) {name}: {r['status']} - {ar(r['reason'])}" for i, (name, r, _) in enumerate(cases, 1)]),
        ("ماذا يعني «يوصي»", [
            f"الوكيل لا يغلق المنشأة بنفسه: بعد التوصية الإنتاج ما زال {cases[0][2].plant.solve()['throughput_pct']:.0f}% "
            "حتى يقرر المشغّل ونظام السلامة الإغلاق.",
            "وتبقى منظومة الإغلاق التقليدية تعمل باستقلالية كشبكة أمان أخيرة."]),
        ("لماذا هذا مهم", [
            "الوكيل مصمَّم لحالات يمكن عزلها موضعيًا. عند الحريق أو الخطر خارج نطاق نموذجه، أو حين لا يوجد مسار آمن، يتنازل عن القرار بدل أن يغامر."]),
    ]
    return short, sections, [f"{n} -> {r['status']}: {r['reason']}" for n, r, _ in cases]


def a4():
    s = Session("h2s_leak", Mode.AUTO); o = s.observe(); del o["unit_pressure"]
    r = s.agent.step(o)
    s2 = Session("h2s_leak", Mode.SEMI); s2.step(); pend = s2.agent.pending["summary"]
    s2.agent.manual_esd("operator_01"); after = s2.step()
    events = [f"[{e['actor']}] {e['event']}" for e in s2.agent.audit.entries]
    short = (f"عند العطل ينتقل إلى الإغلاق التقليدي ({r['status']})، وزر الإيقاف اليدوي يلغي أي خطة معلّقة "
             f"ويوقف كل شيء (الإنتاج {s2.plant.solve()['throughput_pct']:.0f}%) والكلمة الأخيرة للمشغّل")
    sections = [
        ("عطل الوكيل نفسه", [
            f"عند أي خطأ داخلي يسجّل العطل ثم ينتقل النظام إلى الإغلاق التقليدي ({r['status']}).",
            f"الوكيل يتحول إلى الوضع اليدوي، وحالة الإغلاق التقليدي صارت: {'مفعّلة' if s.plant.esd_active else 'غير مفعّلة'}."]),
        ("زر الإيقاف اليدوي", [
            f"كانت هناك خطة معلّقة بانتظار الموافقة: «{pend}».",
            f"عند ضغط الزر: تُلغى الخطة فورًا، والنتيجة {after['status']}، والإنتاج {s2.plant.solve()['throughput_pct']:.0f}%.",
            "الزر لا يمر بمنطق التخطيط: له الأولوية المطلقة (في المنشأة الحقيقية مربوط بنظام السلامة مباشرة)."]),
        ("من له الكلمة الأخيرة", [
            "المشغّل ومشرف الوردية، والمساءلة على الأشخاص ومسؤولي المنشأة وليست على الوكيل.",
            "المشغّل يتحكم بثلاثة أوضاع (تلقائي، موافقة بضغطة، يدوي) ويقفل أي صمام على الوكيل."]),
        ("سجل ما حدث", ["أحداث السجل في هذا السيناريو: " + " ← ".join(events)]),
    ]
    return short, sections, [f"conventional ESD active = {s.plant.esd_active}", f"pending plan was: {pend}",
                              f"after manual ESD -> {after['status']}"]


def a5():
    s = Session("hydrate", Mode.AUTO)
    before = s.plant.solve()
    plan = Session("hydrate", Mode.SEMI).step()
    r = s.step(); f = r["final"]
    short = (f"انسداد الهيدرات: الإنتاجية من {before['throughput_pct']:.0f}% إلى {f['throughput_pct']:.0f}%، "
             "وخفض الضغط توصية فقط للمشغّل")
    sections = [
        ("الوضع قبل التدخل", [
            "4 خطوط أنابيب متوازية، والخط S2 مسدود جزئيًا (60% في النموذج).",
            f"ضغط S2 = {before['line_pressure']['S2']:.0f} مقابل 90 المتوقع، وتدفقه {before['flows']['S2']:,.0f} مقابل 25,000.",
            f"الإنتاجية {before['throughput_pct']:.0f}% وضغط المنصة الخلفي {before['platform_backpressure']:.1f} (الحد 85 - متجاوز)."]),
        ("كيف اكتشف", ["صوّت بين 3 مرسِلات ضغط على S2 (ارتفاع >10% عن المتوقع) مع هبوط التدفق إلى أقل من 85% من المتوقع."]),
        ("ماذا فعل", [f"{cmd_line(c)} - {ar(c['reason'])}" for c in plan["commands"]]),
        ("بعد التنفيذ", [
            f"تدفق S1 = {f['flows']['S1']:,.0f}، S3 = {f['flows']['S3']:,.0f}، S4 = {f['flows']['S4']:,.0f}، وS2 = {f['flows']['S2']:,.0f}.",
            f"الإنتاجية {f['throughput_pct']:.0f}% وضغط المنصة {f['platform_backpressure']:.1f} (تحت الحد 85)."]),
        ("لماذا خفض الضغط توصية فقط", [
            *[ar(x) for x in r["advisories"]],
            "انطلاق السد الهيدراتي بقوة خطر على الأنابيب، لذلك يتم الخفض تدريجيًا وبموافقة المشغّل."]),
        ("حدود النتيجة", [
            f"ضغط الخط المسدود ما زال {f['line_pressure']['S2']:.0f}: النموذج لا يحاكي ذوبان السد بالـ MEG، فالإنتاجية 100% ناتجة عن إعادة التوزيع فقط.",
            STEP_NOTE]),
    ]
    return short, sections, [f"status = {r['status']}",
                              f"platform backpressure = {f['platform_backpressure']:.1f} (limit 85)", *r["advisories"]]


Q = {
    1: ("ما الفرق بين الإغلاق التقليدي والوكيل لنفس التسرب؟", a1,
        ["الاغلاق التقليدي", "التقليدي", "الفرق", "فايد", "فائد", "نفع الوكيل", "مقارنه", "وفر", "خساره", "esd"]),
    2: ("ماذا لو هاجم أحد الحساسات وزوّر الإنذار؟", a2,
        ["زور", "تزوير", "هاجم", "هجوم", "تلاعب", "اختراق", "سيبراني", "مشبوه", "spoof", "attack", "cyber"]),
    3: ("هل يعرف الوكيل متى لا يتدخل؟", a3,
        ["لا يتدخل", "ما يتدخل", "متى لا", "حريق", "تسرب كبير", "يغامر", "fire"]),
    4: ("ماذا لو تعطل الوكيل نفسه؟ ومن له الكلمة الأخيرة؟", a4,
        ["تعطل", "عطل", "فشل", "الكلمه الاخيره", "المسوول", "المسؤول", "الايقاف اليدوي", "زر الطوارئ", "fail", "manual"]),
    5: ("هل ينفع في سيناريو آخر غير المصفاة؟", a5,
        ["سيناريو اخر", "سيناريو ثاني", "غير المصفاه", "هيدرات", "انسداد", "تحت البحر", "يعمم", "hydrate", "subsea"]),
}


def norm(t):
    t = re.sub(r"[\u064B-\u065F\u0640]", "", t.lower())
    t = re.sub(r"[أإآ]", "ا", t).replace("ى", "ي").replace("ة", "ه").replace("ؤ", "و").replace("ئ", "ي")
    return re.sub(r"[؟?!.,،]", " ", t)


KW = {k: [norm(w) for w in v[2]] for k, v in Q.items()}


def pick(text):
    t = norm(text).strip()
    if t.isdigit():
        return int(t) if int(t) in Q else None
    scores = {k: sum(w in t for w in ws) for k, ws in KW.items()}
    best = max(scores, key=scores.get)
    return best if scores[best] > 0 else None


def menu():
    print("\nالأسئلة (اكتب السؤال أو رقمه أو صياغتك الخاصة):")
    for k, (q, _, _) in Q.items():
        print(f"  {k}. {q}")
    print("  أوامر: دليل | مختصر | تفصيل | قائمة | خروج\n")


def show(k, detailed):
    print(f"\nالسؤال: {Q[k][0]}\n[ يشغّل الوكيل الآن... ]")
    short, sections, ev = Q[k][1]()
    print(f"\nالجواب المختصر: {short}")
    if detailed:
        for title, lines in sections:
            print(f"\n■ {title}")
            for ln in lines:
                print(f"   - {ln}")
    print()
    return ev


def main():
    print("DTRA - أسئلة تفاعلية بإجابات مفصّلة (من تشغيل فعلي للوكيل)")
    menu(); last = None; detailed = True
    while True:
        try:
            text = input("اسأل DTRA > ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not text:
            continue
        n = norm(text).strip()
        if n in ("خروج", "exit", "quit", "q"):
            break
        if n in ("قائمه", "menu", "help"):
            menu(); continue
        if n in ("مختصر", "short"):
            detailed = False; print("  تم: الإجابات مختصرة.\n"); continue
        if n in ("تفصيل", "detail", "details"):
            detailed = True; print("  تم: الإجابات مفصّلة.\n"); continue
        if n in ("دليل", "evidence"):
            print("\n" + ("\n".join("  " + x for x in last) if last else "  لا يوجد سؤال سابق.") + "\n"); continue
        k = pick(text)
        if k is None:
            print("\nما فهمت سؤالك."); menu(); continue
        last = show(k, detailed)


if __name__ == "__main__":
    main()
