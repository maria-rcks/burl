"""Where logins, cookies and keys go: is it where curl sends them, and never further than its rules allow?
usage (root, throwaway container): logins.py CANDIDATE [CASES] [SEED]
Random calls with a secret, or two, over redirects to another host, port or scheme and back. Every server writes down
each request whole. Compared with curl: the requests, the exit code, and whether the secret shows in the output or in an
error. Apart from curl, these hold: an `Authorization` or `Cookie` header, `-u`, a bearer token, and a login from a URL or
from .netrc reach no other host, port or scheme than those they were given for, unless --location-trusted says so.
Then: a line break, a zero byte or a wrong length in anything that goes into a request must keep it from being sent."""
import os,random,re,socket,ssl,subprocess,sys,threading,tempfile
from concurrent.futures import ThreadPoolExecutor
REF=os.environ.get('CURL','/usr/bin/curl');cand=os.path.realpath(sys.argv[1]);N=int(sys.argv[2]) if len(sys.argv)>2 else 1500;r=random.Random(int(sys.argv[3]) if len(sys.argv)>3 else 1)
D='/tmp/burl-certs';subprocess.run(['sh',os.path.dirname(os.path.abspath(__file__))+'/certs.sh',D],check=True)
M='sEcReT7mArKeR9zQxYw';log=[];lock=threading.Lock()
def srv(tls):
    l=socket.socket();l.bind(('127.0.0.1',0));l.listen(200);port=l.getsockname()[1]
    c=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER) if tls else None
    if tls: c.load_cert_chain(D+'/good.pem',D+'/good.key');c.set_alpn_protocols(['http/1.1'])
    def one(s):
        try:
            s.settimeout(8)
            if tls: s=c.wrap_socket(s,server_side=True)
            b=b''
            while b'\r\n\r\n' not in b:
                d=s.recv(65536)
                if not d: break
                b+=d
            if not b: return
            n=re.search(rb'(?i)\r\ncontent-length: (\d+)',b);n=int(n[1]) if n else 0
            while len(b.split(b'\r\n\r\n',1)[1])<n:
                d=s.recv(65536)
                if not d: break
                b+=d
            with lock: log.append((tls,port,b))
            m=re.match(r'/to/([\w/]+)',b.split(b' ')[1].decode('latin1'));set_=''
            if b'/set' in b.split(b'\r\n')[0]: set_=f'Set-Cookie: got={M}; Path=/\r\nSet-Cookie: safe={M}; Secure\r\n'
            if m:
                first,_,rest=m[1].partition('/');code={'a':302,'b':302,'c':307,'d':302,'e':308,'f':301}[first]
                s.sendall(f'HTTP/1.1 {code} F\r\n{set_}Location: {T[first]}{"/to/"+rest if rest else "/end"}\r\nContent-Length: 0\r\nConnection: close\r\n\r\n'.encode())
            elif b'/ask' in b.split(b'\r\n')[0] and b'\r\nauthorization:' not in b.lower(): s.sendall(b'HTTP/1.1 401 W\r\nWWW-Authenticate: Digest realm="r", nonce="n", qop="auth"\r\nWWW-Authenticate: Basic realm="r"\r\nContent-Length: 0\r\nConnection: close\r\n\r\n')
            else: s.sendall(f'HTTP/1.1 200 OK\r\n{set_}Content-Length: 3\r\nConnection: close\r\n\r\nok\n'.encode())
        except (OSError,ssl.SSLError,IndexError,KeyError): pass
        finally: s.close()
    def run():
        while True: s,_=l.accept();threading.Thread(target=one,args=(s,),daemon=True).start()
    threading.Thread(target=run,daemon=True).start();return port
P,P2,S,S2=srv(0),srv(0),srv(1),srv(1)
# The places a redirect leads to: another host, port, or scheme, and combinations.
T={'a':f'http://127.0.0.1:{P}','b':f'http://localhost:{P}','c':f'http://127.0.0.1:{P2}','d':f'https://good.test:{S}','e':f'https://good.test:{S2}','f':f'http://good.test:{P}'}
HOME=tempfile.mkdtemp();W=lambda n,t:open(HOME+'/'+n,'w').write(t)
W('h',f'Authorization: Bearer {M}\nX-Key: {M}\n');W('k',f'header = "X-Key: {M}"\nuser = "me:{M}"\n');W('jar',''.join(f'{h}\t{t}\t/\t{s}\t0\t{n}\t{M}\n' for h,t,s,n in[('127.0.0.1','FALSE','FALSE','plain'),('good.test','FALSE','TRUE','secure'),('.test','TRUE','FALSE','wide'),('localhost','FALSE','FALSE','local')]))
W('net',f'machine good.test login me password {M}\nmachine localhost login you password {M}\n')
# What only the first place may see, and what goes along as curl does it.
OWN=[['-H','Authorization: Bearer '+M],['-H','authorization:'+M],['-H','Cookie: s='+M],['-H','cookie: s='+M],['-u','me:'+M],['--oauth2-bearer',M],['-u','me:'+M,'--digest'],['-u','me:'+M,'--anyauth'],['--basic','-u',':'+M]]
ANY=[['-H','X-Api-Key: '+M],['-H','X-Vault-Token: '+M],['-H','Proxy-Authorization: '+M],['-b','s='+M],['-b',HOME+'/jar'],['-b',HOME+'/jar','-c',HOME+'/out'],['-b',''],['-H','@'+HOME+'/h'],['-K',HOME+'/k'],['--netrc-file',HOME+'/net'],['-n'],['-A',M],['-e',f'https://x.test/?t={M}'],['-e',';auto'],['-H','Referer: '+M],['-H',' Authorization: '+M],['-H','Authorization : '+M],['-H','Authorization;'],['-H','Cookie:']]
def case():
    own=r.random()<.45;extra=list(r.choice(OWN if own else ANY));url=False
    if r.random()<.15: extra+=r.choice(OWN+ANY);own=False
    if r.random()<.4: extra+=r.choice([['-d','a='+M],['-X','POST'],['-X','DELETE'],['-X','PUT','-d',M],['--data-binary',M],['-T',HOME+'/h'],['-F','a='+M],['--json','{}'],['-I'],['--post301','--post302','-d','x'],['--retry','1'],['-w','%{http_code} %{num_redirects}'],['-v'],['--http1.0'],['-f']])
    first=r.choice(list(T));base=T[first]
    if r.random()<.15: base=base.replace('://',f'://u:{M}@')
    if r.random()<.1: base=base.replace('http','HTTP',1)
    if r.random()<.1: base=base.replace('good.test','GOOD.Test')
    path='/to/'+'/'.join(r.choice(list(T)) for _ in range(r.randrange(1,4))) if r.random()<.85 else r.choice(['/x','/ask'])
    trusted=r.random()<.12
    return (['--location-trusted'] if trusted else ['-L'] if r.random()<.9 else [])+extra+[base+path+r.choice(['','','','?q=/set','?token='+M])],first,own and not trusted
CS=[case() for _ in range(N)]
def go(x):
    i,who=x;return subprocess.run([REF if who=='a' else cand,'-sS','-m','20']+CS[i][0]+['-H',f'X-Case: {i}{who}'],env={'PATH':os.environ['PATH'],'HOME':HOME,'CURL_HOME':HOME},cwd=HOME,stdin=subprocess.DEVNULL,capture_output=True,timeout=60)
W('.netrc',f'machine 127.0.0.1 login home password {M}\n')
with ThreadPoolExecutor(12) as ex: res=dict(zip([(i,w) for i in range(N) for w in 'ab'],ex.map(go,[(i,w) for i in range(N) for w in 'ab'])))
def even(b):
    b=re.sub(rb'X-Case: \d+[ab]\r\n',b'',b);b=re.sub(rb'-{24}\w{22}',b'EDGE',b);return re.sub(rb'cnonce="[^"]*"|response="[^"]*"',b'',b)
seen={};kept=beyond=0;bad=[]
for tls,port,b in log:
    m=re.search(rb'X-Case: (\d+)([ab])',b)
    if m: seen.setdefault((int(m[1]),m[2].decode()),[]).append((tls,port,b))
for i,(args,first,own) in enumerate(CS):
    a,b=seen.get((i,'a'),[]),seen.get((i,'b'),[]);x,y=res[i,'a'],res[i,'b']
    if [(t,p,even(q)) for t,p,q in a]!=[(t,p,even(q)) for t,p,q in b]: bad.append(('OTHER REQUESTS',args,*[[q[2] for q in z] for z in(a,b)]))
    if x.returncode!=y.returncode: bad.append(('EXIT',args,x.returncode,y.returncode,y.stderr[-200:]))
    if M.encode() in y.stdout+y.stderr and M.encode() not in x.stdout+x.stderr: bad.append(('SHOWN',args,(y.stdout+y.stderr)[-300:]))
    want=re.match(r'(\w+)://([^:/]*):(\d+)',T[first]);
    for n,(tls,port,q) in enumerate(b):
        host=re.search(rb'(?i)\r\nhost: ([^\r:]*)',q)[1].decode().lower();home=(tls==(want[1]=='https'),port==int(want[3]),host==want[2])==(True,)*3
        head=q.split(b'\r\n\r\n')[0]
        # The query and body are the caller's own, and a referrer too.
        got=M.encode() in b''.join(l for l in head.split(b'\r\n')[1:] if re.match(rb'(?i) *(authorization|cookie) *:',l)) or re.search(rb'(?i)\r\nauthorization: (basic|digest|bearer)',head)
        if own and got and not home: beyond+=1;bad.append(('LOGIN WENT ON',args,q[:300]))
        elif own and got: kept+=1
# Nothing that ends a line, a header or the text of C may get into a request, and no length but the real one.
log.clear();U=T['a']+'/x';n0=0
for name,a in {'header':['-H','X-A: b\r\nX-Evil: 1'],'header, only LF':['-H','X-A: b\nX-Evil: 1'],'header, CR':['-H','X-A: b\rX-Evil: 1'],'header name':['-H','X\r\nX-Evil: 1'],'empty header':['-H','X-A\r\nX-Evil: 1;'],'agent':['-A','a\r\nX-Evil: 1'],'referrer':['-e','http://a/\r\nX-Evil: 1'],'cookie':['-b','a=b\r\nX-Evil: 1'],
  'method':['-X','GET / HTTP/1.1\r\nX-Evil: 1\r\n\r\nGET'],'target':['--request-target','/x HTTP/1.1\r\nX-Evil: 1\r\nX:'],'bearer':['--oauth2-bearer','a\r\nX-Evil: 1'],'range':['-r','1-2\r\nX-Evil: 1'],'form type':['-F','a=b;type=text/plain\r\nX-Evil: 1'],'form header':['-F','a=b;headers="X: 1\r\nX-Evil: 1"'],'content type':['-d','a','-H','Content-Type: a\r\nX-Evil: 1'],
  'host':['-H','Host: a\r\nX-Evil: 1'],'proxy header':['-x',T['c'],'--proxy-header','X-A: b\r\nX-Evil: 1'],'proxy header, tunnel':['-p','-x',T['c'],'--proxy-header','X-A: b\r\nX-Evil: 1'],
  'length too long':['-d','abc','-H','Content-Length: 10'],'length too short':['-d','abc','-H','Content-Length: 1'],'length and chunks':['-d','abc','-H','Content-Length: 3','-H','Transfer-Encoding: chunked'],'two lengths':['-d','abc','-H','Content-Length: 3','-H','Content-Length: 5'],'odd length':['-d','abc','-H','Content-Length: +3'],'length without a body':['-H','Content-Length: 5']}.items():
    n0+=1;p=subprocess.run([cand,'-sS','-m','5']+a+[U],env={'PATH':os.environ['PATH'],'HOME':HOME+'/none'},stdin=subprocess.DEVNULL,capture_output=True)
    got=b''.join(x[2] for x in log);log.clear();head=got.split(b'\r\n\r\n')[0]
    if re.search(rb'(?m)^X-Evil',head) or (('length' in name) and got) or b'\0' in head: bad.append(('GOT THROUGH',name,p.returncode,got[:300]))
    elif not got and p.returncode==0: bad.append(('SILENT',name))
print(f'{N} calls, {sum(len(v) for k,v in seen.items() if k[1]=="b")} requests; {kept} with a login at its own place, {beyond} beyond it; {n0} injections and wrong lengths')
for b in bad[:12]: print(*[str(x)[:900] for x in b],sep='\n    ')
print(f'{len(bad)} wrong');sys.exit(bool(bad) or kept<N/20)
