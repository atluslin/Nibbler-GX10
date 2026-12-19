#!/usr/bin/env python3
# spark-check.py - the first-run check for a DGX Spark: asks a running Nibbler for text, a
# picture, a long read and four answers at once, and prints a report to paste back. Python's standard library only.
#   python3 -I spark-check.py [--port 8085] [--api-key KEY] [--out report.json] [--quick]
import os, ipaddress, tempfile, pathlib, subprocess
import argparse, base64, json, random, struct, sys, threading, time, urllib.error, urllib.request, zlib

ap = argparse.ArgumentParser(description="Checks a running Nibbler server and prints a report.")
ap.add_argument("--port", type=int, default=int(os.getenv("PORT","8085")))
ap.add_argument("--api-key", default=os.getenv("NIBBLER_API_KEY",""))
ap.add_argument("--out", default="spark-check.json", help="the full report as JSON (default spark-check.json)")
ap.add_argument("--quick", action="store_true", help="skip the 32K read and the four-at-once test")
args = ap.parse_args()
os.umask(0o077)
host=str(ipaddress.IPv4Address(os.getenv("GX10_SMOKE_HOST","127.0.0.1")))
base = "http://%s:%d" % (host,args.port)
class LocalOnly(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args): return None
opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),LocalOnly())
skipped=[]
def skip(what,reason):
    skipped.append(what)
    print("SKIP",what,reason,flush=True)
def device():
    try:
        return subprocess.check_output(["nvidia-smi","--query-gpu=name,driver_version,clocks.sm,clocks.mem,temperature.gpu,power.draw","--format=csv,noheader"],text=True,stderr=subprocess.DEVNULL,timeout=5).strip()
    except (OSError,subprocess.SubprocessError): return None

report = {"checks": []}
failed = 0


def http(method, path, body=None, timeout=600):
    req = urllib.request.Request(base + path, method=method, data=None if body is None else json.dumps(body).encode())
    req.add_header("Content-Type", "application/json")
    if args.api_key:
        req.add_header("Authorization", "Bearer " + args.api_key)
    try:
        with opener.open(req, timeout=timeout) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def check(name, ok, detail):
    global failed
    failed += 0 if ok else 1
    report["checks"].append({"check": name, "ok": ok, "detail": detail})
    print("%-6s %-22s %s" % ("ok" if ok else "FAIL", name, detail), flush=True)


def chat(content, max_tokens, think=False):
    # Streams like a client, so the server's own timings arrive (the figures the README's speeds are made of)
    body = {"messages": [{"role": "user", "content": content}], "max_tokens": max_tokens, "seed": 42,
            "temperature": 0, "cache_prompt": False, "stream": True, "timings_per_token": True,
            "stream_options": {"include_usage": True}, "chat_template_kwargs": {"enable_thinking": think}}
    req = urllib.request.Request(base + "/v1/chat/completions", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    if args.api_key:
        req.add_header("Authorization", "Bearer " + args.api_key)
    timings, usage, text = {}, {}, []
    with opener.open(req, timeout=900) as r:
        for line in r:
            line = line.strip()
            if not line.startswith(b"data:") or line == b"data: [DONE]":
                continue
            d = json.loads(line[5:])
            if d.get("timings"):
                timings = d["timings"]
            if d.get("usage"):
                usage = d["usage"]
            for c in d.get("choices") or []:
                text.append((c.get("delta") or {}).get("content") or "")
    return timings, usage, "".join(text)


def png_shapes():
    # 640 x 400, white, a red circle on the left and a blue square on the right (tests/server/vision_real.py's picture)
    w, h = 640, 400
    rows = bytearray()
    for y in range(h):
        rows.append(0)
        for x in range(w):
            if (x - 160) ** 2 + (y - 200) ** 2 <= 100 ** 2:
                rows += b"\xdc\x14\x14"
            elif 380 <= x <= 580 and 100 <= y <= 300:
                rows += b"\x14\x28\xdc"
            else:
                rows += b"\xff\xff\xff"

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) +
            chunk(b"IDAT", zlib.compress(bytes(rows), 6)) + chunk(b"IEND", b""))


def code_text(tokens):
    # Made-up C-like source, about 3 characters a token (measured), different every line so nothing is trivially repeated
    rnd = random.Random(7)
    names = ["count", "buffer", "index", "offset", "length", "value", "result", "entry", "table", "node", "state"]
    out, chars = [], 0
    n = 0
    while chars < tokens * 3:
        a, b, c = rnd.choice(names), rnd.choice(names), rnd.choice(names)
        line = "static int %s_%d(int %s, int %s) { return %s * %d + %s; }\n" % (a, n, b, c, b, rnd.randint(2, 999), c)
        out.append(line)
        chars += len(line)
        n += 1
    return "".join(out)


# ---- The server ---------------------------------------------------------------------------------------------------
try:
    status, healthdata = http("GET", "/health", timeout=10)
except OSError as e:
    print("No server on port %d (%s). Start it first: nibbler-gx10 start" % (args.port, e))
    sys.exit(1)
h=json.loads(healthdata)
if h.get('engine')!='cuda' or not h.get('loaded'):
    sys.exit("需要就绪的 CUDA 服务，拒绝使用模拟后端测速")
report.update(health=h,skipped=skipped,mode='quick' if args.quick else 'full',timestamp=time.time(),gpu_before=device(),preset=os.getenv('GX10_PRESET','unknown'))
check("health", status == 200, "HTTP %d" % status)
status, payload = http("GET", "/props")
props = json.loads(payload) if status == 200 else {}
report["props"] = {k: props.get(k) for k in ("build_info", "modalities", "default_generation_settings") if k in props}
report["props"]["nibbler"] = props.get("nibbler")
check("props", status == 200 and bool(props.get("modalities")),
      "build %s, modalities %s" % (props.get("build_info"), props.get("modalities")))

if status!=200: sys.exit("无法获取 props，请检查 API Key")
status, slots = http("GET","/slots")
report['slots']=len(json.loads(slots)) if status==200 else 0
# ---- Writing: the README's first speed test, C++ new code -----------------------------------------------------------
t, u, text = chat("Write a header-only C++20 class template: a thread-safe LRU cache whose entries also expire after "
                  "a TTL. Include brief comments, then a short example of its use.", 1024)
ok = t.get("predicted_n", 0) > 100 and "class" in text
acc = (t.get("draft_n_accepted") or 0) / t["draft_n"] if t.get("draft_n") else None
report["write"] = {"tokens": t.get("predicted_n"), "tok_s": t.get("predicted_per_second"), "draft_accept": acc}
check("write C++ (1024)", ok, "%s tokens, %.1f tok/s, drafts taken %s" % (
    t.get("predicted_n"), t.get("predicted_per_second") or 0, "-" if acc is None else "%.0f %%" % (acc * 100)))

# Fixed Chinese prose sample, kept separate from code or aggregate throughput.
t,u,text=chat("请用中文写一篇约六百字的原创短篇故事，讲述一位钟表匠在冬至这天接到的最后一笔订单。直接写正文。",1024)
acc=(t.get("draft_n_accepted") or 0)/t["draft_n"] if t.get("draft_n") else None
report["prose_zh"]={"tokens":t.get("predicted_n"),"tok_s":t.get("predicted_per_second"),"draft_accept":acc}
check("Chinese prose",bool(text) and t.get("predicted_n",0)>50,"%.1f tok/s, drafts taken %s" % (t.get("predicted_per_second") or 0,"-" if acc is None else "%.0f %%" % (acc*100)))
# ---- Thinking, then an answer -----------------------------------------------------------------------------------------
t, u, text = chat("How many prime numbers are there between 1 and 50? Answer with the number only.", 2048, think=True)
report["think"] = {"tokens": t.get("predicted_n"), "tok_s": t.get("predicted_per_second"), "answer": text.strip()[-40:]}
check("think then answer", "15" in text, "%s tokens, %.1f tok/s, answer %r" % (
    t.get("predicted_n"), t.get("predicted_per_second") or 0, text.strip()[-40:]))

# ---- A picture ------------------------------------------------------------------------------------------------------
if h.get("images"):
    url = "data:image/png;base64," + base64.b64encode(png_shapes()).decode()
    t, u, text = chat([{"type": "image_url", "image_url": {"url": url}},
                       {"type": "text", "text": "Describe the shapes in this picture: their colours and which is on the left."}],
                      120)
    low = text.lower()
    named = all(w in low for w in ("red", "blue", "circle")) and ("square" in low or "rectangle" in low)
    report["picture"] = {"prompt_tokens": u.get("prompt_tokens"), "prompt_ms": t.get("prompt_ms"), "answer": text}
    check("picture", named, "%s prompt tokens in %.0f ms: %s" % (u.get("prompt_tokens"), t.get("prompt_ms") or 0,
                                                                text.replace("\n", " ")[:100]))

else: skip("picture","vision disabled")
# ---- Reading: 4K and 32K tokens -------------------------------------------------------------------------------------
for k in ([4] if args.quick else [4, 32]):
    if h.get("max_context",0)<(49152 if k==32 else 6144):
        skip("read_%dk"%k,"context too small")
        continue
    t, u, text = chat(code_text(k * 1024) + "\n\nSay OK.", 4)
    report["read_%dk" % k] = {"prompt_tokens": u.get("prompt_tokens"), "tok_s": t.get("prompt_per_second")}
    check("read %dK" % k, (u.get("prompt_tokens") or 0) > k * 900, "%s tokens, %.0f tok/s" % (
        u.get("prompt_tokens"), t.get("prompt_per_second") or 0))

# ---- Four at once ---------------------------------------------------------------------------------------------------
if not args.quick and report["slots"]<4:
    skip("four_at_once","need >=4 slots")
elif not args.quick:
    results = [None] * 4

    def one(i):
        try:
            results[i] = chat("Write a C# 12 class: a thread-safe LRU cache whose entries also expire after a TTL. "
                              "Variant %d." % i, 768)
        except Exception as e:   # noqa: BLE001 - reported below
            results[i] = e
    t0 = time.perf_counter()
    threads = [threading.Thread(target=one, args=(i,)) for i in range(4)]
    for th in threads:
        th.start()
    for th in threads:
        th.join()
    wall = time.perf_counter() - t0
    good = [r for r in results if isinstance(r, tuple)]
    tokens = sum(r[0].get("predicted_n", 0) for r in good)
    report["four_at_once"] = {"tokens": tokens, "seconds": wall, "tok_s": tokens / wall if wall else 0}
    check("four at once", len(good) == 4, "%d answers, %d tokens in %.1f s: %.0f tok/s together" % (
        len(good), tokens, wall, tokens / wall if wall else 0))

# ---- The server's own memory view -----------------------------------------------------------------------------------
status, payload = http("GET", "/metrics")
if status == 200:
    try:
        m = json.loads(payload)
        report["metrics_memory"] = m.get("memory") or m.get("engine", {}).get("memory")
    except ValueError:
        pass

report['gpu_after']=device()
report["failed"] = failed
out=pathlib.Path(args.out)
with tempfile.NamedTemporaryFile(mode='w',dir=out.parent,encoding='utf-8',delete=False) as f:
    json.dump(report, f, indent=1)
os.replace(f.name,out)
print("\n%s: %d check(s) failed. The full report is in %s." % ("PASSED" if failed == 0 else "FAILED", failed, args.out))
sys.exit(1 if failed else 0)
