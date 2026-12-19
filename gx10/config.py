"""Per-user network settings. Never source a user file as shell code."""
import argparse, fcntl, getpass, ipaddress, json, os, re, secrets, stat, sys, tempfile
from pathlib import Path

def check(host, port, key):
    host = str(ipaddress.IPv4Address(str(host)))
    if not re.fullmatch(r'[0-9]{1,5}',str(port)) or not 1 <= int(port) <= 65535:
        raise ValueError('端口必须是 1 到 65535 之间的整数')
    if not isinstance(key,str) or not re.fullmatch(r'[!-~]{1,512}', key):
        raise ValueError('API Key 须为 1–512 个可见 ASCII 字符，不能有空格')
    return dict(host=host,port=int(port),api_key=key)

def main():
    op = sys.argv[1]
    p = argparse.ArgumentParser(prog='nibbler-gx10 config',allow_abbrev=False)
    p.add_argument('--host',help='IPv4 监听地址，默认 0.0.0.0')
    p.add_argument('--port',help='默认 8085')
    g = p.add_mutually_exclusive_group()
    g.add_argument('--api-key',action='store_true',help='隐藏输入 API Key')
    g.add_argument('--api-key-stdin',action='store_true',help='从标准输入读一行')
    g.add_argument('--reset-key',action='store_true',help='生成新的随机密钥')
    a = p.parse_args(sys.argv[2:])
    newkey = None
    if a.api_key:
        if not sys.stdin.isatty(): p.error('非交互环境请用 --api-key-stdin')
        newkey = getpass.getpass('请输入新的 API Key（建议至少 24 位）: ')
    elif a.api_key_stdin:
        newkey = sys.stdin.readline().rstrip('\r\n')
    elif a.reset_key:
        newkey = secrets.token_hex(32)
    base = Path(os.environ.get('XDG_CONFIG_HOME') or Path.home()/'.config')/'nibbler-gx10'
    path = base/'server.json'
    base.mkdir(mode=0o700,parents=True,exist_ok=True)
    with os.fdopen(os.open(base/'.server.lock',os.O_RDWR|os.O_CREAT|os.O_NOFOLLOW,0o600),'r+') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        first = not path.exists()
        if first:
            old = check('0.0.0.0',8085,secrets.token_hex(32))
        else:
            st = path.lstat()
            if not stat.S_ISREG(st.st_mode) or st.st_uid != os.getuid() or st.st_mode & 0o077:
                sys.exit(f'配置文件须归当前用户所有且权限为 600，请检查 {path}')
            v=json.loads(path.read_text())
            old=check(v['host'],v['port'],v['api_key'])
        cfg=check(a.host if a.host is not None else old['host'],a.port if a.port is not None else old['port'],newkey if newkey is not None else old['api_key'])
        if first or cfg != old:
            with tempfile.NamedTemporaryFile(mode='w',dir=base,delete=False) as f:
                json.dump(cfg,f,indent=2)
                f.write('\n')
                f.flush()
                os.fsync(f.fileno())
            os.replace(f.name,path)
    if op=='config':
        print(f"配置文件  {path}\n已保存  {cfg['host']}:{cfg['port']}  API Key 已设置，使用 nibbler-gx10 key 查看。更改后请重启服务。")
        names=[n for n in ('HOST','PORT','NIBBLER_API_KEY') if n in os.environ]
        if names: print('提示：当前环境变量将优先于配置文件生效：'+', '.join(names),file=sys.stderr)
        return
    effective=check(os.getenv('HOST',cfg['host']),os.getenv('PORT',cfg['port']),os.getenv('NIBBLER_API_KEY',cfg['api_key']))
    if op=='key':
        print(effective['api_key'])
    elif op=='resolve':
        print(effective['host'],effective['port'],effective['api_key'],sep='\n')

try:
    main()
except (OSError, ValueError, KeyError, TypeError) as exc:
    sys.exit(f'网络配置错误：{exc}')
