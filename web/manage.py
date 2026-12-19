"""Nibbler GX10 per-user manager. No external Python dependencies."""
import collections, fcntl, hmac, http.client, ipaddress, json, os, re
import secrets, signal, socket, subprocess as sp, sys, tempfile, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

os.umask(0o077)
HERE=Path(__file__).resolve().parent
CLI=sys.argv[2]
HOME=Path(os.getenv('XDG_CONFIG_HOME') or Path.home()/'.config')/'nibbler-gx10'
HOME.mkdir(parents=True,exist_ok=True)
def save(p,data):
    with tempfile.NamedTemporaryFile(dir=HOME,delete=False) as f:
        f.write(data.encode())
    os.replace(f.name,p)

with (HOME/'.web.lock').open('a') as lock:
    fcntl.flock(lock,fcntl.LOCK_EX)
    keyfile=HOME/'web.key'
    if not keyfile.exists(): save(keyfile,secrets.token_urlsafe(32))
    if keyfile.is_symlink() or keyfile.stat().st_mode & 0o077 or keyfile.stat().st_uid!=os.getuid():
        sys.exit('请检查 web.key 的所有者及权限，要求 600')
    token=keyfile.read_text().strip()
    if not re.fullmatch('[a-zA-Z0-9_-]{40,100}',token): sys.exit('管理密钥文件无效')
if sys.argv[1]=='web-key':
    print(token)
    sys.exit()
instance=(HOME/'.manager.lock').open('a')
try: fcntl.flock(instance,fcntl.LOCK_EX|fcntl.LOCK_NB)
except BlockingIOError: sys.exit('该用户已启动管理服务。')
for name in ('NIBBLER_API_KEY','HOST','PORT','CTX','SLOTS','KV_GIB','VISION'):
    os.environ.pop(name,None)
host=str(ipaddress.IPv4Address(os.getenv('WEB_HOST','0.0.0.0')))
port=int(os.getenv('WEB_PORT','8086'))
if not 1<=port<=65535: sys.exit('WEB_PORT 无效')
conf=HOME/'web.json'
setting={'preset':'standard','ctx':32768,'slots':1,'kv':4,'vision':False,'auto':False,'mirror':False}
if conf.exists(): setting.update(json.loads(conf.read_text()))
def network():
    h,p,k=sp.check_output([sys.executable,'-I',HERE.parent/'gx10/config.py','resolve'],text=True).splitlines()
    return h,int(p),k
net=network()
if net[1]==port: sys.exit('管理端口与推理端口冲突，请设置其他 WEB_PORT')
sys.path.insert(0,str(HERE.parent/'gx10'))
from profiles import IDS,entries,verified
selected_path=HOME/'checkpoint'
selected=selected_path.read_text().strip() if selected_path.exists() else 'nvidia'
if selected not in IDS: sys.exit('模型选择文件无效')
target=selected
models=Path(os.environ['MODELS'])
def inventory(which):
    result=[]
    for f in entries(which=which).values():
        p=models/f['dir']/f['name']
        try: size=p.stat().st_size
        except OSError: size=0
        try: partial=Path(str(p)+'.part').stat().st_size
        except OSError: partial=0
        result.append(dict(name=f['dir']+'/'+p.name,size=f['size'],have=min(f['size'],max(size,partial)),ok=size==f['size']))
    return result
mutex=threading.RLock()
logs=collections.deque(maxlen=300)
proc=None
job=''
last=''
started=0
active=None
def log(s):
    with mutex:
        logs.append(time.strftime('%H:%M:%S ')+s[:1400].replace(token,'***').replace(net[2],'***'))
def capture(p,what):
    global proc,job,last
    for line in p.stdout:
        if line.strip(): log(line.strip())
    rc=p.wait()
    with mutex:
        if proc is p:
            proc=None
            job=''
            last=what+(' 已完成' if rc==0 else f' 退出码 {rc}，请查看日志')
            log(last)
diagnostic=None
summary='等待测试'
report_dir=Path(os.environ['GX10_LOG_HOME'])/'spark-check'
report_dir.mkdir(parents=True,exist_ok=True)
latest=report_dir/'latest.json'
def finish_test(p,out):
    global diagnostic,summary
    for line in p.stdout:
        if line.strip(): log('Spark · '+line.strip())
    code=p.wait()
    with mutex:
        if diagnostic is not p: return
        diagnostic=None
        if out.is_file():
            save(latest,out.read_text())
            summary=('完成' if code==0 else '有检查未通过')+' · '+out.name
        else: summary='未生成报告，请查看日志'
        log(summary)
def diagnose(mode):
    global diagnostic,summary
    if diagnostic: raise ValueError('正在测试')
    if mode not in ('quick','full'): raise ValueError('测试模式无效')
    if job!='start' or not active: raise ValueError('请先启动推理服务')
    h=query('/health')
    if h.get('engine')!='cuda' or h.get('checkpoint')!=target or not h.get('loaded'):
        raise ValueError('请等待真实 CUDA 引擎就绪')
    if any(a.get('is_processing') for a in query('/slots')): raise ValueError('请等待其他请求结束')
    host_,port_,key_=active
    out=report_dir/(time.strftime('%Y%m%d-%H%M%S')+'-'+target+'-'+mode+'-'+secrets.token_hex(3)+'.json')
    args=[sys.executable,'-I','-u',HERE.parent/'gx10/spark-check.py','--out',out]
    if mode=='quick':args.append('--quick')
    env=dict(os.environ,GX10_PRESET=setting['preset'],GX10_SMOKE_HOST='127.0.0.1' if host_=='0.0.0.0' else host_,PORT=str(port_),NIBBLER_API_KEY=key_)
    diagnostic=sp.Popen(args,env=env,stdin=sp.DEVNULL,stdout=sp.PIPE,stderr=sp.STDOUT,text=True,errors='replace')
    summary='正在测试 · '+target+' · '+mode
    log(summary)
    threading.Thread(target=finish_test,args=(diagnostic,out),daemon=True).start()
def cancel_test():
    global diagnostic,summary
    if diagnostic:
        diagnostic.terminate()
        try:diagnostic.wait(timeout=3)
        except sp.TimeoutExpired:diagnostic.kill();diagnostic.wait()
        diagnostic=None
        summary='已停止测试'
def stop():
    global proc,job,last
    cancel_test()
    if proc:
        try: os.killpg(proc.pid,signal.SIGTERM)
        except ProcessLookupError: pass
        try: proc.wait(timeout=12)
        except sp.TimeoutExpired:
            try: os.killpg(proc.pid,signal.SIGKILL)
            except ProcessLookupError: pass
            proc.wait(timeout=4)
        proc=None
        job=''
        last='已停止'
        log(last)
def launch(what,which=None):
    global target
    which=which or selected
    if which not in IDS: raise ValueError('请选择官方版或 Le-Labs')
    global job,proc,started,last,net,active
    if proc: raise ValueError('请先停止当前任务')
    net=network()
    if net[1]==port: raise ValueError('端口冲突')
    if what=='start':
        with socket.socket() as test:
            test.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
            try: test.bind((net[0],net[1]))
            except OSError as exc: raise ValueError(f'无法绑定 {net[0]}:{net[1]}，请停止旧服务或检查配置。{exc}')
    env=dict(os.environ,GX10_CHECKPOINT=which,GX10_PRESET=setting['preset'],CTX=str(setting['ctx']),SLOTS=str(setting['slots']),KV_GIB=str(setting['kv']),VISION=str(int(setting['vision'])),PYTHONUNBUFFERED='1')
    if setting['mirror']: env['HF_ENDPOINT']='https://hf-mirror.com'
    if what=='start':
        env.update(HOST=net[0],PORT=str(net[1]),NIBBLER_API_KEY=net[2])
    p=sp.Popen([CLI,what],env=env,start_new_session=True,stdin=sp.DEVNULL,stdout=sp.PIPE,stderr=sp.STDOUT,text=True,errors='replace')
    target=which
    active=net
    job,proc,started,last=what,p,time.time(),''
    log('执行 '+what+' · '+which)
    threading.Thread(target=capture,args=(p,what),daemon=True).start()
    if what=='start':
        threading.Thread(target=remember,args=(p,which),daemon=True).start()

def switch(which):
    if which not in IDS: raise ValueError('未知版本')
    if job not in ('','start'): raise ValueError('请先等待后台任务完成')
    if not all(f['ok'] for f in inventory(which)): raise ValueError('请先下载所选版本的全部文件')
    if which=='lelabs' and not verified(models,which): raise ValueError('请先校验 Le-Labs 文件')
    for folder in {r.parent for r in entries(which=which)}:
        if any(p.relative_to(models) not in entries(which=which) for p in (models/folder).glob('*.safetensors')):
            raise ValueError('目录含额外权重，请清理后重试')
    if job=='start': stop()
    launch('start',which)

def remember(p,which):
    global selected
    while p.poll() is None:
        time.sleep(1)
        try:
            with mutex:
                if proc is not p: return
            status=query('/health')
            if status.get('loaded') and status.get('checkpoint')==which:
                with mutex:
                    if proc is not p: return
                    save(selected_path,which)
                    selected=which
                    log('已就绪并记住版本 '+which)
                return
        except (OSError,ValueError,http.client.HTTPException): pass

def configure(d):
    global net,setting
    if proc: raise ValueError('保存前请停止引擎或其他任务')
    if d['host'] not in ('127.0.0.1','0.0.0.0',net[0]): raise ValueError('请选择监听范围')
    for k,a,b in [('port',1,65535),('ctx',1024,1048576),('slots',1,32),('kv',0,128)]:
        if type(d[k])!=int or not a<=d[k]<=b: raise ValueError('参数超出范围 '+k)
    if d['ctx']%256 or d['port']==port: raise ValueError('上下文需为 256 的倍数，API 端口不能与管理端口相同')
    if not all(type(d[k])==bool for k in ('auto','mirror','vision')): raise ValueError('开关值错误')
    if d.get('preset') not in ('standard','edit','fast'): raise ValueError('请选择性能模式')
    key=d.get('key','')
    if key and (not re.fullmatch(r'[!-~]{1,512}',key) or key==token): raise ValueError('请使用独立的 API Key，限可见 ASCII 字符且无空格')
    args=[CLI,'config','--host',d['host'],'--port',str(d['port'])]
    if key: args.append('--api-key-stdin')
    elif d.get('reset'): args.append('--reset-key')
    sp.run(args,input=key,text=True,check=True,stdout=sp.DEVNULL)
    net=network()
    setting={k:d[k] for k in setting}
    save(conf,json.dumps(setting))
    log('配置已保存')
def upstream(path,body=None):
    with mutex:
        if job!='start' or not proc or proc.poll() is not None: raise ValueError('请先在管理页启动引擎')
        h,p,k=active
    conn=http.client.HTTPConnection('127.0.0.1' if h=='0.0.0.0' else h,p,timeout=600 if body else 1.5)
    conn.request('POST' if body else 'GET',path,body,{'Authorization':'Bearer '+k,'Content-Type':'application/json'})
    return conn.getresponse()
def query(path):
    with upstream(path) as r:
        if r.status!=200: raise ValueError('推理接口返回 '+str(r.status))
        return json.load(r)
def hardware():
    mem={}
    for row in Path('/proc/meminfo').read_text().splitlines():
        k,v=row.split(':',1)
        if k in ('MemTotal','MemAvailable'): mem[k]=int(v.split()[0])*1024
    gpu=[None]*3
    try:
        out=sp.check_output(['nvidia-smi','--query-gpu=utilization.gpu,temperature.gpu,power.draw','--format=csv,noheader,nounits'],timeout=2,stderr=sp.DEVNULL,text=True)
        gpu=[float(s) if re.fullmatch(r'[0-9.]+',s.strip()) else None for s in out.splitlines()[0].split(',')]
    except Exception: pass
    return dict(mem=mem,gpu=gpu)
def snapshot():
    with mutex:
        d=dict(config=dict(setting,host=net[0],port=net[1]),job=job,last=last,uptime=int(time.time()-started) if job else 0,logs=list(logs),directory=str(models),selected=selected,target=target,profiles={k:dict(files=inventory(k),verified=verified(models,k)) for k in IDS},webport=port)
        d.update(testing=bool(diagnostic),summary=summary)
        if latest.exists():
            try: d['report']=json.loads(latest.read_bytes())
            except (OSError,ValueError): pass
    d.update(hardware())
    if d['job']=='start':
        try:
            d['health']=query('/health')
            d['slots']=query('/slots')
            d['metrics']=query('/metrics')
        except (OSError,ValueError,http.client.HTTPException): pass
    return d
class Handler(BaseHTTPRequestHandler):
    timeout=20
    def log_message(self,*a): pass
    def headers_for(self,n,mime):
        self.send_response(n)
        self.send_header('Content-Type',mime)
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Content-Security-Policy',"default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        self.end_headers()
    def reply(self,data,n=200):
        self.headers_for(n,'application/json; charset=utf-8')
        self.wfile.write(json.dumps(data,ensure_ascii=False).encode())
    def do_GET(self):
        if self.path.split('?',1)[0] == '/': self.path='/'
        if self.path in ('/','/style.css','/app.js'):
            name,mime={'/':('index.html','text/html'),'/style.css':('style.css','text/css'),'/app.js':('app.js','application/javascript')}[self.path]
            self.headers_for(200,mime+'; charset=utf-8')
            self.wfile.write((HERE/name).read_bytes())
        elif self.path=='/state' and self.auth(): self.reply(snapshot())
        else: self.reply({'error':'管理密钥无效'},401)
    def auth(self):
        return hmac.compare_digest(self.headers.get('Authorization','').encode(),('Bearer '+token).encode())
    def do_POST(self):
        if not self.auth(): return self.reply({'error':'管理密钥无效'},401)
        try:
            n=int(self.headers.get('Content-Length',0))
            if not 0<n<=12582912: raise ValueError('请求过大或为空，限制 12 MiB')
            d=json.loads(self.rfile.read(n))
            if not isinstance(d,dict): raise ValueError('参数错误')
            op=self.path
            if op=='/chat':
                data=dict(model='qwen4-35b-a3b-nibbler',stream=True,messages=d['messages'],reasoning_effort=d['effort'],max_tokens=4096)
                with upstream('/v1/chat/completions',json.dumps(data,ensure_ascii=False).encode()) as r:
                    if r.status!=200: return self.reply({'error':r.read(2048).decode(errors='replace')},r.status)
                    self.headers_for(200,'text/event-stream')
                    for line in r:
                        self.wfile.write(line)
                        self.wfile.flush()
                return
            with mutex:
                if op=='/diagnose': diagnose(d.get('mode'))
                elif op=='/cancel-test': cancel_test()
                elif op=='/config': configure(d)
                elif op=='/stop': stop()
                elif op=='/restart' and job=='start': stop();launch('start',target)
                elif op=='/switch': switch(d['checkpoint'])
                elif op in ('/fetch','/verify'): launch(op[1:],d.get('checkpoint',selected))
                elif op in ('/start','/check'): launch(op[1:])
                elif op=='/key': return self.reply({'key':net[2]})
                else: raise ValueError('操作不可用')
            self.reply({'ok':True})
        except (BrokenPipeError,ConnectionResetError): pass
        except (ValueError,TypeError,KeyError,OSError,sp.SubprocessError,http.client.HTTPException) as e:
            self.reply({'error':str(e)},400)

if __name__=='__main__':
    with ThreadingHTTPServer((host,port),Handler) as server:
        print(f'WebUI 监听 {host}:{port}，另开终端执行 nibbler-gx10 web-key 查看独立管理密钥。仅限可信网络。',flush=True)
        signal.signal(signal.SIGTERM,lambda *_:threading.Thread(target=server.shutdown,daemon=True).start())
        try:
            if setting['auto']:
                try: launch('start')
                except Exception as e: log(str(e))
            server.serve_forever()
        except KeyboardInterrupt: pass
        finally:
            with mutex: stop()
