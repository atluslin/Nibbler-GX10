#!/usr/bin/env python3
"""Check local API contracts. By default explicitly refuse to pass against FakeEngine."""
import argparse
import concurrent.futures
import http.client
import json
import os
import sys


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def call(path, data=None, *, code=200, chunked=False, auth=True):
    conn = http.client.HTTPConnection(os.getenv("GX10_SMOKE_HOST", "127.0.0.1"), int(os.getenv("PORT", "8085")), timeout=180)
    headers = {"Content-Type": "application/json"}
    if auth and os.getenv("NIBBLER_API_KEY"):
        headers["Authorization"] = "Bearer " + os.environ["NIBBLER_API_KEY"]
    raw = None if data is None else json.dumps(data, ensure_ascii=False).encode()
    try:
        if chunked:
            raw = [raw[i:i+7] for i in range(0, len(raw), 7)]
        conn.request("GET" if data is None else "POST", path, raw, headers, encode_chunked=chunked)
        r = conn.getresponse()
        body = r.read().decode()
        require(r.status == code, f"{path}: got HTTP {r.status}, expected {code}: {body[:500]}")
        if r.getheader("Content-Type", "").startswith("text/event-stream"):
            require(r.getheader("Transfer-Encoding") == "chunked", "missing HTTP stream framing")
            return body
        return json.loads(body)
    finally:
        conn.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--expect", choices=["fake","cuda"], default="cuda")
    ap.add_argument("--extended", action="store_true")
    args = ap.parse_args()
    h = call("/health")
    require(h.get("status") == "ok" and h.get("engine") == args.expect,
            f"wrong backend: expected {args.expect}, got {h.get('engine')!r}")
    model = call("/v1/models")["data"][0]["id"]
    require(model == h["model"], "inconsistent model ID")
    print(f"Backend={args.expect} version={h['version']} model={model} context={h['max_context']}")
    prompt = [{"role":"user", "content":"请用一句中文介绍你自己。"}]
    req = dict(model=model, messages=prompt, max_tokens=32, temperature=0)
    def chat(chunked=False):
        r = call("/v1/chat/completions", req, chunked=chunked)
        message = r["choices"][0]["message"]
        require(r["usage"]["completion_tokens"]>0 and
                (message.get("content") or message.get("reasoning_content")), "missing generated text")
        return message
    print(chat())
    body = call("/v1/chat/completions", dict(req,stream=True))
    parts = [line[6:] for line in body.splitlines() if line.startswith("data: ")]
    require(len(parts)>1 and parts[-1]=="[DONE]", "incomplete SSE stream")
    frames = [json.loads(item) for item in parts[:-1]]
    require(any(f.get("choices") and f["choices"][0].get("finish_reason") for f in frames),
            "missing final SSE reason")
    print("PASS chat and SSE")
    if args.extended:
        if h["api_key"]:
            call("/v1/models", code=401, auth=False)
        call("/v1/chat/completions", {"model":model,"messages":[]}, code=400)
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            list(pool.map(chat,[True,False]))
        r=call("/v1/responses",dict(model=model,input="你好",max_output_tokens=32))
        require(r.get("object")=="response" and r.get("output"), "Responses API")
        r=call("/v1/messages",dict(model=model,messages=prompt,max_tokens=32))
        require(r.get("type")=="message" and r.get("content"), "Messages API")
        print("PASS invalid input, parallel requests, chunked input, Responses, Messages")
    if args.expect == "fake":
        print("TEST MODE ONLY. GPU execution and model output have NOT been tested.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, http.client.HTTPException, RuntimeError, LookupError, ValueError) as error:
        sys.exit(f"API check failed: {error}")
