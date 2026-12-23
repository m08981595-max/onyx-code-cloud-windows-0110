# mock_server.py — مزود OpenAI-compatible محلي للفحص المعزول على الـrunner.
# مكيّف من preview019-work/mock019.py + إضافات cloud0110:
#   /many185/  185 نموذجًا (M-07/M-14/E-10 بلا مفتاح حقيقي)
#   /gone/     النموذج mock-gone-model يرد 404 model_not_found عند الإرسال (E-06 محاكاة)
#   /flaky/    أول Discover ينجح ثم 500 (E-04 قائمة قديمة موسومة)
# مفاتيح وهمية فقط؛ سجل الطلبات لا يكتب قيمة Authorization أبدًا (P-15).
import json, os, socket, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

_state = {"changing_calls": 0, "flaky_calls": 0}
_lock = threading.Lock()
_log_path = None
_requests = []  # في الذاكرة لاستعلامات harness (بلا قيم مفاتيح)


def reset_state():
    with _lock:
        _state["changing_calls"] = 0
        _state["flaky_calls"] = 0
        _requests.clear()


def requests_snapshot():
    with _lock:
        return list(_requests)


def _log_req(method, path, model=None, auth=""):
    rec = {"ts": time.strftime("%H:%M:%S"), "method": method, "path": path,
           "model": model, "auth_present": bool(auth), "auth_len": len(auth)}
    with _lock:
        _requests.append(rec)
        if _log_path:
            os.makedirs(os.path.dirname(_log_path), exist_ok=True)
            with open(_log_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    print("REQ", method, path, model, flush=True)


MD_AR = ("# عنوان عربي R-14\n\nفقرة مختلطة: نص عربي مع English و123 ورابط "
         "[مثال](https://example.com/path) في المنتصف.\n\n"
         "| العمود الأول | Column B | العدد |\n|---|---|---:|\n"
         "| قيمة عربية | value | 42 |\n| صف ثانٍ | second | 7 |\n\n"
         "## عنوان فرعي\n- بند عربي أول\n- بند ثانٍ مع `code-123`\n")
OK_MODELS = ["mock-a", "mock-b", "mock-c", "mock-slow-a", "mock-slow-b",
             "mock-md-ar", "mock-long-" + "x" * 80, "mock-unicode-نموذج"]


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send_json(self, code, obj, extra=None):
        b = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(b)))
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        auth = self.headers.get("Authorization", "")
        _log_req("GET", self.path, auth=auth)
        p = self.path
        if "/__reset" in p:
            reset_state()
            return self.send_json(200, {"reset": True})
        if "/hang/" in p:
            time.sleep(120)  # E-02: يتجاوز مهلة العميل
        if "/drop/" in p:
            try:
                self.connection.shutdown(socket.SHUT_RDWR)
            except Exception:
                pass
            self.connection.close()
            return
        if "/slow/" in p:
            time.sleep(10)  # E-11/E-12/ST-07/M-28
        if "/zero/" in p:
            return self.send_json(200, {"data": []})  # E-03
        if "/badjson/" in p:
            b = b"not-json{{{"
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)
            return
        if "/err429/" in p:
            return self.send_json(429, {"error": {"message": "rate limited, retry after 7 seconds"}},
                                  {"Retry-After": "7"})  # E-07
        if "wrong-key" in auth:
            return self.send_json(401, {"error": {"message": "invalid api key"}})  # E-01
        if "/changing/" in p:  # M-26: 5 ثم 7 بأسماء مختلفة كليًا
            with _lock:
                _state["changing_calls"] += 1
                n = _state["changing_calls"]
            ids = [f"m26-a{i}" for i in range(1, 6)] if n == 1 else [f"m26-b{i}" for i in range(1, 8)]
            return self.send_json(200, {"data": [{"id": m} for m in ids]})
        if "/flaky/" in p:  # E-04: نجاح أول ثم فشل
            with _lock:
                _state["flaky_calls"] += 1
                n = _state["flaky_calls"]
            if n == 1:
                return self.send_json(200, {"data": [{"id": "flaky-a"}, {"id": "flaky-b"}]})
            return self.send_json(500, {"error": {"message": "flaky provider exploded"}})
        if "/many185/" in p:
            return self.send_json(200, {"data": [{"id": f"mock-many-{i:03d}"} for i in range(185)]})
        if "/many500/" in p:
            return self.send_json(200, {"data": [{"id": f"mock-many-{i:03d}"} for i in range(500)]})
        if "/gone/" in p:  # E-06: النموذج ظاهر في Discover ثم محذوف عند الإرسال
            return self.send_json(200, {"data": [{"id": "mock-gone-model"}, {"id": "mock-a"}]})
        if "/mdar/" in p:
            return self.send_json(200, {"data": [{"id": "mock-md-ar"}]})
        return self.send_json(200, {"data": [{"id": m} for m in OK_MODELS]})

    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(n)
        try:
            req = json.loads(body or b"{}")
        except Exception:
            req = {}
        model = req.get("model", "mock-a")
        _log_req("POST", self.path, model=model, auth=self.headers.get("Authorization", ""))
        if "/hang/" in self.path:
            time.sleep(120)
        if "/drop/" in self.path:
            try:
                self.connection.shutdown(socket.SHUT_RDWR)
            except Exception:
                pass
            self.connection.close()
            return
        if model == "mock-gone-model" or "/gone/" in self.path and model != "mock-a":
            return self.send_json(404, {"error": {"message":
                "model 'mock-gone-model' not found: it was removed by the provider",
                "code": "model_not_found"}})  # E-06 محاكاة موسومة
        if model == "mock-md-ar" or "/mdar/" in self.path:
            content, delay = MD_AR, 0
        elif model in ("mock-slow-a", "mock-slow-b"):
            tag = "A" if model.endswith("-a") else "B"
            content, delay = f"MOCK-SLOW-{tag} reply-for-{model} ST11-{tag}", 6
        else:
            content, delay = "MOCK-OK " + model, 0
        if req.get("stream"):
            def chunk(delta, finish=None, usage=None):
                c = {"id": "chatcmpl-mock", "object": "chat.completion.chunk", "model": model,
                     "choices": [{"index": 0, "delta": delta, "finish_reason": finish}]}
                if usage:
                    c["usage"] = usage
                return "data: " + json.dumps(c, ensure_ascii=False) + "\n\n"
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Transfer-Encoding", "chunked")
            self.end_headers()

            def write(s):
                b = s.encode("utf-8")
                self.wfile.write(f"{len(b):X}\r\n".encode() + b + b"\r\n")
                self.wfile.flush()
            write(chunk({"role": "assistant", "content": content[:20]}))
            if delay:
                time.sleep(delay)
            write(chunk({"content": content[20:]}))
            write(chunk({}, "stop", {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}))
            write("data: [DONE]\n\n")
            self.wfile.write(b"0\r\n\r\n")
            return
        if delay:
            time.sleep(delay)
        return self.send_json(200, {"id": "chatcmpl-mock", "object": "chat.completion",
            "model": model,
            "choices": [{"index": 0, "message": {"role": "assistant", "content": content},
                         "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}})


def start(port=18718, log_path=None):
    global _log_path
    _log_path = log_path
    srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    print(f"mock listening 127.0.0.1:{port} log={log_path}", flush=True)
    return srv
