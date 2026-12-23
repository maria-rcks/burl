"""Odd and broken replies over HTTP/1, as a class: does burl accept, refuse and word each one as curl does?
usage (root, throwaway container): replies.py CANDIDATE [CASES] [SEED] [-v]   About 100,000 cases a minute with 16 processors.
Each reply is built from parts, with one to three oddities, and a quarter of them is damaged at random. Compared: exit
code, output, errors, files and what the server was asked. Kinds of differences are shown with their shortest example."""
import itertools,os,random,re,socket,subprocess,sys,tempfile,threading,time
REF=os.environ.get('CURL','/usr/bin/curl');cand=os.path.realpath(sys.argv[1]);N=int(sys.argv[2]) if len(sys.argv)>2 else 20000;seed=int(sys.argv[3]) if len(sys.argv)>3 else 1
if 'SHARD' not in os.environ:
    k=os.cpu_count();ps=[subprocess.Popen([sys.executable]+sys.argv,env={**os.environ,'SHARD':f'{i} {k}'},stdout=subprocess.PIPE) for i in range(k)];kinds={};tot=[0]*3;broken=0
    for p in ps:
        o=eval(p.communicate()[0] or 'None')
        if not o: broken+=1;continue
        tot=[a+b for a,b in zip(tot,o[0])]
        for key,(n,ex) in o[1].items(): a=kinds.setdefault(key,[0,ex]);a[0]+=n;a[1]=min(a[1],ex,key=lambda e:len(e[0]))
    for key,(n,ex) in sorted(kinds.items(),key=lambda x:-x[1][0])[:int(os.environ.get('SHOW','40'))]: print(n,*key,'|',*ex)
    few=tot[2]<tot[0]*.5
    if few: print('FAILED: burl did too few of them itself')
    if broken: print('FAILED:',broken,'parts of the test ended early')
    print(f'{tot[0]-tot[1]}/{tot[0]} the same, {tot[2]} without the original, {len(kinds)} kinds of difference, seed {seed}');sys.exit(tot[1]>0 or few or broken>0)
I,K=map(int,os.environ['SHARD'].split());r=random.Random(seed*1000+I);P=r.choice
class Server:
    def __init__(s):
        s.l=socket.socket();s.l.bind(('127.0.0.1',0));s.l.listen(50);s.port=s.l.getsockname()[1];s.reply=b'';s.asked=[];threading.Thread(target=s.run,daemon=True).start()
    def run(s):
        while 1:
            c,_=s.l.accept();c.setsockopt(socket.IPPROTO_TCP,socket.TCP_NODELAY,1);c.settimeout(5)
            try:
                while 1:
                    b=b''
                    while b'\r\n\r\n' not in b:
                        d=c.recv(65536)
                        if not d: raise OSError
                        b+=d
                    s.asked.append(b.split(b'\r\n')[0]);first=b' /p/%6a/q?r=%6b ' in s.asked[-1].lower()
                    c.sendall(s.reply if first else b'HTTP/1.1 200 OK\r\nContent-Length: 4\r\nConnection: close\r\n\r\nnext')
                    if not first or s.close: c.shutdown(socket.SHUT_WR)
            except OSError: pass
            c.close()
NUM=[b'5',b'0',b'3',b'9',b'05',b'+5',b'-5',b'-0',b'5 ',b' 5',b'\t5',b'0x5',b'5x',b'5 junk',b'5,5',b'5, 5',b'5,3',b'5;x',b'5.0',b'',b' ',b'five',b'1e1',b'9223372036854775807',b'9223372036854775808',b'99999999999999999999999',b'5\0',b'"5"',b'5\r',b'0000000000000000000005',b'5 5']
STATUS=[b'HTTP/1.1 200 OK']*6+[b'HTTP/1.0 200 OK',b'HTTP/1.1 200',b'HTTP/1.1 200 ',b'HTTP/1.1  200 OK',b'HTTP/1.1\t200 OK',b' HTTP/1.1 200 OK',b'http/1.1 200 OK',b'Http/1.1 200 OK',b'HTTP/1.1 2000 OK',b'HTTP/1.1 20 OK',b'HTTP/1.1 2 OK',b'HTTP/1.1 0200 OK',b'HTTP/1.1 099 X',b'HTTP/1.1 000 X',b'HTTP/1.1 600 X',b'HTTP/1.1 999 X',b'HTTP/1.1 1000 X',b'HTTP/1.1 20a OK',b'HTTP/1.1 -20 OK',b'HTTP/1.1 200OK',b'HTTP/1.1 200\tOK',b'HTTP/1.1 200\0OK',b'HTTP/1.1 200 \xff\xfe',b'HTTP/1.2 200 OK',b'HTTP/1.9 200 OK',b'HTTP/1.10 200 OK',b'HTTP/1. 200 OK',b'HTTP/1 200 OK',b'HTTP/11 200 OK',b'HTTP/2 200 OK',b'HTTP/2.0 200 OK',b'HTTP/3 200 OK',b'HTTP/0.9 200 OK',b'HTTP/4.1 200 OK',b'HTTP/x 200 OK',b'HTTP/-1.1 200 OK',b'HTTP 200 OK',b'HTTP/',b'HTTP/1.1',b'HTTP/1.1 ',b'HTTP/1.1 OK',b'HTTPS/1.1 200 OK',b'ICY 200 OK',b'RTSP/1.0 200 OK',b'200 OK',b'',b'hello',b'HTTP/1.1 204 No',b'HTTP/1.1 304 Not',b'HTTP/1.1 205 Reset',b'HTTP/1.1 206 Part',b'HTTP/1.1 201 Made',b'HTTP/1.1 404 No',b'HTTP/1.1 416 No',b'HTTP/1.1 500 X',b'HTTP/1.1 503 X',b'HTTP/1.1 401 X',b'HTTP/1.1 407 X']
MOVED=[b'HTTP/1.1 %d M'%n for n in (301,302,303,307,308,300,304,305,306,399,200,201,404)]
WHERE=[b'/n',b'n',b'',b' ',b'/a b',b'/a\tb',b'/\x01y',b'/x\x7fy',b'/\xc3\xa9',b'/\xff',b'/a\0b',b'/a\rb',b'/n ',b' /n',b'\t/n\t',b'/n\x0b',b'?q',b'?',b'#f',b'/n#f',b'/n?',b'/n?a b',b'/./a/../b',b'/%2e%2e/a',b'//127.0.0.1:PORT/n',b'http://127.0.0.1:PORT/n',b'HTTP://127.0.0.1:PORT/n',b'http:/n',b'http:n',b'http:///n',b'http://',b'http://127.0.0.1:PORT',b'http://127.0.0.1:PORT?q',b'http://127.0.0.1:PORT#f',b'http://127.0.0.1:/n',b'http://127.0.0.1:99999/',b'http://127.0.0.1:0/',b'http://127.0.0.1:x/',b'http://a b/',b'http://[::1]:PORT/n',b'http://[::1',b'http://a\x01b/',b'http://u:p@127.0.0.1:PORT/n',b'http://127.1:PORT/n',b'http://0x7f.1:PORT/n',b'foo:bar',b'foo://x/',b'1http://x/',b'mailto:a@b',b'/n, /m',b'"/n"',b'<http://x>',b'\\n',b'/\\n',b'/n\\',b'/{a}',b'/[1-2]',b'/'+b'a'*3000,b'../../x',b'.',b'..',b'./',b'/a/./',b'/;x',b':PORT/n',b'/a%2fb?c=%c3#%e9',b'x%2f?%C3%a9',b'http://127.0.0.1:PORT/%2f%zz',b'http://127.0.0.1:PORT/a/../n',b'http://127.0.0.1:PORT//n',b'///n',b'//',b'http://.:PORT/',b'http://127.0.0.1.:PORT/n']
NAME=lambda n:P([n]*12+[n.lower(),n.upper(),n+b' ',b' '+n,n+b'\t',n+b'\0',n+b'\r',n[:-1],n+b'x',b'\xff'+n])
EOL=lambda:P([b'\r\n']*30+[b'\n',b'\r\r\n',b'\r',b' \r\n',b'\0\r\n',b'\n\r\n',b''])
def headers(kind):
    H=[]
    def h(n,v): H.append(NAME(n)+P([b': ']*10+[b':',b':  ',b' : ',b':\t',b';',b'',b' ',b'::',b':\r\n ',b':\n'])+v)
    for _ in range(P([0,1,1,2,3])):
        w=r.randrange(18)
        if w<5: h(b'Content-Length',P(NUM))
        elif w<7: h(b'Transfer-Encoding',P([b'chunked']*4+[b'Chunked',b'chunked ',b' chunked',b'xchunked',b'chunkedx',b'chunked;x',b'chunked, chunked',b'gzip, chunked',b'chunked, gzip',b'gzip',b'identity',b'identity, chunked',b'chunked, identity',b'',b',',b',chunked',b'chunked,',b'"chunked"',b'deflate',b'br',b'compress',b'x-gzip',b'chunk',b'chunked\0',b'x,chunked',b'chunked chunked',b'none']))
        elif w<8: h(b'Content-Type',P([b'a/b',b'',b' a/b ',b'a/b; c=d',b'\xff',b'a\tb',b'a/b,c/d']))
        elif w<10: h(b'Connection',P([b'close',b'Close',b'keep-alive',b'xclose',b'close, x',b'x, close',b'keep-alive, close',b'',b'upgrade',b'closed']))
        elif w<11: h(b'Location',P(WHERE))
        elif w<12: h(b'Retry-After',P([b'0',b'1',b'x',b'',b'-1',b'1x']))
        elif w<13: H.append(P([b'junk',b':',b': x',b' ',b'\t',b' folded',b'\tfolded',b'\0',b'\xff\xfe',b'A',b'A;',b'A B: c',b'A:',b'A: ',b'=x',b'\x01: x',b'(a): b',b'"a": b']))
        elif w<14: h(b'Content-Encoding',P([b'gzip',b'identity',b'br',b'x']))
        elif w<15: h(P([b'Set-Cookie',b'WWW-Authenticate',b'Proxy-Authenticate',b'Upgrade',b'Trailer',b'Accept-Ranges',b'Content-Range',b'Last-Modified',b'Strict-Transport-Security',b'Alt-Svc',b'Keep-Alive',b'Content-Disposition']),P([b'x',b'',b'Basic realm="a"',b'bytes 0-1/5',b'h2c',b'Thu, 01 Jan 1970 00:00:00 GMT',b'timeout=5']))
        else: h(b'X-A',P([b'b',b'',b' ',b'a\0b',b'a\rb',b'\xc3\xa9',b'a'*500,b'a:b',b'"',b'a\x01',b'a\x0bb']))
    if kind=='moved': H.insert(r.randrange(len(H)+1),b'Location: '+P(WHERE) if r.random()<.8 else NAME(b'Location')+b':'+P(WHERE))
    if kind=='chunked': H.insert(r.randrange(len(H)+1),b'Transfer-Encoding: chunked')
    if kind=='sized': H.insert(r.randrange(len(H)+1),b'Content-Length: '+(P(NUM) if r.random()<.4 else b'5'))
    return H
def chunks():
    b=b''
    for _ in range(P([0,1,1,2])):
        d=P([b'hello',b'x',b'a\r\nb']);z=b'%x'%len(d);b+=P([z]*12+[z.upper(),b'0'+z,b'0'*15+z,b'0'*16+z,b'0'*17+z,b' '+z,z+b' ',z+b';a=b',z+b' ;a',z+b'\t',b'+'+z,b'-'+z,b'0x'+z,b'',b'z',b'fffffffffffffffff',b'ffffffffffffffff',b'7fffffffffffffff',b'8000000000000000',b'%x'%(len(d)+1),b'%x'%max(1,len(d)-1),z+b';"\r\n"',z+b'\0'])+P([b'\r\n']*14+[b'\n',b'\r',b'\r\r\n',b'\n\r',b'\0\r\n',b' \r\n',b''])+d+P([b'\r\n']*14+[b'\n',b'\r',b'',b'x\r\n',b'\r\r\n',b' \r\n',b'\n\n'])
    b+=P([b'0']*12+[b'00',b'0;x',b'0 ',b' 0',b'',b'000000000000000000',b'0x0'])+P([b'\r\n']*14+[b'\n',b'\r',b'\r\r\n',b''])
    for _ in range(P([0,0,0,1,1,2])): b+=P([b'A: b']*3+[b'junk',b'A:',b':',b': b',b' A: b',b'\tA: b',b'A: \0',b'A\0: b',b'A: b\rc',b'\rA: b',b'A : b',b'\0',b'\xff',b'A;b',b'A b: c',b'Content-Length: 3',b'Location: /t',b'A: \xc3\xa9',b'A:b ',b'A: b\t',b'\x01: b'])+P([b'\r\n']*10+[b'\n',b'\r',b'\r\r\n',b'\n\r\n',b' \r\n',b'\0\r\n'])
    return b+P([b'\r\n']*14+[b'\n',b'\r',b'',b'\r\r\n',b'\n\r\n',b'x\r\n',b'\r\nmore'])
TOK=[b'\r\n',b'\n',b'\r',b':',b' ',b'\t',b'\0',b'\xff',b'0',b'-',b',',b';',b'\x01',b'\x0b',b'\x7f',b'9',b'a',b'%',b'/']
def damaged(b):
    b=bytearray(b)
    for _ in range(P([1,1,1,2,3])):
        i=r.randrange(len(b)+1);k=r.randrange(5)
        if k==0 and b: b[min(i,len(b)-1)]=r.randrange(256)
        elif k==1: b[i:i]=P(TOK)
        elif k==2: del b[i:i+P([1,2,5])]
        elif k==3: b[i:i+1]=P(TOK)
        else: j=r.randrange(len(b)+1);b[i:i]=b[j:j+r.randrange(1,20)]
    return bytes(b)
def case():
    kind=P(['sized','sized','chunked','chunked','moved','moved','plain']);out=b''
    if r.random()<.08: out+=P([b'HTTP/1.1 100 C\r\n\r\n',b'HTTP/1.1 103 E\r\nLink: x\r\n\r\n',b'HTTP/1.1 101 S\r\nUpgrade: x\r\n\r\n',b'\r\n',b'HTTP/1.1 100 C\r\nContent-Length: 5\r\n\r\n',b'HTTP/1.1 199 C\nA: b\n\n',b'HTTP/1.0 100 C\r\n\r\n'])
    out+=(P(MOVED) if kind=='moved' else P(STATUS))+EOL()
    for h in headers(kind): out+=h+EOL()
    out+=P([b'\r\n']*20+[b'\n',b'\r',b'',b' \r\n',b'\r\r\n',b'\0\r\n']);out+=chunks() if kind=='chunked' else P([b'hello']*6+[b'',b'hel',b'hello world',b'\r\nhello',b'5\r\nhello\r\n0\r\n\r\n'])
    if r.random()<.25: out=damaged(out)
    o=P([['-sSi'],['-sSf','-o','f','-D','h'],['-sS','-o','f'],['-sSI'],['-sS'],['-sSi','--retry','1','--retry-delay','1']]);o=o+['-w','\n%{http_code} %{size_download} %{content_type} [%{redirect_url}] %{url_effective} %{http_version} %{num_redirects} %{exitcode} %{errormsg}' if r.random()<.6 else '']
    if r.random()<(.75 if kind=='moved' else .2): o=o+['-L']
    if '--retry' in o and r.random()<.8: o=[x for x in o if x not in('--retry','1','--retry-delay')]
    return out,o
S=Server();d=tempfile.mkdtemp(dir='/dev/shm');os.chdir(d);fo,fe=(os.memfd_create(x) for x in 'oe');nul=os.open('/dev/null',os.O_RDONLY);W=d+'/why'
E={'PATH':'/usr/bin:/bin','HOME':d,'BURL_ORIGINAL':REF,'BURL_WHY':W};DUP=[(os.POSIX_SPAWN_DUP2,nul,0),(os.POSIX_SPAWN_DUP2,fo,1),(os.POSIX_SPAWN_DUP2,fe,2)]
def take(f): n=os.lseek(f,0,2);b=os.pread(f,n,0);os.ftruncate(f,0);os.lseek(f,0,0);return b
def run(prog,reply,o):
    S.asked=[];S.close=True;S.reply=reply.replace(b'PORT',b'%d'%S.port)
    p=os.posix_spawn(prog,['curl','-m','4','--max-redirs','4',f'http://127.0.0.1:{S.port}/p/%6a/q?r=%6B']+o,E,file_actions=DUP);_,s=os.waitpid(p,0);files={}
    for f in 'f','h':
        if os.path.exists(f): files[f]=open(f,'rb').read();os.unlink(f)
    why=''
    if os.path.exists(W): why=open(W).read().strip();os.unlink(W)
    # Asking the same twice in a row is left out: the server closes, and who notices in time is a race.
    n=lambda b:re.sub(rb'(after|in) \d+ m',rb'\1 N m',b.replace(b'%d'%S.port,b'PORT'))
    # A name that nobody knows may take longer than there is time, depending on the name server.
    rc=os.waitstatus_to_exitcode(s);m=lambda b:re.sub(rb'(\(6\) |\(28\) )?(Could not resolve host: [^\n]*|Resolving timed out after N milliseconds)',b'NO NAME',b)
    return dict(rc=6 if rc==28 and b'NO NAME' in m(b:=n(take(fe))) else rc,err=m(b) if rc==28 else m(n(take(fe))),out=re.sub(rb'(6|28) NO NAME',b'6 NO NAME',m(n(take(fo)))),files=files,asked=[k for k,_ in itertools.groupby(n(x) for x in S.asked)]),why
tot=[0]*3;kinds={}
# What stands for a kind: both exit codes, and the errors without what the server sent.
short=lambda e:re.sub(rb"[^ -~]|'[^']*'|\([^)]*\) found|\d+",b'*',e)[:90].decode('latin1')
for _ in range(N//K):
    reply,o=case()
    for _ in range(2):
        (a,_w),(b,why)=run(REF,reply,o),run(cand,reply,o)
        same=[k for k in a if a[k]!=b[k]];again=False
        if not same or again: break
    tot[0]+=1;tot[2]+=not why
    if same and not again:
        tot[1]+=1;key=(f"{a['rc']}>{b['rc']}",','.join(same),short(a['err'])+' > '+short(b['err']) if a['err']!=b['err'] else '','handed over' if why else '')
        x=kinds.setdefault(key,[0,(reply*9,)]);x[0]+=1
        if len(reply)<len(x[1][0]): x[1]=(reply,' '.join(o).replace('\n','')[:60],{k:(str(a[k])[:200],str(b[k])[:200]) for k in same if k!='rc'})
subprocess.run(['rm','-rf',d]);print(repr((tot,{k:tuple(v) for k,v in kinds.items()})))
