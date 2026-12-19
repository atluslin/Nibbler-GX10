#!/usr/bin/env python3
"""ARM64 command line and API contract checks; requires only the two tokenizer files."""
import base64
import http.client
import json
import os
from pathlib import Path
import socket
import struct
import subprocess
import sys
import time
import zlib

root = Path(__file__).resolve().parents[1]
bin_dir = Path(os.getenv("PREFIX", Path.home()/".local/nibbler-gx10"))/"bin"
port = int(os.getenv("PORT", "18085"))
env = dict(os.environ)
env.pop("NIBBLER_API_KEY", None)


def check(condition, message):
    if not condition:
        raise RuntimeError(message)


def invalid(program, *arguments):
    result = subprocess.run([bin_dir/program, *arguments], env=env, timeout=5, capture_output=True)
    check(result.returncode == 2, f"Invalid arguments not rejected: {arguments}, code {result.returncode}")


def chunk(key, data):
    return struct.pack(">I", len(data))+key+data+struct.pack(">I", zlib.crc32(key+data))


def inline_png():
    data = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB",256,256,8,2,0,0,0))
    data += chunk(b"IDAT",zlib.compress((b"\0"+b"\x44\x22\x55"*256)*256))+chunk(b"IEND",b"")
    return "data:image/png;base64,"+base64.b64encode(data).decode()


def check_vision():
    args=[bin_dir/"nibbler","--models",os.getenv("MODELS",root/"models"),
          "--fake","--vision","--port",str(port)]
    proc=subprocess.Popen(args,stdout=subprocess.PIPE,env=env)
    try:
        for _ in range(120):
            check(proc.poll() is None, "test server exited during startup")
            try:
                c=http.client.HTTPConnection("127.0.0.1",port,timeout=3)
                c.request("GET","/health")
                h=json.loads(c.getresponse().read())
                c.close()
                break
            except ConnectionRefusedError:
                time.sleep(.1)
        else:
            raise RuntimeError("test server timeout")
        check(h.get("engine")=="fake" and h["images"] and not h["image_fetch"],"unexpected image service state")
        test=subprocess.run([sys.executable,root/"gx10/smoke.py"],env=env,capture_output=True,timeout=10)
        check(test.returncode and b"wrong backend" in test.stderr,"fake service passed as CUDA")
        for uri,expected in [(inline_png(),200),("https://example.invalid/image.png",400)]:
            c=http.client.HTTPConnection("127.0.0.1",port,timeout=25)
            parts=[dict(type="text",text="color?"),dict(type="image_url",image_url=dict(url=uri))]
            req=dict(model=h["model"],messages=[dict(role="user",content=parts)],max_tokens=8)
            c.request("POST","/v1/chat/completions",json.dumps(req),{"Content-Type":"application/json"})
            r=c.getresponse()
            response=r.read()
            check(r.status==expected,f"inline/remote image check failed: {response[:200]}")
            c.close()
        with socket.create_connection(("127.0.0.1",port)):
            time.sleep(.15)
            proc.terminate()
            check(proc.wait(timeout=4)==0,"shutdown failed")
        print("PASS backend identity, inline PNG, disabled remote URLs, shutdown with idle socket")
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()
        proc.stdout.close()


if __name__=="__main__":
    for arg,value in [("--ctx","333"),("--slots","0"),("--kv-gib","nan"),("--port","65536"),
                      ("--port","not-a-number"),("--host","0.0.0.0")]:
        invalid("nibbler",arg,value)
    invalid("nibbler-run","--ids","1,bad")
    invalid("nibbler-run","--ids","-1")
    print("PASS CLI value checks")
    check_vision()
