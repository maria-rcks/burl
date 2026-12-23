"""Does the replacement connect like the original, near and far away? usage (root, throwaway machine): connect.py CANDIDATE
Names with several addresses, some silent or refusing, at round trips of 0 to 900 ms on the loopback device. Compared:
exit code, status, the address that won, connections each server saw, errors, whether the original was needed, and the time.
Every group of cases gets a network and a hosts file of its own, so they run at once and leave nothing behind."""
import http.server,os,re,socket,ssl,subprocess,sys,tempfile,threading,time
REF=os.environ.get('CURL','/usr/bin/curl')   # which curl to compare with; burl hands calls to the same one
os.environ['BURL_ORIGINAL']=REF
cand=os.path.realpath(sys.argv[1]);here=os.path.dirname(os.path.abspath(__file__));D='/tmp/burl-certs'
if 'GROUP' not in os.environ:
    subprocess.run(['sh',here+'/certs.sh',D],check=True)
    ps=[subprocess.Popen(['unshare','-n','-m',sys.executable]+sys.argv,env=dict(os.environ,GROUP=f'{r}:{k}'),stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True) for r in(0,150,230,450,900) for k in range(6)]
    ps.append(subprocess.Popen(['unshare','-n','-m',sys.executable]+sys.argv,env=dict(os.environ,GROUP='0:here'),stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True))
    out=[p.communicate()[0] for p in ps];n=b=0
    for o in out:
        l=o.splitlines()
        if not l or not l[-1].startswith('SUM'): print('GROUP FAILED',o[-500:]);b+=1;continue
        n+=int(l[-1].split()[1]);b+=int(l[-1].split()[2])
        if l[:-1]: print('\n'.join(l[:-1]))
    print(f'{n-b}/{n} connect alike');sys.exit(b>0)
RTT,GROUP=os.environ['GROUP'].split(':');RTT=int(RTT)
S=lambda c:subprocess.run(c,shell=True,check=False,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
S('ip link set lo up');open(f'/tmp/hosts.{os.getpid()}','w').write('127.0.0.1 localhost\n::1 localhost\n');subprocess.run(['mount','--bind',f'/tmp/hosts.{os.getpid()}','/etc/hosts'],check=True);seen=[];lock=threading.Lock()
class H(http.server.BaseHTTPRequestHandler):
    protocol_version='HTTP/1.1'
    def do_GET(s): s.send_response(200);s.send_header('Content-Length','3');s.end_headers();s.wfile.write(b'ok\n')
    def log_message(*a): pass
class T(http.server.ThreadingHTTPServer):
    daemon_threads=True;request_queue_size=50
    def __init__(s,ip,port,tls):
        s.address_family=socket.AF_INET6 if ':' in ip else socket.AF_INET;s.ip=ip;super().__init__((ip,port),H);s.ctx=None
        if tls: s.ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);s.ctx.load_cert_chain(D+'/good.pem',D+'/good.key')
    def server_bind(s):
        if s.address_family==socket.AF_INET6: s.socket.setsockopt(socket.IPPROTO_IPV6,socket.IPV6_V6ONLY,1)
        super().server_bind()
    def get_request(s):
        c,a=s.socket.accept()
        with lock: seen.append(s.ip)
        return c,a
    def finish_request(s,c,a):
        try:
            c.settimeout(8)
            if s.ctx: c=s.ctx.wrap_socket(c,server_side=True)
            super().finish_request(c,a)
        except OSError: pass
P=38111;Q=38112
for ip in ['127.0.0.21','127.0.0.22','::1']+['127.0.0.1']*(GROUP=='here'):
    for p,t in (P,0),(Q,1): threading.Thread(target=T(ip,p,t).serve_forever,daemon=True).start()
# .21 .22 and ::1 answer, .31 .32 stay silent, .41 refuses
names={'one':['127.0.0.21'],'silent1':['127.0.0.31'],'mixed':['127.0.0.31','fd00:dead::1','127.0.0.32','::1'],'two':['127.0.0.21','127.0.0.22'],'both':['127.0.0.21','::1'],'silent4':['127.0.0.31','::1'],'refused4':['127.0.0.41','::1'],'silentfirst':['127.0.0.31','127.0.0.21'],'refusedfirst':['127.0.0.41','127.0.0.21'],
 'silentall':['127.0.0.31','127.0.0.32'],'refusedall':['127.0.0.41','127.0.0.42'],'silentmix':['127.0.0.31','127.0.0.32','::1'],'no6':['127.0.0.21','fd00:dead::1'],'only6gone':['fd00:dead::1'],'silent4no6':['127.0.0.31','fd00:dead::1'],'six':['::1']}
E=dict(os.environ,HOME=tempfile.mkdtemp());E={k:x for k,x in E.items() if 'proxy' not in k.lower()}
def run(prog,args):
    seen.clear();w=E['HOME']+'/why'
    if os.path.exists(w): os.unlink(w)
    t=time.time();p=subprocess.run([prog]+args,env=dict(E,BURL_WHY=w),capture_output=True,timeout=60);t=time.time()-t;time.sleep(.05)
    e=re.sub(rb'after \d+ ms',b'after N ms',re.sub(rb'after \d+ milli',b'after N milli',p.stderr))
    return (p.returncode,p.stdout,e,sorted(set(seen)),len(seen)),t,(open(w).read().strip() if os.path.exists(w) else '')
bad=n=0
open('/etc/hosts','a').write(''.join(f'{ip} {k}.dial.test\n' for k,v in names.items() for ip in v)+'127.0.0.21 good.test\n')
for ip in '127.0.0.31','127.0.0.32': S(f'iptables -A OUTPUT -d {ip} -j DROP')
for ip in '127.0.0.41','127.0.0.42': S(f'iptables -A OUTPUT -d {ip} -p tcp -j REJECT --reject-with tcp-reset')
if RTT: subprocess.run(f'tc qdisc add dev lo root netem delay {RTT/2}ms',shell=True,check=True)
L=[(k,['--connect-timeout','3',f'http://{k}.dial.test:{P}/']) for k in names]+[('4 '+k,['-4','--connect-timeout','2',f'http://{k}.dial.test:{P}/']) for k in('both','no6')]+[('limit '+k,['-m','2',f'http://{k}.dial.test:{P}/']) for k in('silentfirst','silent4','one','silent1','silentall')]+[('tls',['-m','20',f'https://good.test:{Q}/']),('localhost',[f'http://localhost:{P}/'])]
for k,a in [] if GROUP=='here' else L[int(GROUP)::6]:
    a=['-sS','-o','/dev/null','-w','%{http_code} %{remote_ip} %{exitcode}']+a
    for again in range(2):
        (x,tx,_),(y,ty,why)=run(REF,a),run(cand,a)
        # Only a call that nobody answered may need the original, which then dials once more. Being faster is fine.
        ok=x==y and ty-tx<(.35 if x[0]==0 else tx+.35) and not(why and x[0]==0)
        if ok: break
    n+=1;bad+=not ok
    if not ok or '-v' in sys.argv: print('same' if ok else 'DIFF',f'{RTT} ms',k,x,round(tx,2),'|',y,round(ty,2),why)
if GROUP=='here':
    # Names meant for this machine. A name server here writes down what it's asked and answers 127.0.0.22 to everything.
    asked=[]
    def dns():
        u=socket.socket(socket.AF_INET,socket.SOCK_DGRAM);u.bind(('127.0.0.53',53))
        while 1:
            q,who=u.recvfrom(2000);i=12;name=[]
            while q[i]: name.append(q[i+1:i+1+q[i]].decode('latin1'));i+=1+q[i]
            kind=q[i+2]
            if name[0]=='silent': continue
            asked.append(('.'.join(name).lower(),{1:'A',28:'AAAA'}.get(kind,kind)))
            u.sendto(q[:2]+b'\x81\x80\0\1'+(b'\0\1' if kind==1 else b'\0\0')+b'\0\0\0\0'+q[12:i+5]+(b'\xc0\x0c\0\1\0\1\0\0\0\x3c\0\4\x7f\0\0\x16' if kind==1 else b''),who)
    threading.Thread(target=dns,daemon=True).start();d=E['HOME']
    for f,t in ('/etc/resolv.conf','nameserver 127.0.0.53\nnameserver 127.0.0.54\nnameserver 127.0.0.55\noptions timeout:2 attempts:1\n'),('/etc/nsswitch.conf','passwd: files\nhosts: files dns\n'),('/etc/gai.conf',''):
        os.path.exists(f) or open(f,'w').close();m=d+f.replace('/','_');open(m,'w').write(t);subprocess.run(['mount','--bind',m,f],check=True)
    open('/etc/hosts','a').write('::1 here6.test\n127.0.0.1 here4.test\n::1 here.test\n127.0.0.1 here.test\n')
    N=['here6.test','here4.test','here.test','HERE6.test','localhost','LOCALHOST','localhost.','a.localhost','far.test'];F=[[],['-4'],['-6']]
    L=[f+[f'http://{h}:{P}/'] for h in N for f in F]
    L+=[f+['--resolve',f'{h}:{P}:{to}',f'http://{h}:{P}/'] for h in('here6.test','localhost','far.test') for to in('127.0.0.21','[::1]','::1') for f in F]
    L+=[f+['--resolve',f'other.test:{P}:127.0.0.21',f'http://here6.test:{P}/'] for f in F]
    L+=[f+['--connect-to',f'{a}:{b}:',f'http://far.test:{P}/'] for a,b in((':','127.0.0.21'),(f'far.test:{P}','here6.test'),(f'far.test:{P}','localhost'),(f'other.test:{P}','127.0.0.21')) for f in F]
    alone=0
    for a in L:
        asked.clear();x,_,_=run(REF,['-sS','-m','9','-w','%{http_code} %{remote_ip}']+a);qa=sorted(asked)
        asked.clear();y,_,why=run(cand,['-sS','-m','9','-w','%{http_code} %{remote_ip}']+a);qb=sorted(asked)
        # Only far.test isn't in the hosts file. No question about another name may come from the replacement itself.
        # Since 8.20 curl asks for each kind of address by itself, and so asks DNS about a name that the hosts file has with
        # an IPv4 address only. burl doesn't: what is meant for this machine stays here.
        ok=x==y and (qa==qb or (not qb and not why and qa==[('here4.test','AAAA')])) and (why or all(q=='far.test' for q,_ in qb));n+=1;bad+=not ok;alone+=not why
        if not ok or '-v' in sys.argv: print('same' if ok else 'DIFF',' '.join(a),x,qa,'|',y,qb,why)
    # Time limits while the name server or the other side of a handshake stays silent.
    # The first name server has the full time, the later ones another, which shows without a limit.
    dead=[socket.socket(socket.AF_INET,socket.SOCK_DGRAM) for _ in range(2)];[s.bind((f'127.0.0.{54+i}',53)) for i,s in enumerate(dead)]
    mute=socket.socket();mute.bind(('127.0.0.1',0));mute.listen(99)
    for u in 'http://silent.test/',f'https://127.0.0.1:{mute.getsockname()[1]}/':
        for f in [[]]*('silent' in u)+[['-m','1'],['--connect-timeout','1'],['--connect-timeout','1','-m','2'],['--connect-timeout','2','-m','1']]:
            a=['-sS','-w','%{exitcode} %{errormsg}']+f+[u];(x,tx,_),(y,ty,why)=run(REF,a),run(cand,a);x,y=[(z[0],re.sub(rb'after \d+ m',b'after N m',z[1]),z[2]) for z in (x,y)]
            ok=x==y and abs(tx-ty)<.5 and not why;n+=1;bad+=not ok
            if not ok or '-v' in sys.argv: print('same' if ok else 'DIFF',' '.join(a),x,round(tx,2),'|',y,round(ty,2),why)
    if alone<len(L)//3: print('DIFF only',alone,'of',len(L),'done without the original');bad+=1
os.unlink(f'/tmp/hosts.{os.getpid()}');print('SUM',n,bad)
