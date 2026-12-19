"""Offline HTTP fixtures for the GX10 wrapper. Never use these timings for benchmarks."""
import json,os,subprocess,sys,tempfile,threading
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
root=Path(__file__).resolve().parents[1]
class Fixture(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def do_GET(self):
        assert self.headers['Authorization']=='Bearer test-only'
        value={'/health':dict(loaded=True,engine='cuda',checkpoint='lelabs',images=full,max_context=65536 if full else 32768),'/props':dict(modalities={'vision':full}),'/slots':[{}]*(4 if full else 1),'/metrics':{}}[self.path]
        self.send_response(200); self.end_headers();self.wfile.write(json.dumps(value).encode())
    def do_POST(self):
        assert self.headers['Authorization']=='Bearer test-only'
        self.rfile.read(int(self.headers['Content-Length']))
        value=dict(choices=[dict(delta=dict(content='class 15 red circle blue square '+'中'*60))],usage=dict(prompt_tokens=32000),timings=dict(predicted_n=150,predicted_per_second=123,prompt_per_second=1200,draft_n=100,draft_n_accepted=50))
        self.send_response(200);self.end_headers()
        self.wfile.write(('data: '+json.dumps(value)+'\n\ndata: [DONE]\n\n').encode())
with ThreadingHTTPServer(('127.0.0.1',0),Fixture) as server, tempfile.TemporaryDirectory() as t:
    threading.Thread(target=server.serve_forever,daemon=True).start()
    out=Path(t)/'report.json'
    for full,quick in ((False,True),(False,False),(True,False)):
        env=dict(os.environ,NIBBLER_API_KEY='test-only',PORT=str(server.server_port),GX10_SMOKE_HOST='127.0.0.1')
        subprocess.run([sys.executable,'-I',root/'gx10/spark-check.py','--out',out]+(['--quick'] if quick else []),env=env,check=True,stdout=subprocess.DEVNULL)
        r=json.loads(out.read_bytes())
        assert r['failed']==0 and r['prose_zh']['draft_accept']==.5
        assert ('four_at_once' in r)==full and ('picture' in r)==full
        assert len(r['skipped'])==(0 if full else 1 if quick else 3)
        assert 'test-only' not in out.read_text()
    server.shutdown()
    print('PASS Spark quick/full, text-only, skip logic, draft stats, concurrent requests, JSON')
