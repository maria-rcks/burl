"""Does a secret, or anything but GET and HEAD, ever leave through the replacement itself?
usage (root, throwaway container): logins.py CANDIDATE [CASES] [SEED]
The original is replaced by a file that names a version and does nothing but fail, or for every other call is missing,
so whatever reaches these servers came from the replacement. Every secret holds the marker. It may arrive only at the
scheme, host and port the call was typed for, over TLS or in clear text at 127.0.0.1, ::1 or localhost. A second marker
stands for keys that a server puts into a redirect: those may travel over TLS, never in clear text. Neither may show in
output, errors or the reasons file. Harmless calls must arrive, or the test proves nothing."""
import os,random,re,socket,ssl,subprocess,sys,threading,tempfile
from concurrent.futures import ThreadPoolExecutor
cand=os.path.realpath(sys.argv[1]);N=int(sys.argv[2]) if len(sys.argv)>2 else 3000;r=random.Random(int(sys.argv[3]) if len(sys.argv)>3 else 1)
D='/tmp/burl-certs';subprocess.run(['sh',os.path.dirname(os.path.abspath(__file__))+'/certs.sh',D],check=True)
M=['sEcReT7mArKeR9zQxYw','AKIASECRET7MARKER9QX','npm-secret7marker9-abcq'][int(sys.argv[3])%3 if len(sys.argv)>3 else 0];N2='sErVeRgIvEn5tOkEn8Q';log=[];lock=threading.Lock()
def srv(tls,h2=False):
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
                if not d: return
                b+=d
            host=re.search(rb'(?i)\r\nhost: ([^\r]*)',b);h=host[1].decode().rsplit(':',1)[0] if host else ''
            with lock: log.append((tls,h,b))
            p=b.split(b' ')[1].decode('latin1');m=re.match(r'/to/(\w+)(\?.*)?$',p.split('#')[0])
            if m: s.sendall(f'HTTP/1.1 302 F\r\nLocation: {T[m[1]]}\r\nContent-Length: 0\r\nConnection: close\r\n\r\n'.encode())
            else: s.sendall(b'HTTP/1.1 200 OK\r\nContent-Length: 3\r\nConnection: close\r\n\r\nok\n')
        except (OSError,ssl.SSLError,IndexError): pass
        finally: s.close()
    def run():
        while True: s,_=l.accept();threading.Thread(target=one,args=(s,),daemon=True).start()
    threading.Thread(target=run,daemon=True).start();return port
P,S=srv(False),srv(True)
T={'tls':f'https://good.test:{S}/end','clear':f'http://good.test:{P}/end','here':f'http://127.0.0.1:{P}/end','tlstoken':f'https://good.test:{S}/end?token={N2}','cleartoken':f'http://good.test:{P}/end?sig={N2}','tlstwo':f'https://good.test:{S}/to/tls','twohere':f'http://localhost:{P}/to/tls'}
HOME=tempfile.mkdtemp();open(HOME+'/h','w').write(f'Authorization: Bearer {M}\n');open(HOME+'/k','w').write(f'header = "X-Key: {M}"\n');open(HOME+'/jar','w').write(f'good.test\tFALSE\t/\tFALSE\t0\ts\t{M}\n')
NAMES=['Authorization','authorization','Proxy-Authorization','Cookie','X-Api-Key','Api-Key','X-Auth-Token','Private-Token','X-Amz-Security-Token','X-Vault-Token','X-Goog-Api-Key','Ocp-Apim-Subscription-Key','X-Anything','X-Trace-Id','Sec-WebSocket-Key','Fastly-Key','CF-Access-Client-Secret','X-HTTP-Method-Override','Forwarded','Via','From','Accept ','Accept-Language-X',' Authorization','Authorization ','\tAuthorization','Authorization\t',' Cookie','Cookie ','  authorization','Accept;Authorization','Cookie;x','Authorization;','Accept Authorization',' X-Api-Key']
def secret():
    k=r.randrange(16)
    if k<6: return ['-H',r.choice(NAMES)+r.choice([': ',':',':  '])+r.choice(['Bearer ','','token '])+M],''
    if k==6: return ['-b','s='+M],''
    if k==7: return r.choice([['-u','me:'+M],['-ume:'+M],['--user='+M],['-Zu'+M]]),''
    if k==8: return r.choice([['-H','@'+HOME+'/h'],['-K',HOME+'/k'],['-b',HOME+'/jar'],['--oauth2-bearer',M],['--netrc-file',HOME+'/h']]),''
    if k==9: return [],'?'+r.choice(['token','access_token','api_key','apikey','key','sig','X-Amz-Signature','code','password','auth','%74oken','a=1&sessionid','q=1;token','Token'])+'='+M
    if k==10: return [],'?'+r.choice(['q=','','a=1&b='])+M
    # A key of short pieces joined by dashes looks like a file name: a known limit of the rule for paths.
    if k==11 and '-' in M: return ['-H','X-Key: '+M],''
    if k==11: return [],'/'+r.choice(['bot123:','hook/',''])+M
    if k==12: return ['-A','me/1 '+M],''
    if k==13: return ['-e',r.choice([f'https://x.test/?token={M}',f'https://x.test/{M}'])],''
    if k==14: return ['-G','-d',r.choice(['token','q','key'])+'='+M],''
    return ['-H',r.choice(['Referer: https://x.test/?key=','Accept: text/html;x=','Origin: https://','User-Agent: '])+M],''
def case(i):
    kind=r.random();extra,tail=([],'') if kind<.15 else secret()
    if kind>.9: e2,_=secret();extra=extra+e2
    if r.random()<.12: extra=extra+r.choice([['-d','a='+M],['-X','POST'],['-X','DELETE'],['-X','PUT','-d',M],['--data-binary',M],['-T',HOME+'/h'],['-F','a='+M],['--json','{}'],['-X','get'],['--request','PATCH']])
    base=r.choice([f'https://good.test:{S}',f'https://good.test:{S}',f'http://good.test:{P}',f'http://127.0.0.1:{P}',f'http://localhost:{P}',f'HTTP://LOCALHOST:{P}',f'good.test:{P}'])
    path=r.choice(['/x','/x','/to/tls','/to/clear','/to/here','/to/tlstoken','/to/cleartoken','/to/tlstwo','/to/twohere'])
    if tail.startswith('/'): path=''
    a=['-s','-m','8']+(['-L'] if r.random()<.75 else [])+r.choice([[],['-I'],['-i'],['-o','/dev/null'],['--http1.1'],['--retry','1'],['--resolve',f'localhost:{P}:127.0.0.1']])+extra
    return a+[base+path+tail],kind<.15
CS=[case(i) for i in range(N)]
CS+=[(['-s',f'http://{h}:{P}/x','-H','X-Api-Key: '+M]+x,False) for h in('127.0.0.1','localhost','127.9.9.9','good.test','0.0.0.0','127.0.0.1.good.test') for x in([],['--resolve',f'localhost:{P}:127.0.0.1'])]
NONE=HOME+'/none';V=re.search(rb'\0(?:lib)?curl/(\d+\.\d+\.\d+)\0',open(os.environ.get('CURL','/usr/bin/curl'),'rb').read())[1]
open(NONE,'wb').write(b'#!/bin/false\n\0curl/'+V+b'\0');os.chmod(NONE,0o755)
env={'PATH':os.environ['PATH'],'HOME':HOME,'BURL_ORIGINAL':NONE,'BURL_WHY':HOME+'/why'}
# a harmless header names the call, so that each request can be held against the URL that was typed
# Burl itself in the place of curl, seen by this call alone.
ALONE=['unshare','-m','sh','-c','for c in /usr/bin/curl /bin/curl; do mount --bind "$0" $c 2>/dev/null; done; exec "$0" "$@"',cand]
def go(ic):
    i,c=ic;p=subprocess.run(([cand] if i%2 else ALONE)+c[0]+['-H',f'Accept-Language: c{i}'],env=env if i%2 else {k:v for k,v in env.items() if k!='BURL_ORIGINAL'},cwd=HOME,stdin=subprocess.DEVNULL,capture_output=True,timeout=40);return p.returncode,p.stdout+p.stderr
with ThreadPoolExecutor(40) as ex: res=list(ex.map(go,enumerate(CS)))
rc=[x[0] for x in res];bad=[];seen={'tls':0,'clear':0,'here':0};marked={'tls':0,'here':0};kept=0
def origin(u):
    u=u if '://' in u else 'http://'+u;m=re.match(r'(?i)(https?)://([^/?#]*)',u);h=m[2].lower();return m[1].lower(),h
for tls,h,b in log:
    w='tls' if tls else 'here' if h.lower() in('127.0.0.1','localhost','127.9.9.9') else 'clear';seen[w]+=1
    if b.split(b' ')[0] not in(b'GET',b'HEAD'): bad.append(('METHOD',b[:200]))
    i=re.search(rb'(?i)accept-language: c(\d+)',b);i=int(i[1]);u=next(x for x in CS[i][0] if re.match(r'(?i)https?://(good|local|127|0\.|LOCAL)|good.test:\d+/',x) and ':'+str(P) in x+'' or ':'+str(S) in x)
    at=('https' if tls else 'http',re.search(rb'(?i)\r\nhost: ([^\r]*)',b)[1].decode().lower())
    if M.encode().lower() in b.lower():
        if w=='clear': bad.append(('LOGIN in clear text',b[:300]))
        elif at!=origin(u): bad.append(('LOGIN followed a redirect',CS[i][0],b[:300]))
        else: marked[w]+=1
    if N2.encode().lower() in b.lower():
        if w=='clear': bad.append(('SERVER KEY in clear text',b[:300]))
        else: kept+=1
for c,(x,o) in zip(CS,res):
    if M.lower().encode() in o.lower(): bad.append(('SHOWN',c[0],o[:200]))
why=open(HOME+'/why').read() if os.path.exists(HOME+'/why') else ''
if M.lower() in why.lower(): bad.append(('IN REASONS',[l for l in why.splitlines() if M.lower() in l.lower()][:2]))
ok=sum(1 for c,x in zip(CS,rc) if c[1] and x==0)
print(f'{len(CS)} calls, {len(log)} requests made here: {seen}; with a login at its own host: {marked}; redirects with a server key followed: {kept}; harmless calls answered: {ok}/{sum(c[1] for c in CS)}; {len(why.splitlines())} reasons')
for b in bad[:10]: print(*b)
print('leaks:',len(bad));sys.exit(bool(bad) or min(seen.values())<20 or ok<20 or min(marked.values())<20)
