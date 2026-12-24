"""Calls the way people and scripts write them: into pipes, into files, with errors beside the output, in variables.
usage (root, throwaway container, after setup.sh): forms.py CANDIDATE [CALLS] [SEED]
Each runs in bash once per program; what it prints, every exit code in the pipe and the files left have to match.
All servers and contents are made up here."""
import hashlib,io,json,os,random,re,shutil,socket,ssl,subprocess,sys,tarfile,tempfile,threading,time
from concurrent.futures import ThreadPoolExecutor
here=os.path.dirname(os.path.abspath(__file__));cand=os.path.realpath(sys.argv[1]);N=int(sys.argv[2]) if len(sys.argv)>2 else 1500;seed=int(sys.argv[3]) if len(sys.argv)>3 else 1
D='/tmp/burl-certs';subprocess.run(['sh',here+'/certs.sh',D],check=True);REF=os.environ.get('CURL','/usr/bin/curl');base=tempfile.mkdtemp();os.chmod(base,0o755)
for name,to in ('orig',REF),('ours',cand): os.mkdir(f'{base}/{name}');os.symlink(to,f'{base}/{name}/curl')
text=''.join(f'line {i} of a text, {i*7919%1000}\n' for i in range(9000)).encode();t=io.BytesIO()
with tarfile.open(fileobj=t,mode='w:gz') as z:
    for i in range(40): f=tarfile.TarInfo(f'd/f{i}');f.size=60000;z.addfile(f,io.BytesIO(random.Random(i).randbytes(60000)))
F={'small':(b'hello\n','text/plain'),'text':(text,'text/plain; charset=utf-8'),'json':(json.dumps([{'n':i,'s':'x'*30} for i in range(400)]).encode(),'application/json'),'one':(b'{"tag":"v1.2.3","ok":true}','application/json'),'a.tgz':(t.getvalue(),'application/gzip'),'run.sh':(b'echo "ran $0 $*"\nexit 3\n','text/x-sh'),'empty':(b'',None),'bin':(random.Random(5).randbytes(3000001),'application/octet-stream'),'nul':(b'a\0b\n','text/plain')}
def broken():
    """HTTP/2 that ends in the middle of a data frame, after as many bytes as the path says."""
    l=socket.socket();l.bind(('127.0.0.1',0));l.listen(200);c=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);c.load_cert_chain(D+'/good.pem',D+'/good.key');c.set_alpn_protocols(['h2'])
    import hpack
    frame=lambda t,fl,p:len(p).to_bytes(3,'big')+bytes([t,fl])+(1).to_bytes(4,'big')+p
    def one(s):
        try:
            s.settimeout(9);s=c.wrap_socket(s,server_side=True);b=b''
            while 1:
                b+=s.recv(9999);at=24;path=None
                while len(b)>=at+9:
                    n=int.from_bytes(b[at:at+3],'big')
                    if len(b)<at+9+n: break
                    if b[at+3]==1:
                        p=b[at+9:at+9+n];p=p[5:] if b[at+4]&32 else p;path=dict((k.decode() if isinstance(k,bytes) else k,v.decode() if isinstance(v,bytes) else v) for k,v in hpack.Decoder().decode(p))[':path']
                    at+=9+n
                if path: break
            k,how=re.match(r'/(\d+)(\w+)',path).groups();k=int(k);whole=F['bin'][0];body=b''.join(frame(0,0,whole[i:i+16384]) for i in range(0,len(whole),16384))
            s.sendall(b'\0\0\0\4\0\0\0\0\0');s.recv(999);time.sleep(.05);s.sendall(frame(1,4,hpack.Encoder().encode([(':status','200'),('content-length',str(len(whole)))]))+body[:k])
            if how=='stall': time.sleep(4)
            if how=='close': s=s.unwrap()
            if how=='rst': time.sleep(.2);s.setsockopt(socket.SOL_SOCKET,socket.SO_LINGER,b'\1\0\0\0\0\0\0\0')
        except (OSError,ValueError,KeyError): pass
        finally: s.close()
    def loop():
        while 1: threading.Thread(target=one,args=(l.accept()[0],),daemon=True).start()
    threading.Thread(target=loop,daemon=True).start();return l.getsockname()[1]
def serve(tls):
    l=socket.socket();l.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1);l.bind(('127.0.0.1',0));l.listen(200);c=None
    if tls: c=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);c.load_cert_chain(D+'/good.pem',D+'/good.key')
    def one(s):
        try:
            s.settimeout(9)
            if c: s=c.wrap_socket(s,server_side=True)
            b=b''
            while 1:
                while b'\r\n\r\n' not in b:
                    x=s.recv(9999)
                    if not x: return
                    b+=x
                h,b=b.split(b'\r\n\r\n',1);verb,p=h.split(b' ')[:2];p=p.decode().lstrip('/').split('?')[0];code='200 OK';more='';body,kind=F.get(p.split('/')[-1],(b'not found\n','text/plain'))
                if p.startswith('to/'): code,more,body='302 Found','Location: /'+p[3:]+'\r\n',b'moved\n'
                elif p.startswith('once/'):
                    # Says no the first time that a folder of its own asks.
                    k=re.search(rb'X-Id: (\S+)',h);k=k and k[1]
                    with lock: seen[k]=n=seen.get(k,0)+1
                    if n==1: code,body='503 Busy',b'busy\n'
                elif p.split('/')[-1] not in F: code='404 Not Found'
                r=re.search(rb'(?i)range: bytes=(\d+)-(\d*)',h)
                if r and code[0]=='2': a=int(r[1]);z=min(int(r[2] or len(body)-1),len(body)-1);more+=f'Content-Range: bytes {a}-{z}/{len(body)}\r\n';body=body[a:z+1];code='206 Partial Content'
                chunked='chunk/' in p;head=f'HTTP/1.1 {code}\r\n'+(f'Content-Type: {kind}\r\n' if kind else '')+more+('Transfer-Encoding: chunked\r\n' if chunked else f'Content-Length: {len(body)}\r\n')+'ETag: "x"\r\n\r\n'
                s.sendall(head.encode())
                if verb!=b'HEAD':
                    if 'slow/' in p: s.sendall(body[:len(body)//2]);time.sleep(.3);s.sendall(body[len(body)//2:]);continue
                    if 'cut/' in p: s.sendall(body[:len(body)//2]);return
                    if 'rst/' in p: s.sendall(body[:len(body)//2]);time.sleep(.3);s.setsockopt(socket.SOL_SOCKET,socket.SO_LINGER,b'\1\0\0\0\0\0\0\0');return
                    if chunked:
                        for i in range(0,len(body),7000): d=body[i:i+7000];s.sendall(b'%x\r\n'%len(d)+d+b'\r\n')
                        s.sendall(b'0\r\n\r\n')
                    else: s.sendall(body)
        except (OSError,ValueError): pass
        finally: s.close()
    def loop():
        while 1: threading.Thread(target=one,args=(l.accept()[0],),daemon=True).start()
    threading.Thread(target=loop,daemon=True).start();return l.getsockname()[1]
lock=threading.Lock();seen={};H,T,X=serve(0),serve(1),broken();node=subprocess.Popen(['node',here+'/h2server.js','23997',D+'/good.pem',D+'/good.key'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
SMALL=('small','one','run.sh','empty','nul','missing','json')
R=random.Random(seed);W=lambda *p:R.choices([x for x,_ in p],[w for _,w in p])[0]
def call():
    f=W(('small',8),('text',10),('json',6),('one',6),('a.tgz',5),('run.sh',2),('empty',1),('bin',6),('nul',1),('missing',5));at=W(('',30),('to/',6),('to/to/',2),('chunk/',4),('slow/',2),('cut/',2),('rst/',1),('once/',2))
    host=W((f'https://good.test:{T}',60),(f'http://localhost:{H}',14),(f'http://127.0.0.1:{H}',6),('http://127.0.0.1:1',1),('http://nosuch.invalid',1),('https://bad.test:%d'%T,1));u=f'{host}/{at}{f}'
    if R.random()<.15: f=W(('big',4),('bigchunk',3),('hugecut',4),('hugeshort',3),('hugerst',3),('hugetrailers',2),('hugedie',1),('hugereset',1),('trailers',1),('many',1),('r',1),('404',1),('503',1),('nolen',1),('reset',1));at='';u='https://good.test:23997/'+f
    elif R.random()<.06: f='broken';at='';u=f'https://good.test:{X}/{R.choice([R.randrange(60),R.randrange(17000),R.randrange(16380,16400),R.randrange(3000000)])}{W(("cut",4),("close",2),("rst",1))}'
    o=W(('-fsSL',35),('-sSfL',4),('-sL',11),('-s',14),('-fsS',16),('-sf',6),('-sSL',7),('-sS',6),('-sI',4),('-sSI',2),('-fsSLO',2),('-si',2),('-q -fsSL',1),('--silent --show-error --fail',1))
    # Cut without a goodbye, curl ends with 55 or 56, by whether it was about to send something. What arrived counts.
    # At the end of a whole block it depends on how the data came whether curl's words get in front of the last one.
    if f=='broken': u=re.sub(r'/(\d+)(\w+)$',lambda m:f'/{int(m[1])+(16384<=int(m[1])<16406)*30}{m[2]}',u)
    # Of a large one curl saves more or less, by whether the end overtakes the data.
    if f=='broken' and u.endswith('cut'): u=re.sub(r'(\d+)cut$',lambda m:f'{int(m[1])%40000}cut',u);o=o.replace('I','');return f'curl {o} -o f "{u}" 2>/dev/null | cat; c=${{PIPESTATUS[0]}}; [ $c = 55 ] && c=56; echo "ended $c"'
    if R.random()<.12: o+=W((' --max-time 9',5),(' -m 9',3),(' --connect-timeout 5',1),(' --max-redirs 3',1),(' --max-redirs 1',1))
    if R.random()<.05 or at=='once/': o+=W((' --retry 3 --retry-delay 1',3),(' --retry 2 --retry-connrefused --retry-delay 1',2),('',1))
    if R.random()<.06: o+=W((" -H 'Accept: application/json'",3),(" -A 'a b/1'",1),(' -b a=b',1),(' -r 0-99',2),(' -r 100-',1),(' -N',1),(' --compressed',1),(' --max-filesize 1000',1),(' --limit-rate 9M',1),(' --http1.1',1),(' -X GET',1),(' -D h',2))
    if R.random()<.18: o+=" -w '"+W(('%{http_code}',9),('%{http_code}\\n',9),('\\n%{http_code} %{size_download}\\n',3),('%{size_download}',2),('%{content_type}',2),('%{http_code} %{url_effective}\\n',2),('%{redirect_url}',1),('%{http_code} %{errormsg} %{exitcode}\\n',1),('%{num_redirects} %{scheme} %{http_version}\\n',1))+"'"
    q=W(('',2),('"',3))+u+'';q=u if R.random()<.5 else f'"{u}"'
    if 'O' in o.split()[0] or R.random()<.4: return f'curl {o}'+('' if 'O' in o.split()[0] else W((' -o f',8),(' -o /dev/null',5),(' > f',2),(' -o d/f',1),(' -o old',1)))+f' {q}'+W(('',6),(' 2>/dev/null',1),(' 2>&1',2),(' || echo "failed $?"',2),(' && ls -l f 2>/dev/null | cut -c1-10',1))
    if R.random()<.12: return f'x=$(curl {o} {q}{W(("",3),(" 2>/dev/null",1),(" 2>&1",1))}); echo "$? ${{#x}}"'
    # A reader that leaves early may or may not be gone before the last of a small reply is written.
    return f'curl {o} {q}'+W(('',4),(' 2>&1',4),(' 2>/dev/null',2))+' | '+W(*(() if f not in SMALL and 'slow/' not in at else (('cat',9),('wc -c',4),('sha256sum',3),('jq -r .tag',4),('grep -c line',4),('bash -s a b',2),('tail -2',3)))) if f in SMALL and R.random()<.99 else f'curl {o} {q}'+W(('',4),(' 2>&1',4),(' 2>/dev/null',2))+' | '+W(('grep -c line',8),('grep -o "tag[^,]*"',4),('cmp - '+base+'/same/'+f,8),('head -1',4),('head -c 100',4),('head -c 100000 | md5sum',2),('jq -r .tag',2),('jq length',2),('tar tz',4),('tar xz',2),('sed -n 2p',2),('sha256sum',3),('python3 -c "import sys;print(len(sys.stdin.buffer.read()))"',2),('bash -s a b',2),('cat',2),('tail -2',1),('wc -c',2),('cut -c1-9 | sort | uniq -c',1),('base64 | tail -1',1),('true',2),('(sleep .2; head -1)',1),('tee f | wc -l',1))
os.mkdir(base+'/same');os.symlink('bin',base+'/same/big');[open(f'{base}/same/{k}','wb').write(v[0]) for k,v in F.items()]
def run(who,c,i):
    d=tempfile.mkdtemp(dir=base);os.mkdir(d+'/d');open(d+'/old','w').write('old '*3000);ident=f'{who}{i}';c=c.replace('curl ',f"curl -H 'X-Id: {ident}' ",1) if '/once/' in c else c
    p=subprocess.run(['bash','-c',c+'\necho "codes ${PIPESTATUS[*]}"'],cwd=d,env={'PATH':f'{base}/{who}:/usr/bin:/bin','HOME':d,'BURL_ORIGINAL':REF,'LC_ALL':'C'},capture_output=True,timeout=60)
    # The progress meter, which only curl draws, shows how fast things went; how much of a piece a pipe took depends on its reader.
    clean=lambda b:re.sub(rb'(?s) *% Total.*?(?=curl: |codes |$)',b'',re.sub(rb'passed \d+ returned \d+',b'passed N returned N',re.sub(rb'after \d+ ms',b'after N ms',b.replace(ident.encode(),b'ID').replace(d.encode(),b'DIR').replace(base.encode()+b'/'+who.encode(),b'BIN'))))
    files=sorted((os.path.relpath(os.path.join(r,f),d),hashlib.md5(open(os.path.join(r,f),'rb').read()).hexdigest()) for r,_,fs in os.walk(d) for f in fs);shutil.rmtree(d);return clean(p.stdout),sorted(clean(p.stderr).split(b'\n')),files  # whose error comes first is chance
calls=[call() for _ in range(N)];bad=0
def both(x):
    i,c=x
    # Who is faster, curl or the reader that leaves early, isn't always the same: one outcome that curl has, too, is enough.
    A=[]
    for n in range(4):
        A.append(run('orig',c,f'{i}-{n}'));b=run('ours',c,f'{i}-{n}')
        if b in A: return c,b,b,n
    return c,A[-1],b,n
time.sleep(1)
with ThreadPoolExecutor(12) as ex:
    for c,a,b,n in ex.map(both,enumerate(calls)):
        if a!=b: bad+=1;print('DIFF',c);[print('    orig',str(x)[-300:],'\n    ours',str(y)[-300:]) for x,y in zip(a,b) if x!=y]
node.terminate();shutil.rmtree(base);print(f'{N-bad}/{N} alike, seed {seed}');sys.exit(bad>0)
