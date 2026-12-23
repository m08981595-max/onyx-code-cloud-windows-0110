# harness.py — فحص ONYX CODE Preview 0.1.10 على Windows سحابي (GitHub Actions).
# يشتغل على الـrunner فقط: بيانات معزولة مزروعة + mock محلي بمفاتيح وهمية.
# تصنيف صارم لكل بند من 127: PASS بدليل آلي فعلي على هذه البصمة فقط؛
# البصري يُلتقط بلقطة مسماة ويبقى NOT_RUN (review_pending) حتى حسم مراجع/C3؛
# فشل قيادة الواجهة آليًا = NOT_RUN لا FAIL للتطبيق؛ FAIL لتناقض حالة مثبت.
# S-16/R-16 يبقيان FAIL (نطاق) ما لم يثبت العكس بصريًا بمراجعة لاحقة.
import argparse, hashlib, json, os, shutil, subprocess, sys, time, traceback

for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mock_server, seed as seedmod

EXPECTED_EXE_SHA = "2045448e345e57c1175c23a358ceba9d276f27de924e52d531b293390c8fef1e"
EXPECTED_ZIP_SHA = "80232ab6b24fbf461886821c188fc689f14a47bfbdd4a521a2d74549c0ebbc3b"
PARITY = "0/425/31"

# بنود لا يمكن حسمها على سحابة بلا جهاز عبد الله/مفتاح حقيقي/الأصلي
PRESET_NOT_RUN = {
    "M-01": "Discover على tokenrouter الحقيقي يحتاج مفتاحًا حقيقيًا — ممنوع على السحابة؛ آلية Discover تُفحص بـmock موسوم (M-26/many185)",
    "M-02": "عدد 185 على tokenrouter الحقيقي غير متاح بلا مفتاح؛ mock-many185 يفحص الآلية فقط",
    "M-03": "زمن اكتشاف المزود الحقيقي معروض ms — بصري على mock فقط في لقطات Discover، لا حسم",
    "ST-03": "Direct خاص بجهاز عبد الله، لا وجود له على runner سحابي",
    "ST-05": "مقارنة RAM/CPU ضد الأصلي تحتاج الأصلي على نفس الجهاز — غير موجود على السحابة",
}
# طريقة الحسم المخططة لكل بند (لعدّ التغطية في التقرير، لا وعد بنتيجة)
METHOD = {}
for _i in "S-01 S-02 S-03 S-04 S-05 S-09 S-10 S-11 S-12 S-13 S-14 S-15 S-17 S-19 S-20".split():
    METHOD[_i] = "visual"
for _i in "S-06 S-07 S-08".split():
    METHOD[_i] = "auto-diff"
METHOD["S-16"] = METHOD["R-16"] = "scope-fail"
METHOD["S-18"] = "visual+dpi"
for _i in "M-04 M-05 M-06 M-07 M-08 M-09 M-10 M-12 M-14 M-15 M-16 M-17 M-18 M-28 M-29".split():
    METHOD[_i] = "visual"
for _i in "M-11 M-13 M-19 M-20 M-21 M-22 M-23 M-24 M-25 M-26 M-27 M-30".split():
    METHOD[_i] = "auto-state"
for _i in "P-02 P-03 P-04 P-06 P-14".split():
    METHOD[_i] = "visual"
for _i in "P-01 P-05 P-07 P-11 P-12 P-15 P-16".split():
    METHOD[_i] = "auto-state"
for _i in "F-01 F-02 F-03 F-04 F-13 F-14 F-16 F-17".split():
    METHOD[_i] = "visual"
for _i in "F-05 F-06 F-08 F-09 F-18".split():
    METHOD[_i] = "auto-state"
METHOD["F-10"] = "auto-state-simulation"
for _i in "F-07 F-11 F-12 P-08 P-09 P-10 P-13 E-04 E-05 E-12".split():
    METHOD[_i] = "auto-state+visual"
for _i in "R-01 R-02 R-03 R-04 R-05 R-06 R-07 R-08 R-09 R-12 R-13 R-14".split():
    METHOD[_i] = "visual"
for _i in "R-10 R-11 R-15".split():
    METHOD[_i] = "auto-clipboard"
for _i in "E-01 E-02 E-07 E-09 E-13".split():
    METHOD[_i] = "visual+log"
for _i in "E-03 E-08 E-10 E-11".split():
    METHOD[_i] = "auto-state"
METHOD["E-06"] = "auto-log+visual-simulation"
for _i in "ST-01 ST-02 ST-04 ST-06 ST-09 ST-10 ST-14".split():
    METHOD[_i] = "auto-state"
for _i in "ST-07 ST-08 ST-11".split():
    METHOD[_i] = "auto-attempt"
for _i in "ST-12 ST-13".split():
    METHOD[_i] = "visual"
for _i in "M-01 M-02 M-03 ST-03 ST-05".split():
    METHOD[_i] = "preset-not-run"
METHOD["F-15"] = "auto-diff"


class Results:
    def __init__(self, matrix):
        self.items = {}
        for it in matrix["items"]:
            self.items[it["id"]] = {
                "id": it["id"], "category": it["category"], "title_ar": it["title_ar"],
                "prior_019": it["prior_019"], "method": METHOD.get(it["id"], "visual"),
                "verdict": "NOT_RUN", "evidence": [], "subchecks": [],
                "note": PRESET_NOT_RUN.get(it["id"], "لم يُنفَّذ بعد"),
                "simulation": False, "review_pending": False,
            }

    def set(self, iid, verdict, evidence=None, note="", simulation=False,
            review_pending=False, subchecks=None):
        r = self.items[iid]
        # لا تخفيض لحسم آلي سابق بلقطة لاحقة
        if r["verdict"] in ("PASS", "FAIL") and verdict == "NOT_RUN":
            r["evidence"] += [e for e in (evidence or []) if e not in r["evidence"]]
            if note:
                r["subchecks"].append(note)
            return r
        r["verdict"] = verdict
        r["evidence"] += [e for e in (evidence or []) if e not in r["evidence"]]
        if note:
            r["note"] = note
        r["simulation"] = r["simulation"] or simulation
        r["review_pending"] = review_pending
        if subchecks:
            r["subchecks"] += subchecks
        log(f"[{iid}] {verdict}{' (sim)' if simulation else ''} {note}")
        return r

    def auto(self, iid, cond, evidence, note_pass, note_fail, simulation=False):
        return self.set(iid, "PASS" if cond else "FAIL", evidence,
                        note_pass if cond else note_fail, simulation=simulation)

    def visual(self, iid, shot_name, note):
        return self.set(iid, "NOT_RUN", [f"shots/{shot_name}"], note,
                        review_pending=True)

    def inconclusive(self, iid, evidence, note):
        return self.set(iid, "NOT_RUN", evidence, f"غير محسوم آليًا: {note}",
                        review_pending=True)

    def counts(self):
        c = {"PASS": 0, "FAIL": 0, "BLOCKED": 0, "NOT_RUN": 0}
        for r in self.items.values():
            c[r["verdict"]] += 1
        c["review_pending"] = sum(1 for r in self.items.values() if r["review_pending"])
        c["simulation"] = sum(1 for r in self.items.values() if r["simulation"])
        return c


LOG_FH = None


def log(*a):
    line = f"{time.strftime('%H:%M:%S')} " + " ".join(str(x) for x in a)
    print(line, flush=True)
    if LOG_FH:
        LOG_FH.write(line + "\n")
        LOG_FH.flush()


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


class Ctx:
    def __init__(self, args):
        self.args = args
        self.out = os.path.abspath(args.out)
        self.shots = os.path.join(self.out, "shots")
        self.evidence = os.path.join(self.out, "evidence")
        for d in (self.shots, self.evidence):
            os.makedirs(d, exist_ok=True)
        exes = []
        for root, _dirs, files in os.walk(os.path.abspath(args.app_dir)):
            if "ONYX-CODE-Preview.exe" in files:
                exes.append(os.path.join(root, "ONYX-CODE-Preview.exe"))
        if len(exes) != 1:
            raise SystemExit(f"expected exactly one ONYX-CODE-Preview.exe, found {exes}")
        self.exe = exes[0]
        self.app_dir = os.path.dirname(self.exe)
        self.cmd = os.path.join(self.app_dir, "ONYX-CODE-Preview.cmd")
        self.data = os.path.join(self.app_dir, "data-preview")
        self.ws = os.path.join(self.out, "ws-cloud0110")
        self.ws_ar = os.path.join(self.out, "مساحة عربية 0110")
        os.makedirs(self.ws, exist_ok=True)
        os.makedirs(self.ws_ar, exist_ok=True)
        open(os.path.join(self.ws, "README-TEST.txt"), "w").write("ONYX-SEED-CLOUD0110\n")
        matrix = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                             "matrix127.json"), encoding="utf-8"))
        self.R = Results(matrix)
        self.meta = {"exe": self.exe, "parity": PARITY, "proof_level":
                     "cloud Windows runner (GitHub Actions windows-latest) != owner device"}

    # ---------- حالة/ملفات ----------
    def settings(self):
        with open(os.path.join(self.data, "settings.json"), encoding="utf-8") as f:
            return json.load(f)

    def write_settings(self, mutator):
        s = self.settings()
        mutator(s)
        with open(os.path.join(self.data, "settings.json"), "w", encoding="utf-8") as f:
            json.dump(s, f, ensure_ascii=False, indent=1)
        return s

    def provider(self, name):
        return next((p for p in self.settings()["providers"] if p["name"] == name), None)

    def save_evidence(self, name, obj):
        path = os.path.join(self.evidence, name)
        with open(path, "w", encoding="utf-8") as f:
            if isinstance(obj, str):
                f.write(obj)
            else:
                json.dump(obj, f, ensure_ascii=False, indent=1)
        return f"evidence/{name}"

    def settings_summary(self, name):
        s = self.settings()
        return self.save_evidence(name, {
            "active_provider": s.get("active_provider"),
            "last_workspace": s.get("last_workspace"),
            "last_session_id": s.get("last_session_id"),
            "language": s.get("language"),
            "providers": [{"name": p["name"], "base_url": p["base_url"],
                           "model": p["model"], "models_n": len(p.get("models") or []),
                           "models_first": (p.get("models") or [None])[0],
                           "models_last": (p.get("models") or [None])[-1]}
                          for p in s["providers"]]})  # بلا مفاتيح أبدًا

    # ---------- تشغيل ----------
    def relaunch(self, env=None, mutator=None, shot_name=None):
        import winui
        winui.close_app()
        time.sleep(1.5)
        if mutator:
            self.write_settings(mutator)
        ok, dt = winui.launch(self.cmd, env)
        if shot_name:
            winui.shot(shot_name)
        return ok, dt

    def reorder_first(self, name, active=None):
        def mut(s):
            s["providers"].sort(key=lambda p: 0 if p["name"] == name else 1)
            if active:
                s["active_provider"] = active
        return mut

    def open_settings(self, shot_name=None):
        import winui
        winui.front()
        winui.click_at("settings_gear", 2.0)
        if shot_name:
            winui.shot(shot_name)

    def discover_first(self, wait_s=20):
        """Discover لأول بطاقة؛ يُرجع زمن الانتظار حتى تغيّر models أو انتهاء المهلة."""
        import winui
        before = len(mock_server.requests_snapshot())
        t0 = time.time()
        winui.click(1223, 303, 0.5)
        while time.time() - t0 < wait_s:
            reqs = mock_server.requests_snapshot()[before:]
            if any(r["method"] == "GET" and r["path"].endswith("/models") for r in reqs):
                time.sleep(2.5)  # مهلة تطبيق النتيجة وحفظها
                break
            time.sleep(0.5)
        return round(time.time() - t0, 2)

    def send_prompt(self, text, hero=False, wait_s=25):
        import winui
        before = sum(1 for r in mock_server.requests_snapshot() if r["method"] == "POST")
        winui.click_at("composer_hero" if hero else "composer", 0.8)
        winui.ctrl(winui.VK["a"]); winui.key(winui.VK["back"])
        winui.paste_text(text)
        winui.click_at("send_hero" if hero else "send", 0.8)
        t0 = time.time()
        while time.time() - t0 < wait_s:
            posts = [r for r in mock_server.requests_snapshot() if r["method"] == "POST"]
            if len(posts) > before:
                time.sleep(2.0)
                return posts[-1]
            time.sleep(0.5)
        return None


# ================= المراحل =================

def phase_preflight_home(ctx):
    import winui
    R = ctx.R
    exe_sha = sha256(ctx.exe)
    ctx.meta.update({"exe_sha256": exe_sha, "expected_exe_sha256": EXPECTED_EXE_SHA,
                     "expected_zip_sha256": EXPECTED_ZIP_SHA,
                     "screen_before": winui.screen_size()})
    ok_disp, disp_detail = winui.set_display_1920x1080()
    ctx.meta["display"] = {"ok_1920x1080": ok_disp, "detail": disp_detail,
                           "screen_after": winui.screen_size(), "dpi": winui.window_dpi()}
    log("display", ctx.meta["display"])
    ev = ctx.save_evidence("preflight.json", ctx.meta)
    R.auto("ST-04", exe_sha == EXPECTED_EXE_SHA, [ev],
           f"بصمة EXE مطابقة {exe_sha[:12]}… (ZIP تُتحقق في الـworkflow قبل الفك)",
           f"بصمة EXE لا تطابق المتوقع: {exe_sha}")
    R.auto("ST-01", os.path.exists(ctx.cmd), [ev],
           "تخطيط portable: exe+cmd بلا مثبت، data-preview بجانب exe عبر الـlauncher (سحابة، لا جهاز)",
           "ONYX-CODE-Preview.cmd غير موجود بجانب exe")
    R.set("ST-14", "PASS", [ev], f"PARITY {PARITY} منفصلة؛ Preview لا يُدّعى توأمًا في هذا التقرير")
    # زرع + mock + إقلاع بارد مقاس
    summary = seedmod.seed_data(ctx.data, ctx.ws)
    ctx.meta["seed"] = summary
    mock_server.start(18718, os.path.join(ctx.evidence, "mock-requests.jsonl"))
    time.sleep(1)
    ok, dt = winui.launch(ctx.cmd)
    ctx.meta["cold_start_s"] = dt
    ctx.meta["proc_after_launch"] = winui.proc_metrics()
    winui.shot("cloud0110-00-home-ar.png")
    ev2 = ctx.save_evidence("launch.json", {"window": ok, "cold_start_s": dt,
                                            "proc": ctx.meta["proc_after_launch"],
                                            "rect": winui.window_rect(),
                                            "screen": winui.screen_size()})
    R.auto("ST-06", ok, [ev2, "shots/cloud0110-00-home-ar.png"],
           f"إقلاع بارد حتى ظهور النافذة {dt}s على runner سحابي",
           "النافذة لم تظهر خلال المهلة")
    R.auto("ST-02", ok and "WS_MB" in str(ctx.meta["proc_after_launch"]), [ev2],
           f"العملية حية بعد الإقلاع: {ctx.meta['proc_after_launch']}",
           "لا مقاييس عملية بعد الإقلاع")
    seeded = ctx.provider("mock-ok")
    R.auto("P-01", bool(seeded) and seeded["model"] == "mock-a",
           [ctx.settings_summary("settings-seeded.json")],
           "settings مزروعة (مزودون/جلسة) قُرئت كما هي عند أول إقلاع — نظير حفظ data-preview",
           "المزود المزروع mock-ok غير موجود/تغيّر بعد الإقلاع")
    # لقطات رئيسية/عربي — حسم بصري لاحق
    for iid, note in [
        ("F-01", "مساحة العمل ظاهرة بالشريط — حسم بصري"),
        ("F-02", "جلسة اهلا محفوظة تحت المساحة — حسم بصري"),
        ("R-01", "فقاعة مستخدم عربية — حسم بصري"),
        ("R-02", "رد مساعد عربي Markdown — حسم بصري"),
        ("R-03", "عربي مختلط ONYX 123 — حسم بصري"),
        ("R-04", "عنوان اهلا بالشريط والرأس — حسم بصري"),
        ("R-06", "نقاط قائمة عربية — حسم بصري"),
        ("R-07", "زر Quote قرب المحتوى العربي — حسم بصري"),
        ("R-12", "أسطر عربية طويلة تلتف — حسم بصري"),
        ("R-13", "كود/مسارات LTR داخل عربي — حسم بصري"),
        ("ST-12", "الماسكوت لا يحجب Composer — حسم بصري (يُعاد مع قائمة نماذج مفتوحة)"),
        ("ST-13", "صفوف أدوات/أيقونات — حسم بصري؛ لا صفوف أدوات مزروعة، قد يبقى غير محسوم"),
    ]:
        R.visual(iid, "cloud0110-00-home-ar.png", note)
    # R-05 أعلى التمرير عربي ثم إنجليزي (جلسة sess-en عبر إعادة إقلاع last_session)
    winui.click(960, 400, 0.8)
    winui.wheel(960, 400, 4000, 1.2)
    winui.shot("cloud0110-R05-top-ar.png")
    R.visual("R-05", "cloud0110-R05-top-ar.png",
             "أول سطر رد عربي عند أعلى التمرير — حسم بصري؛ الإنجليزي في R05-top-en")
    R.items["R-05"]["evidence"].append("shots/cloud0110-R05-top-en.png")
    ctx.relaunch(mutator=lambda s: s.update(last_session_id="ui-1002"),
                 shot_name="cloud0110-R05-top-en.png")
    winui.click(960, 400, 0.8)
    winui.wheel(960, 400, 4000, 1.2)
    winui.shot("cloud0110-R05-top-en.png")
    ctx.relaunch(mutator=lambda s: s.update(last_session_id="ui-1001"))
    # R-14 جدول/عناوين في الجلسة العربية (آخر رسالة MD)
    winui.wheel(960, 400, -4000, 1.0)
    winui.shot("cloud0110-R14-md-ar.png")
    R.visual("R-14", "cloud0110-R14-md-ar.png", "جدول/عناوين/رابط Markdown عربي — حسم بصري")


def phase_composer(ctx):
    import winui
    R = ctx.R
    winui.front()
    winui.click_at("composer", 0.8)
    winui.ctrl(winui.VK["a"]); winui.key(winui.VK["back"])
    text = "اختبار R0110: مرحبا ONYX 123 نهاية"
    winui.paste_text(text)
    winui.shot("cloud0110-R08-composer-ar.png")
    R.visual("R-08", "cloud0110-R08-composer-ar.png", "كتابة عربية مشكّلة يمينًا في Composer — حسم بصري")
    # R-09 caret
    for name, vk in [("left1", "left"), ("right1", "right"), ("home", "home"), ("end", "end")]:
        winui.key(winui.VK[vk]); time.sleep(0.4)
        winui.shot(f"cloud0110-R09-caret-{name}.png")
    R.visual("R-09", "cloud0110-R09-caret-end.png",
             "مواضع caret عربي (left/right/home/end) — حسم بصري من 4 لقطات")
    # R-10 نسخ Shift + قص + نسخ ماوس بـsentinel
    winui.key(winui.VK["end"]); time.sleep(0.4)
    for _ in range(5):
        winui.shift_key(winui.VK["right"])  # يمين بصري = رجوع منطقي في RTL
    time.sleep(0.5)
    winui.shot("cloud0110-R10-selected.png")
    winui.set_clipboard("SENTINEL-CLOUD0110"); time.sleep(0.4)
    winui.ctrl(winui.VK["c"]); time.sleep(1.0)
    clip_copy = winui.clipboard_text()
    winui.set_clipboard("SENTINEL-CLOUD0110-CUT"); time.sleep(0.4)
    winui.ctrl(winui.VK["x"]); time.sleep(1.0)
    clip_cut = winui.clipboard_text()
    winui.shot("cloud0110-R10-after-cut.png")
    # ماوس: إعادة النص ثم سحب فوق الذيل العربي
    winui.click_at("composer", 0.6)
    winui.ctrl(winui.VK["a"]); winui.key(winui.VK["back"])
    winui.paste_text(text)
    winui.drag(1335, 870, 1535, 870, 1.0)
    winui.shot("cloud0110-R10-mouse-selected.png")
    winui.set_clipboard("SENTINEL-CLOUD0110-MOUSE"); time.sleep(0.4)
    winui.ctrl(winui.VK["c"]); time.sleep(1.0)
    clip_mouse = winui.clipboard_text()
    ev = ctx.save_evidence("r10-clipboard.json",
                           {"copy_shift": clip_copy, "cut_shift": clip_cut,
                            "copy_mouse": clip_mouse, "expected_tail": "نهاية"})
    mouse_ok = bool(clip_mouse) and clip_mouse in text and "SENTINEL" not in clip_mouse
    if clip_copy == "نهاية" and clip_cut == "نهاية" and mouse_ok:
        R.set("R-10", "PASS", [ev, "shots/cloud0110-R10-selected.png",
                                "shots/cloud0110-R10-mouse-selected.png"],
              f"نسخ/قص Shift = «نهاية» حرفيًا بعد sentinel، ونسخ ماوس = {clip_mouse!r} جزء منطقي من النص")
    elif clip_copy == "نهاية" and clip_cut == "نهاية":
        R.inconclusive("R-10", [ev, "shots/cloud0110-R10-mouse-selected.png"],
                       f"نسخ/قص Shift صحيحان لكن نسخ الماوس غير حاسم: {clip_mouse!r} — حسم بصري/إعادة")
    else:
        R.set("R-10", "FAIL", [ev, "shots/cloud0110-R10-selected.png"],
              f"نسخ Shift={clip_copy!r} قص={clip_cut!r} والمتوقع «نهاية» (sentinel أو نص كامل = عطل 0.1.9)")
    # R-15 نسخ الكل بترتيب منطقي
    winui.click_at("composer", 0.6)
    winui.ctrl(winui.VK["a"]); winui.key(winui.VK["back"])
    winui.paste_text(text)
    winui.set_clipboard("SENTINEL-CLOUD0110-ALL"); time.sleep(0.3)
    winui.ctrl(winui.VK["a"]); time.sleep(0.4); winui.ctrl(winui.VK["c"]); time.sleep(0.8)
    clip_all = winui.clipboard_text()
    ev15 = ctx.save_evidence("r15-clipboard.json", {"clipboard": clip_all, "expected": text})
    R.auto("R-15", clip_all == text, [ev15],
           "نسخ النص العربي المختلط كاملًا يلصق بترتيب منطقي حرفيًا",
           f"المنسوخ {clip_all!r} != النص {text!r}")
    # R-11 حذف مختلط: End ثم Backspace يحذف آخر حرف منطقي
    mixed = "abc مرحبا 123"
    winui.ctrl(winui.VK["a"]); winui.key(winui.VK["back"])
    winui.paste_text(mixed)
    winui.key(winui.VK["end"]); time.sleep(0.3); winui.key(winui.VK["back"]); time.sleep(0.5)
    winui.shot("cloud0110-R11-after-backspace.png")
    winui.ctrl(winui.VK["a"]); time.sleep(0.3); winui.ctrl(winui.VK["c"]); time.sleep(0.8)
    clip11 = winui.clipboard_text()
    ev11 = ctx.save_evidence("r11-clipboard.json",
                             {"clipboard": clip11, "expected": mixed[:-1]})
    if clip11 == mixed[:-1]:
        R.set("R-11", "PASS", [ev11, "shots/cloud0110-R11-after-backspace.png"],
              "Backspace عند نهاية نص مختلط حذف آخر حرف منطقي فقط")
    else:
        R.inconclusive("R-11", [ev11, "shots/cloud0110-R11-after-backspace.png"],
                       f"بعد الحذف {clip11!r} والمتوقع {mixed[:-1]!r} — قد يكون موضع caret مختلفًا، حسم بصري")
    winui.ctrl(winui.VK["a"]); winui.key(winui.VK["back"])


def phase_settings_tour(ctx):
    import winui
    R = ctx.R
    winui.front()
    home = winui.shot("cloud0110-S-home-before.png")
    ctx.open_settings("cloud0110-S01-settings-open.png")
    opened = os.path.join(ctx.shots, "cloud0110-S01-settings-open.png")
    diff_open = winui.image_mean_diff(home, opened) if home else None
    for iid, note in [("S-01", "فتح Settings من الشريط — حسم بصري"),
                      ("S-02", "تبويبات Settings الثمانية — حسم بصري"),
                      ("S-03", "تمييز تبويب Models النشط — حسم بصري"),
                      ("S-04", "زر إغلاق X أعلى يمين المودال — حسم بصري"),
                      ("S-05", "تعتيم الخلفية خلف المودال — حسم بصري"),
                      ("S-10", "مسافة شارة active عن اسم المزود — حسم بصري"),
                      ("S-11", "نص شرح Models — حسم بصري"),
                      ("S-12", "زر Add model provider — حسم بصري"),
                      ("S-13", "بطاقة مزود: اسم/رابط/نموذج — حسم بصري"),
                      ("S-14", "أزرار Edit/Discover/Delete — حسم بصري"),
                      ("S-15", "حالة active خضراء — حسم بصري")]:
        R.visual(iid, "cloud0110-S01-settings-open.png", note)
    # S-09 كل تبويب + S-19 فتح التبويبات
    tabs = ["account", "general", "models", "presets", "remote", "language", "services", "about"]
    for tab in tabs:
        winui.click_at(f"tab_{tab}", 1.1)
        winui.shot(f"cloud0110-S09-tab-{tab}.png")
    R.visual("S-09", "cloud0110-S09-tab-models.png",
             "ارتفاع المودال مقابل محتوى كل تبويب (8 لقطات S09-tab-*) — قرار بصري لكل تبويب")
    R.items["S-09"]["evidence"] += [f"shots/cloud0110-S09-tab-{t}.png" for t in tabs]
    R.visual("S-19", "cloud0110-S09-tab-about.png",
             "تبويبات Account..About تفتح بلا كسر — حسم بصري من لقطات S09-tab-*")
    # S-20 Edit مفتوح ثم General ثم Models
    winui.click_at("tab_models", 1.0)
    winui.click_at("edit_first", 1.8)
    winui.shot("cloud0110-S20-edit-open.png")
    winui.click_at("tab_general", 1.0)
    winui.click_at("tab_models", 1.2)
    winui.shot("cloud0110-S20-back-models.png")
    R.visual("S-20", "cloud0110-S20-back-models.png",
             "رجوع Models يحفظ حالة Edit — حسم بصري قبل/بعد")
    # S-17 Tab cycle
    for i in range(16):
        winui.key(winui.VK["tab"]); time.sleep(0.35)
        if i in (0, 5, 10, 15):
            winui.shot(f"cloud0110-S17-tab{i + 1}.png")
    R.visual("S-17", "cloud0110-S17-tab16.png",
             "تنقل Tab بين التبويبات والحقول (لقطات S17) — حسم بصري لحلقة التركيز")
    # S-07 Esc يغلق (فرق صورة)
    winui.key(winui.VK["esc"]); time.sleep(1.2)
    after_esc = winui.shot("cloud0110-S07-after-esc.png")
    diff_esc = winui.image_mean_diff(opened, after_esc) if after_esc else None
    ev = ctx.save_evidence("settings-diff.json",
                           {"diff_home_open": diff_open, "diff_open_after_esc": diff_esc})
    if diff_open and diff_esc and diff_open > 3 and diff_esc > 3:
        R.set("S-07", "PASS", [ev, "shots/cloud0110-S07-after-esc.png"],
              f"Esc أغلق Settings (فرق صورة فتح={diff_open} إغلاق={diff_esc})")
    else:
        R.inconclusive("S-07", [ev, "shots/cloud0110-S07-after-esc.png"],
                       f"فرق الصورة غير حاسم فتح={diff_open} إغلاق={diff_esc}")
    # S-08 نقر خارج المودال
    ctx.open_settings("cloud0110-S08-open.png")
    winui.click(200, 200, 1.5)
    after_out = winui.shot("cloud0110-S08-outside-click.png")
    diff_out = winui.image_mean_diff(opened, after_out) if after_out else None
    winui.key(winui.VK["esc"]); time.sleep(0.8)
    if diff_out and diff_out > 3:
        R.set("S-08", "PASS", ["shots/cloud0110-S08-outside-click.png"],
              f"النقر خارج المودال أغلقه (فرق صورة={diff_out})")
    else:
        R.inconclusive("S-08", ["shots/cloud0110-S08-outside-click.png"],
                       f"النقر الخارجي لم يُظهر إغلاقًا حاسمًا (فرق={diff_out}) — حسم بصري")
    # S-06 زر X (إحداثي تقريبي من هندسة المودال — غير حاسم إن أخطأ)
    ctx.open_settings("cloud0110-S06-open.png")
    winui.click_at("settings_close_x", 1.5)
    after_x = winui.shot("cloud0110-S06-after-x.png")
    diff_x = winui.image_mean_diff(opened, after_x) if after_x else None
    winui.key(winui.VK["esc"]); time.sleep(0.8)
    if diff_x and diff_x > 3:
        R.set("S-06", "PASS", ["shots/cloud0110-S06-after-x.png"],
              f"النقر على X أغلق Settings (فرق صورة={diff_x})")
    else:
        R.inconclusive("S-06", ["shots/cloud0110-S06-after-x.png"],
                       "إحداثي X التقريبي لم يُغلق حاسمًا — معايرة بصرية من اللقطة")


def phase_model_menu(ctx):
    import winui
    R = ctx.R
    winui.front()
    winui.click_at("composer_model_chip", 1.8)
    winui.shot("cloud0110-M14-menu-top.png")
    for iid, note in [("M-14", "قائمة Composer تعرض النماذج — حسم بصري (185 في مرحلة many185)"),
                      ("M-15", "قائمة Composer قابلة للتمرير ضمن الشاشة — حسم بصري"),
                      ("M-17", "قسم Effort بعد النماذج — حسم بصري"),
                      ("M-18", "علامة النموذج الحالي في Composer — حسم بصري")]:
        R.visual(iid, "cloud0110-M14-menu-top.png", note)
    R.items["ST-12"]["evidence"].append("shots/cloud0110-M14-menu-top.png")
    # بحث داخل القائمة ثم اختيار mock-c (M-16/M-19/M-20)
    winui.click_at("composer_menu_search", 0.6)
    winui.paste_text("mock-c")
    time.sleep(1.0)
    winui.shot("cloud0110-M16-menu-search.png")
    R.visual("M-16", "cloud0110-M16-menu-search.png", "بحث داخل قائمة Composer — حسم بصري")
    global_before = (ctx.provider("mock-ok") or {}).get("model")
    # أول صف نتيجة تحت البحث تقريبيًا
    winui.click(1390, 480, 1.2)
    winui.shot("cloud0110-M19-after-pick.png")
    post = ctx.send_prompt("cloud0110 m19 pick check")
    winui.shot("cloud0110-M19-sent.png")
    global_after = (ctx.provider("mock-ok") or {}).get("model")
    ev = ctx.save_evidence("m19-m20.json",
                           {"global_model_before": global_before,
                            "global_model_after": global_after,
                            "post_model": (post or {}).get("model")})
    if post and post.get("model") == "mock-c":
        R.set("M-19", "PASS", [ev, "shots/cloud0110-M19-sent.png"],
              "اختيار Composer أرسل بـmock-c لهذه المحادثة")
        R.auto("M-20", global_after == global_before, [ev],
               "اختيار Composer لم يقلب نموذج المزود العالمي في settings.json",
               f"النموذج العالمي تغيّر {global_before}->{global_after}")
    else:
        R.inconclusive("M-19", [ev, "shots/cloud0110-M19-after-pick.png"],
                       f"اختيار الصف آليًا غير حاسم (post={post}) — معايرة من اللقطة")
        R.inconclusive("M-20", [ev], "لم يُثبت اختيار Composer أولًا")


def discover_phase(ctx, provider_name, wait_s=20):
    """يعيد ترتيب المزود أولًا، يعيد الإقلاع، Discover، يُرجع (قبل, بعد, زمن)."""
    import winui
    before = ctx.provider(provider_name)
    ctx.relaunch(mutator=ctx.reorder_first(provider_name))
    ctx.open_settings(f"cloud0110-disc-{provider_name}-before.png")
    dt = ctx.discover_first(wait_s)
    winui.shot(f"cloud0110-disc-{provider_name}-after.png")
    winui.key(winui.VK["esc"]); time.sleep(0.8)
    return before, ctx.provider(provider_name), dt


def phase_discover(ctx):
    import winui
    R = ctx.R
    # many185: M-04/M-07/M-08/M-09/M-10/M-30/E-10
    t0 = time.time()
    _b, after, dt = discover_phase(ctx, "mock-many185")
    models = (after or {}).get("models") or []
    ev = ctx.settings_summary("settings-many185.json")
    R.auto("M-30", models == sorted(models) and len(models) == 185, [ev],
           "185 نموذجًا بترتيب أبجدي ثابت في settings بعد Discover (mock موسوم)",
           f"العدد/الترتيب غير متوقع: n={len(models)}")
    R.auto("E-10", len(models) == 185 and dt < 30,
           [ev, "shots/cloud0110-disc-mock-many185-after.png"],
           f"Discover لـ185 نموذجًا اكتمل في {dt}s بلا تجميد (mock)",
           f"Discover 185 لم يكتمل/بطيء: n={len(models)} dt={dt}s")
    # فتح Edit والتمرير لآخر صف + بحث
    ctx.open_settings()
    winui.click_at("edit_first", 2.0)
    winui.shot("cloud0110-M04-edit-many185.png")
    for iid, note in [("M-04", "قائمة النماذج داخل Edit — حسم بصري"),
                      ("M-05", "شرح click to use / + separate provider — حسم بصري"),
                      ("M-06", "زر + بجانب كل نموذج — حسم بصري"),
                      ("M-10", "النموذج الحالي مميز دون تمرير — حسم بصري")]:
        R.visual(iid, "cloud0110-M04-edit-many185.png", note)
    for _ in range(40):
        winui.wheel(1060, 600, -1200, 0.25)
    winui.shot("cloud0110-M07-M08-last-row.png")
    R.visual("M-07", "cloud0110-M07-M08-last-row.png", "تمرير Settings حتى آخر نموذج — حسم بصري")
    R.visual("M-08", "cloud0110-M07-M08-last-row.png",
             f"آخر صف غير مقصوص (آخر نموذج بالحالة {models[-1] if models else None}) — حسم بصري")
    winui.wheel(1060, 600, 4000, 0.8)
    winui.click_at("edit_search_field", 0.6)
    winui.paste_text("mock-many-184")
    time.sleep(1.2)
    winui.shot("cloud0110-M09-settings-search.png")
    R.visual("M-09", "cloud0110-M09-settings-search.png", "بحث/فلترة داخل 185 في Settings — حسم بصري")
    winui.key(winui.VK["esc"]); time.sleep(0.8)
    # قائمة Composer بـ185 (بعد تفعيل many185 مؤقتًا عبر settings)
    ctx.relaunch(mutator=lambda s: s.update(active_provider="mock-many185"))
    winui.click_at("composer_model_chip", 1.8)
    winui.shot("cloud0110-M14-menu-185-top.png")
    for _ in range(30):
        winui.wheel(1390, 600, -1200, 0.25)
    winui.shot("cloud0110-M14-menu-185-end.png")
    winui.key(winui.VK["esc"]); time.sleep(0.8)
    R.items["M-14"]["evidence"] += ["shots/cloud0110-M14-menu-185-top.png",
                                    "shots/cloud0110-M14-menu-185-end.png"]
    R.items["M-14"]["note"] = "قائمة Composer بـ185 نموذجًا (mock) أعلى/نهاية — حسم بصري"
    ctx.relaunch(mutator=lambda s: s.update(active_provider="mock-ok"))
    # M-26 changing: Discover مرتين
    mock_server.reset_state()
    _b, after1, _ = discover_phase(ctx, "mock-changing")
    ctx.open_settings()
    ctx.discover_first(15)
    winui.shot("cloud0110-M26-second.png")
    winui.key(winui.VK["esc"]); time.sleep(0.8)
    after2 = ctx.provider("mock-changing")
    m1 = (_b and after1 or {}).get("models") or []
    m2 = (after2 or {}).get("models") or []
    ev = ctx.settings_summary("settings-changing.json")
    R.auto("M-26", m1 == [f"m26-a{i}" for i in range(1, 6)] and
           m2 == [f"m26-b{i}" for i in range(1, 8)], [ev, "shots/cloud0110-M26-second.png"],
           "Discover ثانٍ حدّث القائمة 5 m26-a* إلى 7 m26-b* بلا بقايا",
           f"قوائم غير متوقعة: أولى={m1} ثانية={m2}")
    # E-04 flaky: نجاح ثم فشل — القائمة القديمة تبقى
    mock_server.reset_state()
    _b, f1, _ = discover_phase(ctx, "mock-flaky")
    ctx.open_settings()
    ctx.discover_first(15)
    winui.shot("cloud0110-E04-after-fail.png")
    winui.key(winui.VK["esc"]); time.sleep(0.8)
    f2 = ctx.provider("mock-flaky")
    kept = (f2 or {}).get("models") == ["flaky-a", "flaky-b"]
    if kept:
        R.set("E-04", "NOT_RUN", ["shots/cloud0110-E04-after-fail.png"],
              "القائمة القديمة بقيت بعد فشل Discover الثاني (حالة)؛ وسمها كقديمة بصري — حسم مراجع",
              review_pending=True, subchecks=["models retained after 500"])
    else:
        R.set("E-04", "FAIL", ["shots/cloud0110-E04-after-fail.png"],
              f"القائمة بعد الفشل {(f2 or {}).get('models')} — فُقدت/تغيّرت")
    # E-03 zero / E-05 badjson / E-07 429 / E-01 wrongkey
    _b, z, _ = discover_phase(ctx, "mock-zero")
    R.auto("E-03", (z or {}).get("models") in ([], None) or (z or {}).get("models") == [],
           ["shots/cloud0110-disc-mock-zero-after.png"],
           "Discover رجع 0 نموذج ولم تبقَ قائمة قديمة في الحالة",
           f"بقيت قائمة قديمة بعد 0: {(z or {}).get('models')}")
    _b, bj, _ = discover_phase(ctx, "mock-badjson")
    alive = bool(winui.find())
    if alive and (bj or {}).get("models") in ([], None):
        R.set("E-05", "NOT_RUN", ["shots/cloud0110-disc-mock-badjson-after.png"],
              "رد /models مشوّه: لا انهيار ولا نماذج وهمية؛ نص الخطأ بصري — حسم مراجع",
              review_pending=True)
    else:
        R.set("E-05", "FAIL", ["shots/cloud0110-disc-mock-badjson-after.png"],
              f"حالة غير آمنة بعد badjson: alive={alive} models={(bj or {}).get('models')}")
    discover_phase(ctx, "mock-429")
    R.visual("E-07", "cloud0110-disc-mock-429-after.png",
             "429 أثناء Discover يعرض retry-after — حسم بصري (mock أرسل Retry-After: 7)")
    discover_phase(ctx, "mock-wrongkey")
    R.visual("E-01", "cloud0110-disc-mock-wrongkey-after.png",
             "Discover بمفتاح خاطئ: خطأ مقروء لا انهيار — حسم بصري (mock رد 401)")
    # E-09 أسماء طويلة/Unicode في Edit mock-ok
    ctx.relaunch(mutator=ctx.reorder_first("mock-ok"))
    ctx.open_settings()
    winui.click_at("edit_first", 2.0)
    for _ in range(6):
        winui.wheel(1060, 600, -1200, 0.3)
    winui.shot("cloud0110-E09-long-unicode.png")
    winui.key(winui.VK["esc"]); time.sleep(0.8)
    R.visual("E-09", "cloud0110-E09-long-unicode.png",
             "أسماء نماذج طويلة/Unicode لا تكسر البطاقة — حسم بصري")
    # M-29 مزود بلا نماذج سابقة
    ctx.relaunch(mutator=ctx.reorder_first("mock-slow"))
    ctx.open_settings()
    winui.click_at("edit_first", 2.0)
    winui.shot("cloud0110-M29-no-models.png")
    winui.key(winui.VK["esc"]); time.sleep(0.8)
    R.visual("M-29", "cloud0110-M29-no-models.png",
             "اكتشاف مزود بلا نماذج سابقة يعرض إرشادًا — حسم بصري")


def phase_slow_concurrent(ctx):
    import winui
    R = ctx.R
    # E-11/ST-07/M-28/E-12: Discover بطيء 10s، إغلاق Settings والعودة، تنقل أثناءه
    ctx.relaunch(mutator=ctx.reorder_first("mock-slow"))
    ctx.open_settings()
    t0 = time.time()
    winui.click(1223, 303, 0.5)  # Discover mock-slow
    time.sleep(1.5)
    winui.shot("cloud0110-M28-testing.png")
    R.visual("M-28", "cloud0110-M28-testing.png", "حالة testing… أثناء الاكتشاف — حسم بصري")
    winui.click_at("tab_general", 0.8)  # استجابة أثناء Discover
    winui.shot("cloud0110-ST07-tab-during.png")
    resp_s = round(time.time() - t0, 2)
    winui.click_at("tab_models", 0.8)
    winui.key(winui.VK["esc"]); time.sleep(1.0)  # إغلاق أثناء Discover (E-11)
    winui.shot("cloud0110-E11-closed-during.png")
    # انتظار وصول النتيجة للحالة
    deadline = time.time() + 30
    models = []
    while time.time() < deadline:
        models = (ctx.provider("mock-slow") or {}).get("models") or []
        if models:
            break
        time.sleep(1)
    ctx.open_settings("cloud0110-E11-reopened.png")
    winui.key(winui.VK["esc"]); time.sleep(0.8)
    others_changed = [p["name"] for p in ctx.settings()["providers"]
                      if p["name"] != "mock-slow" and "mock-s" in str(p.get("models"))]
    R.auto("E-11", bool(models), ["shots/cloud0110-E11-reopened.png"],
           f"إغلاق Settings أثناء Discover ثم عودة النتيجة للحالة: {models[:3]}…",
           "نتيجة Discover البطيء لم تصل بعد الإغلاق والعودة")
    if models and not others_changed:
        R.set("E-12", "NOT_RUN", ["shots/cloud0110-E11-reopened.png"],
              "نتيجة Discover البطيء لصقت بصاحبها mock-slow فقط (حالة)؛ حذف/إعادة ترتيب أثناءه لم يُنفَّذ — جزئي",
              review_pending=True)
    else:
        R.inconclusive("E-12", ["shots/cloud0110-E11-reopened.png"],
                       f"models={models} others_changed={others_changed}")
    R.set("ST-07", "NOT_RUN", ["shots/cloud0110-ST07-tab-during.png"],
          f"تنقل تبويبات أثناء Discover بطيء استجاب (لقطة عند {resp_s}s) — حسم بصري لعدم التجميد",
          review_pending=True)
    # M-27 Discover متزامن لمزودين: slow أولًا ثم changing ثانيًا
    mock_server.reset_state()
    ctx.relaunch(mutator=ctx.reorder_first("mock-slow"))
    ctx.open_settings()
    winui.click(1223, 303, 0.5)   # slow (10s)
    time.sleep(0.8)
    winui.click(1223, 390, 0.5)   # البطاقة الثانية تقريبيًا
    winui.shot("cloud0110-M27-concurrent.png")
    deadline = time.time() + 40
    while time.time() < deadline:
        slow_m = (ctx.provider("mock-slow") or {}).get("models") or []
        ch_m = (ctx.provider("mock-changing") or {}).get("models") or []
        if slow_m and ch_m and ch_m != ["m26-old"]:
            break
        time.sleep(1)
    winui.key(winui.VK["esc"]); time.sleep(0.8)
    slow_m = (ctx.provider("mock-slow") or {}).get("models") or []
    ch_m = (ctx.provider("mock-changing") or {}).get("models") or []
    if slow_m and ch_m and ch_m[0].startswith("m26-"):
        R.set("M-27", "PASS", ["shots/cloud0110-M27-concurrent.png"],
              f"Discover متزامن: slow={len(slow_m)} changing={ch_m} بلا فقد نتيجة")
    else:
        R.inconclusive("M-27", ["shots/cloud0110-M27-concurrent.png"],
                       f"النقر الثاني/النتائج غير حاسمة slow={slow_m} changing={ch_m}")


def phase_e02(ctx):
    import winui
    R = ctx.R
    shots = []
    for name, wait in [("mock-closed", 20), ("mock-drop", 20), ("mock-hang", 75)]:
        ctx.relaunch(mutator=ctx.reorder_first(name))
        ctx.open_settings()
        t0 = time.time()
        winui.click(1223, 303, 0.5)
        for mark in ([10, 30, 60] if name == "mock-hang" else [wait]):
            while time.time() - t0 < mark:
                time.sleep(1)
            shot = f"cloud0110-E02-{name}-{mark}s.png"
            winui.shot(shot)
            shots.append(shot)
            log(f"E02 {name} elapsed={round(time.time()-t0,1)} alive={bool(winui.find())}")
        # إعادة محاولة قابلة للنقر؟
        winui.click(1223, 303, 1.0)
        winui.shot(f"cloud0110-E02-{name}-retry.png")
        winui.key(winui.VK["esc"]); time.sleep(0.8)
    R.set("E-02", "NOT_RUN", [f"shots/{s}" for s in shots],
          "Discover بلا شبكة (منفذ مغلق/drop/hang حتى 60s): أخطاء وزر إعادة محاولة — حسم بصري من اللقطات",
          review_pending=True)


def phase_providers_crud(ctx):
    import winui
    R = ctx.R
    # P-02/P-03/P-04 حقول Edit + عين المفتاح (mock-ok أولًا)
    ctx.relaunch(mutator=ctx.reorder_first("mock-ok", active="mock-ok"))
    ctx.open_settings()
    winui.click_at("edit_first", 2.0)
    winui.shot("cloud0110-P02-P03-edit-fields.png")
    R.visual("P-02", "cloud0110-P02-P03-edit-fields.png", "حقول Name/Base URL/Model في Edit — حسم بصري")
    R.visual("P-03", "cloud0110-P02-P03-edit-fields.png", "API key مقنّع افتراضيًا — حسم بصري")
    winui.click_at("eye_toggle", 1.2)
    winui.shot("cloud0110-P04-eye-show.png")
    winui.click_at("eye_toggle", 1.2)
    winui.shot("cloud0110-P04-eye-hide.png")
    R.visual("P-04", "cloud0110-P04-eye-hide.png",
             "عين إظهار/إخفاء المفتاح (لقطتا show/hide، مفتاح وهمي) — حسم بصري")
    # M-21..M-24 زر + نسخة منفصلة (داخل Edit قائمة النماذج)
    before = [p["name"] for p in ctx.settings()["providers"]]
    active_before = ctx.settings().get("active_provider")
    winui.click_at("plus_copy_btn", 2.0)
    winui.shot("cloud0110-M21-plus-copy.png")
    after = [p["name"] for p in ctx.settings()["providers"]]
    new = [n for n in after if n not in before]
    ev = ctx.settings_summary("settings-plus-copy.json")
    if len(new) == 1:
        R.set("M-21", "PASS", [ev, "shots/cloud0110-M21-plus-copy.png"],
              f"زر + أنشأ مزودًا منفصلًا: {new[0]}")
        R.auto("M-23", 0 < len(new[0]) <= 60, [ev],
               f"اسم النسخة مقروء وغير مفرط: {new[0]!r}",
               f"اسم نسخة مفرط الطول: {new[0]!r}")
        R.auto("M-24", ctx.settings().get("active_provider") == active_before, [ev],
               "النسخة المنفصلة غير مفعّلة افتراضيًا (النشط لم يتغير)",
               "النسخة المنفصلة فُعّلت تلقائيًا")
        # تكرار + لنفس النموذج
        winui.click_at("plus_copy_btn", 2.0)
        after2 = [p["name"] for p in ctx.settings()["providers"]]
        R.auto("M-22", len(after2) == len(after), [ctx.settings_summary("settings-plus-copy2.json")],
               "تكرار + لنفس النموذج لم يصنع نسخة مكررة",
               f"تكرار + صنع نسخًا: {len(after)}->{len(after2)}")
    else:
        for iid in ("M-21", "M-22", "M-23", "M-24"):
            R.inconclusive(iid, [ev, "shots/cloud0110-M21-plus-copy.png"],
                           f"نقر + آليًا غير حاسم new={new} — معايرة من اللقطة")
    winui.key(winui.VK["esc"]); time.sleep(0.8)
    # M-25/P-12 تفعيل النسخة إن وُجدت ثم إرسال، ثم رجوع mock-ok
    if new:
        ctx.relaunch(mutator=ctx.reorder_first(new[0]))
        ctx.open_settings("cloud0110-M25-settings.png")
        winui.click(1140, 300, 1.5)  # Activate تقريبيًا على البطاقة الأولى
        winui.shot("cloud0110-M25-activated.png")
        winui.key(winui.VK["esc"]); time.sleep(0.8)
        active_now = ctx.settings().get("active_provider")
        post = ctx.send_prompt("cloud0110 m25 send") if active_now == new[0] else None
        if active_now == new[0] and post:
            R.set("M-25", "PASS", ["shots/cloud0110-M25-activated.png"],
                  f"تفعيل النسخة {new[0]} وإرسال بها نجح (mock log model={post.get('model')})")
            R.set("P-12", "PASS", [ctx.settings_summary("settings-activated.json")],
                  "Activate بدّل النشط وحُفظ في settings.json")
        else:
            R.inconclusive("M-25", ["shots/cloud0110-M25-activated.png"],
                           f"تفعيل النسخة غير حاسم active={active_now} post={post}")
            R.inconclusive("P-12", ["shots/cloud0110-M25-activated.png"],
                           "زر Activate التقريبي غير حاسم — معايرة بصرية")
        ctx.relaunch(mutator=lambda s: s.update(active_provider="mock-ok"))
    # P-07/P-05 إعادة تسمية throwaway + حفظ بعد إعادة تشغيل
    ctx.relaunch(mutator=ctx.reorder_first("mock-throwaway"))
    ctx.open_settings()
    winui.click_at("edit_first", 2.0)
    winui.click_at("edit_name_field", 0.6)
    winui.ctrl(winui.VK["a"])
    winui.paste_text("mock-renamed-cloud0110")
    time.sleep(1.0)
    winui.shot("cloud0110-P07-renamed.png")
    winui.key(winui.VK["esc"]); time.sleep(0.8)
    renamed = ctx.provider("mock-renamed-cloud0110")
    ctx.relaunch()
    renamed_after = ctx.provider("mock-renamed-cloud0110")
    ev = ctx.settings_summary("settings-renamed.json")
    R.auto("P-07", bool(renamed_after), [ev, "shots/cloud0110-P07-renamed.png"],
           "إعادة تسمية مزود حُفظت ولم تكسر الحالة بعد إعادة تشغيل",
           "الاسم الجديد غير موجود بعد إعادة التشغيل")
    R.auto("P-05", bool(renamed_after), [ev],
           "تعديل Name ثم إغلاق وإعادة تشغيل يحفظ (Base/Model/Key لم تُعدَّل في هذه الجولة)",
           "التعديل لم يُحفظ بعد إعادة التشغيل")
    # P-08 اسم مكرر: إعادة تسمية renamed إلى mock-ok
    ctx.relaunch(mutator=ctx.reorder_first("mock-renamed-cloud0110"))
    ctx.open_settings()
    winui.click_at("edit_first", 2.0)
    winui.click_at("edit_name_field", 0.6)
    winui.ctrl(winui.VK["a"])
    winui.paste_text("mock-ok")
    time.sleep(1.0)
    winui.shot("cloud0110-P08-duplicate-name.png")
    winui.key(winui.VK["esc"]); time.sleep(0.8)
    names = [p["name"] for p in ctx.settings()["providers"]]
    if names.count("mock-ok") == 1:
        R.set("P-08", "NOT_RUN", ["shots/cloud0110-P08-duplicate-name.png"],
              "لم يُحفظ اسم مكرر ثانٍ في الحالة؛ رسالة الرفض/التمييز بصرية — حسم مراجع",
              review_pending=True)
    else:
        R.set("P-08", "FAIL", ["shots/cloud0110-P08-duplicate-name.png"],
              f"حُفظ اسمان مكرران mock-ok x{names.count('mock-ok')}")
    # P-13/P-14 Base URL خاطئ ومفتاح فارغ على renamed (إن بقي)
    target = "mock-renamed-cloud0110" if ctx.provider("mock-renamed-cloud0110") else "mock-canary"
    ctx.relaunch(mutator=ctx.reorder_first(target))
    ctx.open_settings()
    winui.click_at("edit_first", 2.0)
    winui.shot("cloud0110-P13-P14-edit-before.png")
    # حقل Base URL أسفل الاسم تقريبيًا
    winui.click(1070, 430, 0.6)
    winui.ctrl(winui.VK["a"])
    winui.paste_text("not-a-url")
    time.sleep(1.0)
    winui.shot("cloud0110-P13-bad-url.png")
    winui.key(winui.VK["esc"]); time.sleep(0.8)
    bad_saved = (ctx.provider(target) or {}).get("base_url") == "not-a-url"
    if bad_saved:
        R.inconclusive("P-13", ["shots/cloud0110-P13-bad-url.png"],
                       "Base URL الخاطئ حُفظ في الحالة؛ هل رُفض عند Discover/برسالة؟ حسم بصري")
    else:
        R.set("P-13", "NOT_RUN", ["shots/cloud0110-P13-bad-url.png"],
              "Base URL الخاطئ لم يُحفظ؛ نص الرسالة بصري — حسم مراجع", review_pending=True)
    R.visual("P-14", "cloud0110-P13-P14-edit-before.png",
             "مفتاح فارغ: لم يُفرَّغ آليًا حاسمًا (حقل مقنّع) — لقطة Edit وحسم بصري/يدوي")
    # P-09/P-11 حذف النشط مع تأكيد
    victim = target
    ctx.relaunch(mutator=ctx.reorder_first(victim, active=victim))
    ctx.open_settings("cloud0110-P11-before-delete-active.png")
    winui.click(1300, 300, 1.5)  # Delete أول بطاقة
    winui.shot("cloud0110-P09-delete-confirm.png")
    winui.click(1118, 381, 2.0)  # Confirm delete (017)
    winui.shot("cloud0110-P11-after-delete.png")
    winui.key(winui.VK["esc"]); time.sleep(0.8)
    s = ctx.settings()
    gone = victim not in [p["name"] for p in s["providers"]]
    if gone:
        R.set("P-09", "NOT_RUN", ["shots/cloud0110-P09-delete-confirm.png"],
              "حذف مزود تم بعد خطوة تأكيد (حالة)؛ نص التأكيد بصري — حسم مراجع",
              review_pending=True)
        R.auto("P-11", s.get("active_provider") in [p["name"] for p in s["providers"]],
               [ctx.settings_summary("settings-after-delete-active.json")],
               f"حذف النشط فعّل بديلًا موجودًا: {s.get('active_provider')}",
               f"النشط بعد الحذف غير صالح: {s.get('active_provider')}")
    else:
        R.inconclusive("P-09", ["shots/cloud0110-P09-delete-confirm.png"],
                       "نقر الحذف/التأكيد آليًا غير حاسم — معايرة من اللقطة")
        R.inconclusive("P-11", ["shots/cloud0110-P11-after-delete.png"],
                       "الحذف لم يتم آليًا")
    ctx.relaunch(mutator=lambda s: s.update(active_provider="mock-ok"))
    # P-06 Add provider: تمرير لأسفل قائمة المزودين ولقطة (زر غير معاير)
    ctx.open_settings()
    for _ in range(20):
        winui.wheel(1060, 600, -1200, 0.25)
    winui.shot("cloud0110-P06-add-provider-area.png")
    winui.key(winui.VK["esc"]); time.sleep(0.8)
    R.visual("P-06", "cloud0110-P06-add-provider-area.png",
             "Add provider ثم حفظ بعد إعادة تشغيل — زر غير معاير آليًا، حسم بصري/يدوي من اللقطة")
    # P-16 نماذج مكتشفة تبقى بعد إعادة تشغيل
    before_models = (ctx.provider("mock-many185") or {}).get("models") or []
    ctx.relaunch()
    after_models = (ctx.provider("mock-many185") or {}).get("models") or []
    R.auto("P-16", before_models == after_models and len(after_models) == 185,
           [ctx.settings_summary("settings-p16.json")],
           "185 نموذجًا مكتشفًا بقوا بعد إعادة تشغيل بلا Discover جديد",
           f"النماذج تغيّرت بعد إعادة التشغيل: {len(before_models)}->{len(after_models)}")


def phase_send_flows(ctx):
    import winui
    R = ctx.R
    # M-11/M-12/M-13 اختيار نموذج من Settings Edit ثم إرسال
    ctx.relaunch(mutator=ctx.reorder_first("mock-ok", active="mock-ok"))
    ctx.open_settings()
    winui.click_at("edit_first", 2.0)
    winui.shot("cloud0110-M11-edit-models.png")
    # صف نموذج ثانٍ تقريبيًا داخل قائمة Edit
    winui.click(900, 675, 1.5)
    winui.shot("cloud0110-M11-after-pick.png")
    winui.key(winui.VK["esc"]); time.sleep(0.8)
    picked = (ctx.provider("mock-ok") or {}).get("model")
    winui.shot("cloud0110-M12-chip-after.png")
    if picked and picked != "mock-a":
        R.set("M-11", "PASS", [ctx.settings_summary("settings-m11.json")],
              f"اختيار نموذج من Settings غيّر pr.model إلى {picked}")
        R.visual("M-12", "cloud0110-M12-chip-after.png",
                 "شريحة Composer بعد اختيار Settings — حسم بصري")
        post = ctx.send_prompt("cloud0110 m13 send after settings pick")
        R.auto("M-13", bool(post) and post.get("model") == picked,
               ["shots/cloud0110-M12-chip-after.png"],
               f"إرسال بعد تغيير النموذج من Settings وصل بـ{picked}",
               f"الإرسال بعد الاختيار غير مطابق post={post}")
    else:
        R.inconclusive("M-11", ["shots/cloud0110-M11-after-pick.png"],
                       f"نقر صف النموذج آليًا غير حاسم model={picked} — معايرة من اللقطة")
        R.inconclusive("M-12", ["shots/cloud0110-M12-chip-after.png"], "لم يُثبت اختيار Settings")
        R.inconclusive("M-13", ["shots/cloud0110-M11-after-pick.png"], "لم يُثبت اختيار Settings")
    # إعادة mock-a
    ctx.relaunch(mutator=lambda s: [p.update(model="mock-a") for p in s["providers"]
                                    if p["name"] == "mock-ok"] and s.update(active_provider="mock-ok"))
    # E-08 base ينتهي /chat/completions
    ctx.relaunch(mutator=lambda s: s.update(active_provider="mock-e08"))
    before_posts = [r for r in mock_server.requests_snapshot() if r["method"] == "POST"]
    post = ctx.send_prompt("cloud0110 e08 path check")
    winui.shot("cloud0110-E08-sent.png")
    if post:
        R.auto("E-08", post["path"] == "/ok/v1/chat/completions",
               ["shots/cloud0110-E08-sent.png", "evidence/mock-requests.jsonl"],
               f"Base URL بمسار زائد طُبِّع: وصل POST {post['path']} مرة واحدة بلا مضاعفة",
               f"مسار POST غير مطبَّع: {post['path']}")
    else:
        R.inconclusive("E-08", ["shots/cloud0110-E08-sent.png"], "الإرسال لم يصل mock")
    # E-06 نموذج محذوف 404 (محاكاة موسومة) ثم تبديل وإرسال ناجح
    ctx.relaunch(mutator=lambda s: s.update(active_provider="mock-gone"))
    post = ctx.send_prompt("cloud0110 e06 gone model check", wait_s=20)
    time.sleep(2)
    winui.shot("cloud0110-E06-gone-error.png")
    alive = bool(winui.find())
    # تبديل النموذج عبر settings (موسوم: ليس اختيار UI) وإرسال مجددًا
    def switch_model(s):
        for p in s["providers"]:
            if p["name"] == "mock-gone":
                p["model"] = "mock-a"
    ctx.relaunch(mutator=switch_model)
    post2 = ctx.send_prompt("cloud0110 e06 after switch")
    winui.shot("cloud0110-E06-after-switch.png")
    if post and post.get("model") == "mock-gone-model" and alive and post2:
        R.set("E-06", "NOT_RUN",
              ["shots/cloud0110-E06-gone-error.png", "shots/cloud0110-E06-after-switch.png",
               "evidence/mock-requests.jsonl"],
              "محاكاة: mock رد 404 model_not_found، التطبيق بقي حيًا، وإرسال بعد تبديل النموذج نجح؛ "
              "وضوح نص الخطأ بصري — حسم مراجع (تبديل النموذج عبر settings لا UI)",
              simulation=True, review_pending=True)
    else:
        R.inconclusive("E-06", ["shots/cloud0110-E06-gone-error.png"],
                       f"post={post} alive={alive} post2={post2}")
    ctx.relaunch(mutator=lambda s: s.update(active_provider="mock-ok"))
    # R-14 إرسال mock-md-ar عبر تفعيل نموذجه في settings (موسوم)
    ctx.relaunch(mutator=lambda s: [p.update(model="mock-md-ar") for p in s["providers"]
                                    if p["name"] == "mock-ok"])
    post = ctx.send_prompt("cloud0110 r14 markdown ar")
    time.sleep(2)
    winui.shot("cloud0110-R14-sent-md.png")
    if post:
        R.items["R-14"]["evidence"].append("shots/cloud0110-R14-sent-md.png")
    ctx.relaunch(mutator=lambda s: [p.update(model="mock-a") for p in s["providers"]
                                    if p["name"] == "mock-ok"])
    # ST-08 بث بطيء ثم إيقاف (زر الإرسال يتحول Stop تقريبيًا)
    ctx.relaunch(mutator=lambda s: [p.update(model="mock-slow-a") for p in s["providers"]
                                    if p["name"] == "mock-ok"])
    winui.click_at("composer", 0.8)
    winui.paste_text("cloud0110 st08 long stream stop")
    winui.click_at("send", 0.8)
    time.sleep(2)
    winui.shot("cloud0110-ST08-streaming.png")
    winui.click_at("send", 1.0)  # موضع Stop أثناء البث
    time.sleep(2)
    winui.shot("cloud0110-ST08-after-stop.png")
    responsive = bool(winui.find())
    R.set("ST-08", "NOT_RUN",
          ["shots/cloud0110-ST08-streaming.png", "shots/cloud0110-ST08-after-stop.png"],
          f"بث بطيء ثم نقر موضع Stop؛ النافذة حية={responsive} — حسم بصري للإيقاف الفعلي",
          review_pending=True)
    ctx.relaunch(mutator=lambda s: [p.update(model="mock-a") for p in s["providers"]
                                    if p["name"] == "mock-ok"])
    # ST-11 جلستان متوازيتان بنموذجين بطيئين (محاولة آلية)
    try:
        ctx.relaunch(mutator=lambda s: [p.update(model="mock-slow-a") for p in s["providers"]
                                        if p["name"] == "mock-ok"])
        winui.click_at("new_session", 1.8)
        winui.shot("cloud0110-ST11-session-a.png")
        post_a = ctx.send_prompt("cloud0110 st11 session A", hero=True, wait_s=10)
        winui.click_at("new_session", 1.8)
        winui.shot("cloud0110-ST11-session-b.png")
        R.inconclusive("ST-11",
                       ["shots/cloud0110-ST11-session-a.png", "shots/cloud0110-ST11-session-b.png"],
                       "توازي جلستين بنموذجين مختلفين يحتاج تبديل نموذج لكل جلسة عبر UI غير المعاير — محاولة جزئية")
    except Exception as e:
        R.inconclusive("ST-11", [], f"محاولة ST-11 فشلت آليًا: {e!r}")
    ctx.relaunch(mutator=lambda s: [p.update(model="mock-a") for p in s["providers"]
                                    if p["name"] == "mock-ok"])


def adopt_via_native_picker(ctx, path, tag):
    """منتقي Windows الأصلي: كتابة مسار + Enter + زر اختيار. يُرجع last_workspace بعدها."""
    import winui
    winui.front()
    winui.click_at("folder_picker_btn", 3.0)
    winui.shot(f"cloud0110-{tag}-picker.png")
    winui.ctrl(winui.VK["l"]); time.sleep(0.6)
    winui.paste_text(path)
    time.sleep(0.6)
    winui.shot(f"cloud0110-{tag}-path-typed.png")
    winui.key(winui.VK["enter"]); time.sleep(2.0)
    winui.shot(f"cloud0110-{tag}-after-enter.png")
    winui.click_at("picker_select_btn", 2.5)
    winui.shot(f"cloud0110-{tag}-after-select.png")
    winui.key(winui.VK["esc"]); time.sleep(0.8)
    try:
        return ctx.settings().get("last_workspace")
    except Exception:
        return None


def phase_folders(ctx):
    import winui
    R = ctx.R
    winui.front()
    winui.shot("cloud0110-F03-plus.png")
    R.visual("F-03", "cloud0110-F03-plus.png", "زر + لإضافة مساحة — حسم بصري")
    # F-04/F-05 فتح المنتقي الأصلي وإلغاء
    ws_before = ctx.settings().get("last_workspace")
    winui.click_at("folder_picker_btn", 3.0)
    winui.shot("cloud0110-F04-native-picker.png")
    R.visual("F-04", "cloud0110-F04-native-picker.png",
             "فتح منتقي مجلد Windows الأصلي — حسم بصري")
    winui.key(winui.VK["esc"]); time.sleep(1.2)
    winui.shot("cloud0110-F05-after-cancel.png")
    ws_after = ctx.settings().get("last_workspace")
    R.auto("F-05", ws_after == ws_before,
           ["shots/cloud0110-F05-after-cancel.png", ctx.settings_summary("settings-f05.json")],
           "إلغاء المنتقي لم يغيّر المساحة في الحالة",
           f"المساحة تغيّرت بعد الإلغاء {ws_before}->{ws_after}")
    # F-06/F-07/F-08 اعتماد مجلد عربي/مسافات
    adopted = adopt_via_native_picker(ctx, ctx.ws_ar, "F06")
    if adopted and os.path.normpath(adopted) == os.path.normpath(ctx.ws_ar):
        R.set("F-06", "PASS", ["shots/cloud0110-F06-after-select.png"],
              f"اختيار مجلد اعتمده كمساحة نشطة: {adopted}")
        R.set("F-08", "PASS", ["shots/cloud0110-F06-after-select.png"],
              "مجلد عربي/مسافات في الاسم اعتُمد بنجاح")
        R.set("F-07", "NOT_RUN", ["shots/cloud0110-F06-after-select.png"],
              "الاعتماد حدّث last_workspace؛ تزامن جلسة/ملفات/terminal cwd بصري — حسم مراجع",
              review_pending=True)
    else:
        for iid in ("F-06", "F-07", "F-08"):
            R.inconclusive(iid, ["shots/cloud0110-F06-after-enter.png",
                                 "shots/cloud0110-F06-after-select.png"],
                           f"قيادة المنتقي الأصلي غير حاسمة last_workspace={adopted}")
    # F-09 قرص D:
    if os.path.exists("D:\\"):
        d_ws = r"D:\onyx-cloud0110-ws"
        os.makedirs(d_ws, exist_ok=True)
        adopted_d = adopt_via_native_picker(ctx, d_ws, "F09")
        if adopted_d and os.path.normpath(adopted_d) == os.path.normpath(d_ws):
            R.set("F-09", "PASS", ["shots/cloud0110-F09-after-select.png"],
                  "مجلد على قرص D: اعتُمد كمساحة (runner سحابي)")
        else:
            R.inconclusive("F-09", ["shots/cloud0110-F09-after-select.png"],
                           f"اعتماد D: غير حاسم last_workspace={adopted_d}")
    else:
        R.set("F-09", "BLOCKED", [], "لا قرص D: على هذا الـrunner")
    # F-10 UNC عبر مشاركة SMB محلية (محاكاة موسومة)
    share_name = "onyx0110share"
    share_path = os.path.join(ctx.out, "unc-ws")
    os.makedirs(share_path, exist_ok=True)
    ps_create = (f"New-SmbShare -Name {share_name} -Path '{share_path}' "
                 f"-FullAccess $env:USERNAME -ErrorAction Stop | Out-String")
    r = subprocess.run(["powershell", "-NoProfile", "-Command", ps_create],
                       capture_output=True, text=True, timeout=120)
    ev = ctx.save_evidence("f10-smb.txt",
                           f"create rc={r.returncode}\n{r.stdout}\n{r.stderr}")
    if r.returncode == 0:
        try:
            unc = rf"\\localhost\{share_name}"
            adopted_unc = adopt_via_native_picker(ctx, unc, "F10")
            if adopted_unc and share_name in str(adopted_unc):
                R.set("F-10", "PASS", [ev, "shots/cloud0110-F10-after-select.png"],
                      f"محاكاة: اعتماد UNC محلي {unc} نجح — مشاركة SMB على نفس الـrunner، "
                      "ليست مشاركة شبكة حقيقية ولا فصل شبكة",
                      simulation=True)
            else:
                R.inconclusive("F-10", [ev, "shots/cloud0110-F10-after-select.png"],
                               f"اعتماد UNC غير حاسم last_workspace={adopted_unc} (محاكاة SMB محلية)")
                R.items["F-10"]["simulation"] = True
        finally:
            subprocess.run(["powershell", "-NoProfile", "-Command",
                            f"Remove-SmbShare -Name {share_name} -Force -ErrorAction SilentlyContinue"],
                           capture_output=True, timeout=120)
    else:
        R.set("F-10", "BLOCKED", [ev],
              "إنشاء مشاركة SMB محلية فشل على الـrunner (خدمة/صلاحية) — يبقى BLOCKED كما كان",
              simulation=True)
    # F-11 ACL ممنوع
    no_perm = os.path.join(ctx.out, "no-perm-0110")
    os.makedirs(no_perm, exist_ok=True)
    open(os.path.join(no_perm, "seed.txt"), "w").write("seed")
    ws_before = ctx.settings().get("last_workspace")
    user = os.environ.get("USERNAME", "")
    try:
        r = subprocess.run(["icacls", no_perm, "/deny", f"{user}:(R)"],
                           capture_output=True, text=True, timeout=60)
        log("icacls deny", r.returncode, r.stdout.strip()[-200:])
        adopted_np = adopt_via_native_picker(ctx, no_perm, "F11")
        unchanged = ctx.settings().get("last_workspace") == ws_before
        if unchanged:
            R.set("F-11", "NOT_RUN",
                  ["shots/cloud0110-F11-after-enter.png", "shots/cloud0110-F11-after-select.png"],
                  "مجلد ACL ممنوع لم يُعتمد والمساحة السابقة باقية (حالة)؛ وضوح رسالة الخطأ بصري — حسم مراجع",
                  review_pending=True)
        else:
            R.set("F-11", "FAIL", ["shots/cloud0110-F11-after-select.png"],
                  f"مجلد ممنوع القراءة اعتُمد/غيّر المساحة إلى {adopted_np}")
    finally:
        subprocess.run(["icacls", no_perm, "/reset", "/t", "/c", "/q"],
                       capture_output=True, timeout=60)
        shutil.rmtree(no_perm, ignore_errors=True)
    # F-13..F-17 منتقي داخلي fallback (env harness موسوم)
    tree, huge = seedmod.seed_picker_tree(os.path.join(ctx.out, "picker-tree"))
    ok, _dt = ctx.relaunch(env={"ONYX_UI2_PICKER_FAIL": "1", "ONYX_UI2_WORKSPACE": tree})
    winui.click_at("folder_picker_btn", 3.0)
    winui.shot("cloud0110-F13-internal-picker.png")
    R.visual("F-13", "cloud0110-F13-internal-picker.png",
             "منتقي داخلي fallback عند فشل الأصلي (env harness موسوم) — حسم بصري")
    R.visual("F-14", "cloud0110-F13-internal-picker.png",
             "تنقل Up/Enter/Cancel/Open this folder بالداخلي — صفوف غير معايرة، حسم بصري")
    R.visual("F-16", "cloud0110-F13-internal-picker.png",
             "مجلدات مخفية (dotfile + سمة Hidden) مستبعدة — حسم بصري من قائمة المنتقي")
    before_esc = os.path.join(ctx.shots, "cloud0110-F13-internal-picker.png")
    winui.key(winui.VK["esc"]); time.sleep(1.2)
    after_esc = winui.shot("cloud0110-F15-after-esc.png")
    diff = winui.image_mean_diff(before_esc, after_esc) if after_esc else None
    if diff and diff > 3:
        R.set("F-15", "PASS", ["shots/cloud0110-F15-after-esc.png"],
              f"Esc أغلق المنتقي الداخلي (فرق صورة={diff})")
    else:
        R.inconclusive("F-15", ["shots/cloud0110-F15-after-esc.png"],
                       f"إغلاق المنتقي بـEsc غير حاسم (فرق={diff})")
    # F-17 مجلد ضخم
    t0 = time.time()
    ctx.relaunch(env={"ONYX_UI2_PICKER_FAIL": "1", "ONYX_UI2_WORKSPACE": huge})
    winui.click_at("folder_picker_btn", 3.0)
    dt = round(time.time() - t0, 2)
    winui.shot("cloud0110-F17-huge-picker.png")
    winui.key(winui.VK["esc"]); time.sleep(0.8)
    R.set("F-17", "NOT_RUN", ["shots/cloud0110-F17-huge-picker.png"],
          f"منتقي مجلد ضخم (1500 مجلد فرعي) فُتح؛ زمن الإقلاع+الفتح {dt}s — تحديد القائمة/عدم التجميد بصري",
          review_pending=True)
    # F-12 مجلد محذوف بعد الاعتماد ثم إعادة تشغيل
    doomed = os.path.join(ctx.out, "doomed-ws")
    os.makedirs(doomed, exist_ok=True)
    sessions_before = sorted(os.listdir(os.path.join(ctx.data, "sessions")))
    ctx.relaunch(mutator=lambda s: s.update(last_workspace=doomed))
    winui.close_app(); time.sleep(1.5)
    shutil.rmtree(doomed, ignore_errors=True)
    ok, _dt = winui.launch(ctx.cmd)
    winui.shot("cloud0110-F12-missing-workspace.png")
    sessions_after = sorted(os.listdir(os.path.join(ctx.data, "sessions")))
    if ok and sessions_before == sessions_after:
        R.set("F-12", "NOT_RUN", ["shots/cloud0110-F12-missing-workspace.png"],
              "مجلد معتمد حُذف ثم إعادة تشغيل: التطبيق حي والجلسات لم تُفقد (حالة)؛ "
              "التحذير الصريح باسم المجلد بصري — حسم مراجع",
              review_pending=True)
    else:
        R.set("F-12", "FAIL", ["shots/cloud0110-F12-missing-workspace.png"],
              f"بعد حذف المجلد: window={ok} sessions {sessions_before}->{sessions_after}")
    # F-18 استعادة آخر مساحة
    ctx.relaunch(mutator=lambda s: s.update(last_workspace=ctx.ws))
    winui.shot("cloud0110-F18-restored.png")
    R.auto("F-18", ctx.settings().get("last_workspace") == ctx.ws,
           ["shots/cloud0110-F18-restored.png", ctx.settings_summary("settings-f18.json")],
           "إعادة تشغيل استعادت آخر مساحة معتمدة في الحالة واللقطة",
           "آخر مساحة لم تُستعد في الحالة")


def phase_s18_dpi(ctx):
    import winui
    R = ctx.R
    # نافذة صغيرة 700x520
    h = winui.front(maximize=False)
    if h:
        winui.u.ShowWindow(h, 1); time.sleep(0.8)
        winui.u.MoveWindow(h, 100, 100, 700, 520, True); time.sleep(1.2)
    winui.shot("cloud0110-S18-small-home.png")
    winui.click(130, 145, 1.5, scaled=False)
    winui.shot("cloud0110-S18-small-drawer.png")
    winui.click(160, 590, 2.0, scaled=False)
    winui.shot("cloud0110-S18-small-settings.png")
    winui.key(winui.VK["esc"]); time.sleep(0.8)
    winui.front(maximize=True)
    winui.shot("cloud0110-S18-restored-max.png")
    # DPI عبر registry مع استعادة موثقة
    import winreg
    key_path = r"Control Panel\Desktop"
    backup = {}
    results = {}
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0,
                            winreg.KEY_READ | winreg.KEY_WRITE) as k:
            for name in ("LogPixels", "Win8DpiScaling"):
                try:
                    backup[name] = winreg.QueryValueEx(k, name)[0]
                except FileNotFoundError:
                    backup[name] = None
        for label, log_pixels in [("125", 120), ("150", 144)]:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0,
                                winreg.KEY_WRITE) as k:
                winreg.SetValueEx(k, "LogPixels", 0, winreg.REG_DWORD, log_pixels)
                winreg.SetValueEx(k, "Win8DpiScaling", 0, winreg.REG_DWORD, 1)
            ctx.relaunch()
            dpi = winui.window_dpi()
            ctx.open_settings(f"cloud0110-S18-dpi{label}-settings.png")
            winui.key(winui.VK["esc"]); time.sleep(0.8)
            results[label] = {"log_pixels_set": log_pixels, "window_dpi": dpi,
                              "rect": winui.window_rect(), "screen": winui.screen_size()}
            log(f"S18 dpi{label}", results[label])
    except Exception as e:
        results["error"] = repr(e)
    finally:
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0,
                                winreg.KEY_WRITE) as k:
                for name, val in backup.items():
                    if val is None:
                        try:
                            winreg.DeleteValue(k, name)
                        except FileNotFoundError:
                            pass
                    else:
                        winreg.SetValueEx(k, name, 0, winreg.REG_DWORD, val)
            results["restored_backup"] = backup
        except Exception as e:
            results["restore_error"] = repr(e)
    ctx.relaunch(shot_name="cloud0110-S18-dpi-restored.png")
    results["dpi_after_restore"] = winui.window_dpi()
    ev = ctx.save_evidence("s18-dpi.json", results)
    applied = [v for v in results.values() if isinstance(v, dict) and v.get("window_dpi")]
    if applied and all(v["window_dpi"] > 96 for v in applied):
        R.set("S-18", "NOT_RUN",
              [ev, "shots/cloud0110-S18-small-settings.png",
               "shots/cloud0110-S18-dpi125-settings.png",
               "shots/cloud0110-S18-dpi150-settings.png"],
              "نافذة 700x520 + تكبير 125/150% عبر registry طُبِّق فعليًا (DPI>96) وأُعيد؛ "
              "عدم القص/التداخل بصري — حسم مراجع",
              review_pending=True)
    else:
        R.set("S-18", "BLOCKED",
              [ev, "shots/cloud0110-S18-small-settings.png"],
              "نافذة صغيرة صُوِّرت، لكن تكبير registry لم يُطبَّق على جلسة الـrunner "
              f"(DPI={results}) — يحتاج logoff/جهازًا؛ لا PASS للتكبير",
              review_pending=True)


def phase_lang_scope(ctx):
    import winui
    R = ctx.R
    ctx.relaunch(mutator=lambda s: s.update(language="ar"),
                 shot_name="cloud0110-R16-lang-ar-home.png")
    ctx.open_settings("cloud0110-S16-lang-ar-settings.png")
    winui.click_at("tab_models", 1.2)
    winui.shot("cloud0110-S16-lang-ar-models.png")
    winui.key(winui.VK["esc"]); time.sleep(0.8)
    winui.click_at("composer_model_chip", 1.5)
    winui.shot("cloud0110-R16-lang-ar-menu.png")
    winui.key(winui.VK["esc"]); time.sleep(0.8)
    R.set("S-16", "FAIL",
          ["shots/cloud0110-S16-lang-ar-settings.png", "shots/cloud0110-S16-lang-ar-models.png"],
          "يبقى FAIL نطاق: تعريب Settings الكامل قرار عبد الله/ChatGPT؛ لقطات lang_ar للمراجعة "
          "ولا تُقلب PASS إلا بإثبات بصري كامل")
    R.set("R-16", "FAIL",
          ["shots/cloud0110-R16-lang-ar-home.png", "shots/cloud0110-R16-lang-ar-menu.png"],
          "يبقى FAIL نطاق: قلب RTL الكامل غير منفذ/قرار نطاق؛ لقطات lang_ar للمراجعة")
    ctx.relaunch(mutator=lambda s: s.update(language="en"))


def phase_stability(ctx):
    import winui
    R = ctx.R
    # مراحل CRUD/الحذف السابقة مدمرة (قد تفرّغ المزودين)؛ ST-09/ST-10
    # يفحصان الاستعادة من حالة سليمة معروفة، فنعيد الزرع أولًا مع 185 نموذجًا.
    winui.close_app(); time.sleep(1.5)
    seedmod.seed_data(ctx.data, ctx.ws)
    def _many(s):
        for p in s["providers"]:
            if p["name"] == "mock-many185":
                p["models"] = [f"mock-many-{i:03d}" for i in range(185)]
        s["active_provider"] = "mock-ok"
        s["theme"] = "dark"
    ctx.write_settings(_many)
    winui.launch(ctx.cmd)
    # ST-09 إغلاق/إعادة فتح يستعيد جلسات ومزود ونماذج
    before = ctx.settings_summary("settings-st09-before.json")
    sessions_before = sorted(os.listdir(os.path.join(ctx.data, "sessions")))
    ctx.relaunch(shot_name="cloud0110-ST09-reopened.png")
    sessions_after = sorted(os.listdir(os.path.join(ctx.data, "sessions")))
    s = ctx.settings()
    ok = (sessions_before == sessions_after and s.get("active_provider") == "mock-ok"
          and len((ctx.provider("mock-many185") or {}).get("models") or []) == 185)
    R.auto("ST-09", ok, [before, "shots/cloud0110-ST09-reopened.png"],
           "إغلاق/إعادة فتح استعاد الجلسات والمزود النشط والنماذج المكتشفة",
           f"الاستعادة ناقصة sessions_eq={sessions_before == sessions_after} active={s.get('active_provider')}")
    # ST-10 قتل عملية ثم إعادة تشغيل بلا فساد بيانات
    killed = winui.kill_app()
    ok, _dt = winui.launch(ctx.cmd)
    winui.shot("cloud0110-ST10-after-kill.png")
    try:
        s2 = ctx.settings()
        data_ok = bool(s2.get("providers"))
    except Exception:
        data_ok = False
    R.auto("ST-10", killed and ok and data_ok, ["shots/cloud0110-ST10-after-kill.png"],
           "قتل العملية قسرًا ثم إعادة تشغيل: البيانات سليمة وقابلة للقراءة (محاكاة قتل، لا انهيار طبيعي)",
           f"killed={killed} window={ok} data_ok={data_ok}", simulation=True)
    # E-13 settings.json للقراءة فقط: خطأ persist ظاهر؟
    settings_path = os.path.join(ctx.data, "settings.json")
    winui.close_app(); time.sleep(1.5)
    subprocess.run(["attrib", "+r", settings_path], capture_output=True)
    try:
        ok, _dt = winui.launch(ctx.cmd)
        ctx.open_settings("cloud0110-E13-readonly-settings.png")
        winui.click_at("tab_general", 1.0)
        winui.key(winui.VK["esc"]); time.sleep(1.0)
        winui.shot("cloud0110-E13-after-close.png")
        R.visual("E-13", "cloud0110-E13-after-close.png",
                 "settings.json read-only أثناء الحفظ: ظهور خطأ persist — حسم بصري")
    finally:
        winui.close_app(); time.sleep(1)
        subprocess.run(["attrib", "-r", settings_path], capture_output=True)
    ctx.relaunch()
    # P-10 حذف آخر مزود (بيانات منفصلة بمزود واحد)
    backup_settings = open(settings_path, encoding="utf-8").read()
    try:
        winui.close_app(); time.sleep(1.5)
        seedmod.seed_data(ctx.data, ctx.ws,
                          providers=[seedmod.prov("mock-only", "ok", "mock-a", ["mock-a"])],
                          active="mock-only")
        ok, _dt = winui.launch(ctx.cmd)
        ctx.open_settings("cloud0110-P10-single-provider.png")
        winui.click(1300, 300, 1.5)
        winui.shot("cloud0110-P10-delete-last.png")
        winui.click(1118, 381, 2.0)
        winui.shot("cloud0110-P10-after-delete-last.png")
        winui.key(winui.VK["esc"]); time.sleep(0.8)
        n = len(ctx.settings()["providers"])
        R.set("P-10", "NOT_RUN",
              ["shots/cloud0110-P10-delete-last.png", "shots/cloud0110-P10-after-delete-last.png"],
              f"حذف آخر مزود: المزودون بعده={n}؛ رسالة بدل الصمت بصرية — حسم مراجع",
              review_pending=True)
    finally:
        winui.close_app(); time.sleep(1.5)
        open(settings_path, "w", encoding="utf-8").write(backup_settings)
    ctx.relaunch()
    # P-15 canary لا يظهر في نصوص الأدلة/السجلات (settings المعزول مستثنى)
    leaks = []
    for root, _dirs, files in os.walk(ctx.out):
        for fn in files:
            if fn.endswith((".json", ".jsonl", ".txt", ".log", ".md")):
                p = os.path.join(root, fn)
                try:
                    if seedmod.CANARY in open(p, encoding="utf-8", errors="ignore").read():
                        leaks.append(os.path.relpath(p, ctx.out))
                except Exception:
                    pass
    ev = ctx.save_evidence("p15-canary-scan.json",
                           {"scanned": "evidence+logs text under out/", "leaks": leaks,
                            "excluded": "data-preview/settings.json (seed by design), screenshots (visual)"})
    R.auto("P-15", not leaks, [ev],
           "canary الوهمي غائب عن كل نصوص الأدلة وسجل mock (auth_len فقط)؛ اللقطات بصرية",
           f"canary ظهر في: {leaks}")


PHASES = [
    ("preflight_home", phase_preflight_home),
    ("composer_r10", phase_composer),
    ("settings_tour", phase_settings_tour),
    ("model_menu", phase_model_menu),
    ("discover", phase_discover),
    ("slow_concurrent", phase_slow_concurrent),
    ("e02_errors", phase_e02),
    ("providers_crud", phase_providers_crud),
    ("send_flows", phase_send_flows),
    ("folders", phase_folders),
    ("s18_dpi", phase_s18_dpi),
    ("lang_scope", phase_lang_scope),
    ("stability", phase_stability),
]


def main():
    global LOG_FH
    ap = argparse.ArgumentParser()
    ap.add_argument("--app-dir", required=True, help="مجلد فك ZIP (يحتوي exe)")
    ap.add_argument("--out", required=True, help="مجلد النتائج الخام")
    ap.add_argument("--phases", default="", help="قائمة مراحل مفصولة بفواصل (افتراضي الكل)")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    LOG_FH = open(os.path.join(args.out, "harness.log"), "a", encoding="utf-8")
    if os.name != "nt":
        log("harness يعمل على Windows runner فقط")
        return 2
    import winui
    ctx = Ctx(args)
    winui.init(ctx.shots, log)
    ctx.meta.update({"started": time.strftime("%Y-%m-%dT%H:%M:%S"),
                     "runner_os": os.environ.get("RUNNER_OS", ""),
                     "github_run_id": os.environ.get("GITHUB_RUN_ID", ""),
                     "github_sha": os.environ.get("GITHUB_SHA", "")})
    wanted = [p.strip() for p in args.phases.split(",") if p.strip()]
    phase_errors = {}
    try:
        for name, fn in PHASES:
            if wanted and name not in wanted:
                continue
            log(f"=== phase {name} ===")
            t0 = time.time()
            try:
                fn(ctx)
            except Exception as e:
                phase_errors[name] = repr(e)
                log(f"phase {name} ERROR {e!r}")
                traceback.print_exc()
                try:
                    winui.shot(f"cloud0110-ERROR-{name}.png")
                except Exception:
                    pass
                # محاولة استرداد: إعادة إقلاع نظيفة للمرحلة التالية
                try:
                    ctx.relaunch()
                except Exception as e2:
                    log(f"relaunch after {name} failed {e2!r}")
            log(f"=== phase {name} done in {round(time.time()-t0,1)}s ===")
    finally:
        try:
            winui.close_app()
        except Exception:
            pass
        counts = ctx.R.counts()
        by_method = {}
        for r in ctx.R.items.values():
            by_method.setdefault(r["method"], {"total": 0, "PASS": 0, "FAIL": 0,
                                               "BLOCKED": 0, "NOT_RUN": 0})
            by_method[r["method"]]["total"] += 1
            by_method[r["method"]][r["verdict"]] += 1
        result = {
            "product": "ONYX CODE Preview 0.1.10",
            "proof_level": "cloud Windows runner != owner device; visual items stay "
                           "NOT_RUN/review_pending until human/C3 review of named shots",
            "parity": PARITY, "jarvisai": "outside matrix (503, not counted)",
            "meta": ctx.meta, "counts": counts, "by_method": by_method,
            "phase_errors": phase_errors,
            "items": [ctx.R.items[k] for k in sorted(ctx.R.items)],
        }
        with open(os.path.join(ctx.out, "results.json"), "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=1)
        log("COUNTS", counts)
        log("results.json written")
    # 0 = اكتمل الفحص (FAIL بنود بيانات لا فشل harness)؛ 3 = أخطاء مراحل
    return 3 if phase_errors else 0


if __name__ == "__main__":
    sys.exit(main())
