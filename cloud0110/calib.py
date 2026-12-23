# calib.py — معايرة إحداثيات قصيرة على runner: لقطة بعد كل نقرة مرشحة.
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import seed as seedmod
import winui

app_dir = sys.argv[1]
out = sys.argv[2]
os.makedirs(os.path.join(out, "shots"), exist_ok=True)
winui.init(os.path.join(out, "shots"))
data = os.path.join(app_dir, "data-preview")
ws = os.path.join(out, "ws-calib")
os.makedirs(ws, exist_ok=True)
seedmod.seed_data(data, ws)
cmd = os.path.join(app_dir, "ONYX-CODE-Preview.cmd")
ok, dt = winui.launch(cmd)
print("launch", ok, dt, "rect", winui.window_rect(), "screen", winui.screen_size(), flush=True)
winui.shot("calib-00-home.png")
# مرشحات Settings الفعلية من لقطة 1920x1080 (بلا قياس)
for name, x, y in [("settings-60-1000", 60, 1000), ("settings-30-1000", 30, 1000)]:
    winui.click(x, y, 1.6, scaled=False)
    winui.shot(f"calib-{name}.png")
    winui.key(winui.VK["esc"]); time.sleep(0.8)
# Composer: نقر ثم لصق عربي
winui.click(900, 865, 0.8, scaled=False)
winui.paste_text("معايرة عربية ONYX 123 نهاية")
winui.shot("calib-composer-paste.png")
winui.ctrl(winui.VK["a"]); time.sleep(0.4)
winui.set_clipboard("SENTINEL-CALIB"); time.sleep(0.3)
winui.ctrl(winui.VK["c"]); time.sleep(0.8)
print("clipboard_after_copy_all", repr(winui.clipboard_text()), flush=True)
winui.shot("calib-composer-selected.png")
# شريحة النموذج
winui.key(winui.VK["esc"]); time.sleep(0.5)
winui.click(1400, 900, 1.6, scaled=False)
winui.shot("calib-model-chip.png")
winui.key(winui.VK["esc"]); time.sleep(0.5)
# Settings مرة أخرى ثم تبويبات إن فتحت (إحداثيات مرجعية قديمة للقياس البصري)
winui.click(60, 1000, 1.6, scaled=False)
winui.shot("calib-settings-again.png")
winui.close_app()
print("calib done", flush=True)
