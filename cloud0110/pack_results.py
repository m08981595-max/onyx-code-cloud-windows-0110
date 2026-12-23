# pack_results.py — حزم نتائج harness للـcommit على فرع cloud-results-0110:
# results.json + harness.log + evidence نصية + لقطات مضغوطة (JPEG مصغّرة) base64.
# يمسح canary/مفاتيح وهمية من النصوص قبل الحزم. يعمل على الـrunner وأي نظام.
import argparse, base64, hashlib, io, json, os, re, shutil, sys

REDACT = [r"CANARY-DUMMY-CLOUD0110-DO-NOT-LEAK", r"test-key-cloud0110",
          r"wrong-key-cloud0110"]


def redact(text):
    for pat in REDACT:
        text = re.sub(pat, "<redacted-dummy>", text)
    return text


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True, help="مجلد نتائج harness الخام")
    ap.add_argument("--dst", required=True, help="مجلد الحزمة للـcommit")
    ap.add_argument("--max-width", type=int, default=1280)
    ap.add_argument("--jpeg-quality", type=int, default=68)
    args = ap.parse_args()
    src, dst = os.path.abspath(args.src), os.path.abspath(args.dst)
    if os.path.exists(dst):
        shutil.rmtree(dst)
    os.makedirs(os.path.join(dst, "shots-b64"))
    os.makedirs(os.path.join(dst, "evidence"))
    manifest = {"files": [], "shots": []}
    # نصوص
    for name in ("results.json", "harness.log"):
        p = os.path.join(src, name)
        if os.path.exists(p):
            text = redact(open(p, encoding="utf-8", errors="ignore").read())
            open(os.path.join(dst, name), "w", encoding="utf-8").write(text)
            manifest["files"].append(name)
    ev_src = os.path.join(src, "evidence")
    if os.path.isdir(ev_src):
        for fn in sorted(os.listdir(ev_src)):
            p = os.path.join(ev_src, fn)
            if os.path.isfile(p) and fn.rsplit(".", 1)[-1] in ("json", "jsonl", "txt", "log", "md"):
                text = redact(open(p, encoding="utf-8", errors="ignore").read())
                open(os.path.join(dst, "evidence", fn), "w", encoding="utf-8").write(text)
                manifest["files"].append(f"evidence/{fn}")
    # لقطات: تصغير + JPEG + base64
    try:
        from PIL import Image
    except ImportError:
        Image = None
    shots_src = os.path.join(src, "shots")
    total = 0
    if os.path.isdir(shots_src):
        for fn in sorted(os.listdir(shots_src)):
            if not fn.lower().endswith(".png"):
                continue
            p = os.path.join(shots_src, fn)
            try:
                if Image:
                    img = Image.open(p).convert("RGB")
                    if img.width > args.max_width:
                        img = img.resize((args.max_width,
                                          int(img.height * args.max_width / img.width)))
                    buf = io.BytesIO()
                    img.save(buf, "JPEG", quality=args.jpeg_quality)
                    data = buf.getvalue()
                    out_name = fn[:-4] + ".jpg.b64"
                else:  # بلا Pillow: PNG كما هي base64
                    data = open(p, "rb").read()
                    out_name = fn + ".b64"
            except Exception as e:
                print(f"pack shot failed {fn}: {e!r}", file=sys.stderr)
                continue
            b64 = base64.b64encode(data).decode("ascii")
            # أسطر 100 حرف لسهولة diff/مراجعة
            wrapped = "\n".join(b64[i:i + 100] for i in range(0, len(b64), 100)) + "\n"
            open(os.path.join(dst, "shots-b64", out_name), "w").write(wrapped)
            manifest["shots"].append({
                "shot": fn, "packed": f"shots-b64/{out_name}",
                "jpeg_bytes": len(data), "b64_bytes": len(wrapped),
                "sha256_jpeg": hashlib.sha256(data).hexdigest()})
            total += len(wrapped)
    manifest["shots_total_b64_bytes"] = total
    # ملخص عدّ من results.json
    rp = os.path.join(dst, "results.json")
    if os.path.exists(rp):
        try:
            r = json.load(open(rp, encoding="utf-8"))
            manifest["counts"] = r.get("counts")
            manifest["exe_sha256"] = (r.get("meta") or {}).get("exe_sha256")
        except Exception as e:
            manifest["counts_error"] = repr(e)
    json.dump(manifest, open(os.path.join(dst, "manifest.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print(f"packed {len(manifest['shots'])} shots, {total} b64 bytes, "
          f"counts={manifest.get('counts')}")
    return 0 if os.path.exists(rp) else 2


if __name__ == "__main__":
    sys.exit(main())
