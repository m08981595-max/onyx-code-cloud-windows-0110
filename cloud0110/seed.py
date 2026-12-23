# seed.py — بيانات معزولة مزروعة لفحص cloud0110 (من نمط setup_isolated019.py).
# settings.json + sessions/*.jsonl + index.json بصيغة crates/core/src/store.rs.
# مفاتيح وهمية فقط (canary مميز لـP-15). لا بيانات حقيقية أبدًا.
import json, os, time

MOCK = "http://127.0.0.1:18718"
CANARY = "CANARY-DUMMY-CLOUD0110-DO-NOT-LEAK"


def prov(pid, path, model, models, key="test-key-cloud0110", base=None):
    return {"id": pid, "name": pid, "base_url": base or f"{MOCK}/{path}/v1",
            "api_key": key, "model": model, "models": models}


def default_providers():
    return [
        prov("mock-ok", "ok", "mock-a",
             ["mock-a", "mock-b", "mock-c", "mock-slow-a", "mock-slow-b", "mock-md-ar"]),
        prov("mock-many185", "many185", "mock-many-000", []),          # M-07/M-14/E-10
        prov("mock-changing", "changing", "m26-old", ["m26-old"]),     # M-26
        prov("mock-flaky", "flaky", "flaky-a", []),                    # E-04
        prov("mock-gone", "gone", "mock-gone-model",
             ["mock-gone-model", "mock-a"]),                           # E-06 محاكاة
        prov("mock-slow", "slow", "mock-s", []),                       # E-11/E-12/ST-07/M-28
        prov("mock-zero", "zero", "mock-z", ["mock-z-old"]),           # E-03
        prov("mock-badjson", "badjson", "mock-j", []),                 # E-05
        prov("mock-429", "err429", "mock-r", []),                      # E-07
        prov("mock-wrongkey", "ok", "mock-a", [], key="wrong-key-cloud0110"),  # E-01
        prov("mock-hang", "hang", "mock-h", []),                       # E-02
        prov("mock-drop", "drop", "mock-d", []),                       # E-02
        prov("mock-closed", "ok", "mock-x", [],
             base="http://127.0.0.1:18799/ok/v1"),                     # E-02 منفذ مغلق
        prov("mock-e08", "ok", "mock-a", [],
             base=f"{MOCK}/ok/v1/chat/completions"),                   # E-08 مسار زائد
        prov("mock-canary", "ok", "mock-a", [], key=CANARY),           # P-15
        prov("mock-throwaway", "ok", "mock-a", ["mock-a"]),            # CRUD تدميري P-*
    ]


AR_LONG = ("هذا أول سطر في رد المساعد العربي الطويل لفحص R-05 ويجب ألا يُقص عند فاصل التبويبات.\n\n"
           "فقرة عربية مختلطة مع ONYX 123 وكلمة English ومسار C:\\Users\\test\\file.txt داخل النص.\n\n"
           "- بند عربي أول\n- بند ثانٍ مع `code-123`\n\n"
           + "\n\n".join(f"فقرة عربية رقم {i}: نص طويل يلتف على أسطر متعددة دون قص أو خروج عن الفقاعة "
                         f"مع أرقام {i}00 وكلمات English مختلطة للتحقق من الترتيب المنطقي." for i in range(1, 9)))
MD_AR = ("# عنوان عربي R-14\n\nفقرة مختلطة: نص عربي مع English و123 ورابط "
         "[مثال](https://example.com/path) في المنتصف.\n\n"
         "| العمود الأول | Column B | العدد |\n|---|---|---:|\n"
         "| قيمة عربية | value | 42 |\n| صف ثانٍ | second | 7 |\n")


def _msg(mid, role, content, ts):
    return {"id": mid, "role": role, "content": content, "created_at": ts}


def write_session(data_dir, sid, title, workspace, model, messages):
    sdir = os.path.join(data_dir, "sessions")
    os.makedirs(sdir, exist_ok=True)
    now = int(time.time() * 1000)
    header = {"id": sid, "title": title, "workspace": workspace,
              "created_at": now - 3600_000, "updated_at": now, "model": model}
    with open(os.path.join(sdir, f"{sid}.jsonl"), "w", encoding="utf-8") as f:
        f.write(json.dumps(header, ensure_ascii=False) + "\n")
        for m in messages:
            f.write(json.dumps(m, ensure_ascii=False) + "\n")
    return {"id": sid, "title": title, "workspace": workspace, "model": model,
            "message_count": len(messages), "created_at": header["created_at"],
            "updated_at": now,
            "preview": (messages[-1]["content"][:120] if messages else "")}


def seed_data(data_dir, workspace, providers=None, language="en", active="mock-ok",
              last_session="sess-ar"):
    """يكتب settings + 3 جلسات (عربي/إنجليزي/مختلط) ويُرجع ملخصًا بلا مفاتيح."""
    os.makedirs(data_dir, exist_ok=True)
    now = int(time.time() * 1000)
    summaries = [
        write_session(data_dir, "sess-ar", "اهلا", workspace, "mock-a", [
            _msg("m-ar-1", "user", "اهلا، اختبار عربي ONYX 123", now - 3000),
            _msg("m-ar-2", "assistant", AR_LONG, now - 2000),
            _msg("m-ar-3", "assistant", MD_AR, now - 1000),
        ]),
        write_session(data_dir, "sess-en", "English session", workspace, "mock-b", [
            _msg("m-en-1", "user", "Hello, English check 123", now - 3000),
            _msg("m-en-2", "assistant",
                 "First line of the English assistant reply for R-05 must not be clipped.\n\n"
                 + "\n\n".join(f"Paragraph {i}: long English text that wraps inside the bubble "
                               f"without clipping, with numbers {i}00." for i in range(1, 9)),
                 now - 2000),
        ]),
        write_session(data_dir, "sess-mixed", "جلسة مختلطة mixed", workspace, "mock-c", [
            _msg("m-mx-1", "user", "سؤال مختلط about ONYX 123 والترتيب", now - 2000),
            _msg("m-mx-2", "assistant", "جواب مختلط: الترتيب المنطقي logical order مع 456.", now - 1000),
        ]),
    ]
    with open(os.path.join(data_dir, "sessions", "index.json"), "w", encoding="utf-8") as f:
        json.dump(summaries, f, ensure_ascii=False, indent=1)
    settings = {
        "providers": providers if providers is not None else default_providers(),
        "active_provider": active, "theme": "dark", "language": language,
        "permission_mode": "danger-full-access", "max_steps": 50,
        "send_on_enter": True, "last_session_id": f"ui-{last_session}",
        "last_workspace": workspace,
    }
    with open(os.path.join(data_dir, "settings.json"), "w", encoding="utf-8") as f:
        json.dump(settings, f, ensure_ascii=False, indent=1)
    # Preview Notice acknowledged (as after a real first-run Continue click);
    # otherwise its modal blocks every harness interaction on each launch.
    with open(os.path.join(data_dir, "preview-notice-ack"), "w", encoding="utf-8") as f:
        f.write("1")
    return {"providers": [p["name"] for p in settings["providers"]],
            "sessions": [s["id"] for s in summaries], "workspace": workspace}


def seed_picker_tree(root):
    """شجرة منتقي F-13..F-17: alpha/inner + beta مخفية بسمة + dotfile + مجلد ضخم."""
    import subprocess
    for d in ["alpha", os.path.join("alpha", "inner"), "beta", ".hidden-dot"]:
        os.makedirs(os.path.join(root, d), exist_ok=True)
    subprocess.run(["attrib", "+h", os.path.join(root, "beta")], capture_output=True)
    huge = root + "-huge"
    os.makedirs(huge, exist_ok=True)
    if len(os.listdir(huge)) < 1500:
        for i in range(1500):
            os.makedirs(os.path.join(huge, f"sub-{i:04d}"), exist_ok=True)
    return root, huge
