"""Options in every order and more than once: does burl count the one that curl counts?
usage (root, throwaway container): options.py CANDIDATE [CASES] [SEED] [-v]   About 30,000 cases a minute with 16 processors.
Calls are put together at random from everything that burl does itself, with values that are right, odd and wrong, each option
up to three times. Two servers at several addresses and one that stands for a proxy write down who was asked for what.
Compared: that, the exit code, output, errors and files."""
import collections,os,random,re,socket,subprocess,sys,tempfile,threading
REF=os.environ.get('CURL','/usr/bin/curl');cand=os.path.realpath(sys.argv[1]);N=int(sys.argv[2]) if len(sys.argv)>2 else 8000;seed=int(sys.argv[3]) if len(sys.argv)>3 else 1
if 'SHARD' not in os.environ:
    k=os.cpu_count();ps=[subprocess.Popen([sys.executable]+sys.argv,env={**os.environ,'SHARD':f'{i} {k}'},stdout=subprocess.PIPE) for i in range(k)];kinds={};tot=[0]*3;broken=0
    for p in ps:
        o=eval(p.communicate()[0] or 'None')
        if not o: broken+=1;continue
        tot=[a+b for a,b in zip(tot,o[0])]
        for key,(n,ex) in o[1].items(): a=kinds.setdefault(key,[0,ex]);a[0]+=n;a[1]=min(a[1],ex,key=lambda e:len(str(e[0])))
    for key,(n,ex) in sorted(kinds.items(),key=lambda x:-x[1][0])[:int(os.environ.get('SHOW','40'))]: print(n,*key,'|',*ex)
    few=tot[2]<tot[0]*.3
    if few: print('FAILED: burl did too few of them itself')
    if broken: print('FAILED:',broken,'parts of the test ended early')
    print(f'{tot[0]-tot[1]}/{tot[0]} the same, {tot[2]} without the original, {len(kinds)} kinds of difference, seed {seed}');sys.exit(tot[1]>0 or few or broken>0)
I,K=map(int,os.environ['SHARD'].split());r=random.Random(seed*1000+I);P=r.choice;asked=[]
# Mostly one of the first, which are right.
Q=lambda good,l: P(l[:good]) if r.random()<.9 else P(l)
def serve(ip,port,tag):
    l=socket.socket();l.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1);l.bind((ip,port));l.listen(50)
    def one(c):
        try:
            c.settimeout(5);b=b''
            while b'\r\n\r\n' not in b:
                d=c.recv(65536)
                if not d: return
                b+=d
            h=b.split(b'\r\n');asked.append((tag,h[0],sorted(x for x in h[1:] if x)));p=h[0].split(b' ')[1].split(b'?')[0]
            if p==b'/r': c.sendall(b'HTTP/1.1 302 F\r\nLocation: http://two.test:%d/after\r\nContent-Length: 3\r\nConnection: close\r\n\r\nmov'%A)
            elif p==b'/loop': c.sendall(b'HTTP/1.1 302 F\r\nLocation: /loop\r\nContent-Length: 0\r\nConnection: close\r\n\r\n')
            elif p==b'/404': c.sendall(b'HTTP/1.1 404 No\r\nContent-Length: 3\r\nConnection: close\r\n\r\nno\n')
            else: c.sendall(b'HTTP/1.1 200 OK\r\nContent-Type: a/b\r\nContent-Length: 5\r\nConnection: close\r\n\r\nfrom'+tag[:1].encode())
            c.shutdown(socket.SHUT_WR);c.recv(9)
        except OSError: pass
        finally: c.close()
    def run():
        while 1: threading.Thread(target=one,args=(l.accept()[0],),daemon=True).start()
    threading.Thread(target=run,daemon=True).start();return l.getsockname()[1]
A=serve('127.0.0.1',0,'1');serve('127.0.0.2',A,'2');serve('127.0.0.3',A,'3');X=serve('127.0.0.1',0,'proxy')
d=tempfile.mkdtemp(dir='/dev/shm');os.chdir(d);open('data','w').write('from=file\n')
HOSTS=['one.test','two.test','localhost','127.0.0.1','a.localhost']
RES=lambda:f'{P(HOSTS)}:{A}:127.0.0.{P("12399")}' if r.random()<.93 else P([f'-{P(HOSTS)}:{A}',f'+{P(HOSTS)}:{A}:127.0.0.2',f'*:{A}:127.0.0.3',f'one.test:{A}:127.0.0.1,127.0.0.2',f'one.test:{A}:[127.0.0.2]',f'ONE.test:{A}:127.0.0.2',f'one.test:80:127.0.0.9','bad','bad:1','a:b:c',f'one.test:{A}:',f'one.test:{A}:x',f'one.test:99999:127.0.0.1',':::',f'one.test:0{A}:127.0.0.2',''])
SEC=['5','5.5','0','x','','1x','-1','007','.5','5.','1e1',' 5'];CNT=['0','1','2','x','','-1','05','1x','+1',' 1']
O={'-S':None,'-f':None,'--fail-with-body':None,'-L':None,'-i':None,'-I':None,'-N':None,'-G':None,'-4':None,'-q':None,'--http1.1':None,'--path-as-is':None,'--no-progress-meter':None,'--retry-connrefused':None,'-O':None,
 '-o':lambda:Q(5,['f','g','sub/x','-','/dev/null','','f#1','-i']),'-D':lambda:Q(3,['h','k','-','/no/x','f','','%']),'-H':lambda:Q(10,['X-A: 1','X-A: 2','X-A:','X-A;','User-Agent: h','User-Agent:','Accept: x','Host: h.test','Referer: r','Cookie: h=1','X B: c','noc','','Range: bytes=1-2','@data']),'-A':lambda:Q(2,['ua','ub','','ü']),'-e':lambda:Q(2,['ra','rb','','r;auto']),'-r':lambda:Q(2,['0-1','1-2','','1','x','-1','0-1,3-4']),'-b':lambda:Q(1,['a=1','b=2','','data','a=1; b=2']),
 '-d':lambda:Q(3,['a=1','b','','@data','&','x y']),'--data-urlencode':lambda:Q(3,['a=ü','=b c','c d','','n@data']),'-m':lambda:Q(2,SEC),'--connect-timeout':lambda:Q(2,SEC),'--retry':lambda:Q(2,['0','0','x','','-1']),'--retry-delay':lambda:Q(3,CNT),'--retry-max-time':lambda:Q(3,CNT),'--max-redirs':lambda:Q(3,CNT+['50','-1','-2']),
 '--noproxy':lambda:Q(4,['*','*','*','other','','one.test','localhost,127.0.0.1','*,x',' *']),'--proto':lambda:Q(2,['=https','=http,https','=http','=https,http','https','-all','x','']),'--proto-redir':lambda:Q(2,['=https','=http,https','=http','x']),'--resolve':RES,'-X':lambda:Q(3,['GET','GET','GET','get','HEAD','']),'-w':lambda:Q(4,['%{http_code}\n','%{url_effective} %{num_redirects}\n','%{errormsg}|%{exitcode}\n','','%%{http_code}','%%%{foo}','%{foo}','a\\tb\\x','%{','%','%time{%Y}\n','%\\%{foo}','\\%{http_code}','%header{a}','@data','%{redirect_url}','%{remote_ip}','%{method} %{scheme}'])}
OFTEN=['--resolve','--noproxy','-L','-o','-H','-w','-m','--proto','--proto-redir','--max-redirs','-D','-G','-d']
LONG={'-S':'--show-error','-f':'--fail','-L':'--location','-o':'--output','-H':'--header','-m':'--max-time','-D':'--dump-header','-G':'--get','-i':'--include','-I':'--head','-A':'--user-agent','-w':'--write-out','-d':'--data','-e':'--referer','-r':'--range'}
def call():
    a=['-s','-m','9']
    for _ in range(P([1,2,2,3,3,4,5])):
        k=P(OFTEN) if r.random()<.6 else P(list(O))
        for _ in range(P([1,1,1,2,2,3])):
            v=O[k];n=LONG[k] if k in LONG and r.random()<.2 else k
            if v is None: a.insert(0 if r.random()<.3 else len(a),n)
            else:
                x=v();a+=[n+x] if x and len(n)==2 and r.random()<.2 else [n,x]
    u=f'http://{P(HOSTS)}:{A}{P(["/","/","/r","/r","/r","/404","/a/b?c","/loop","/x/..","/a/.","/a%2fb","","?q","/a#f"])}';a.insert(P([0,len(a),len(a)]),u)
    if '/' in u and any(x in a for x in('--resolve',)) or r.random()<.8: a+=['--resolve',f'one.test:{A}:127.0.0.1','--resolve',f'two.test:{A}:127.0.0.2'] if r.random()<.3 else []
    env={} if r.random()<.75 else {P(['http_proxy','http_proxy','all_proxy','HTTP_PROXY']):f'http://127.0.0.1:{X}',**({P(['no_proxy','NO_PROXY']):P(['*','one.test','127.0.0.1','localhost','x'])} if r.random()<.3 else {})}
    return a+['--max-redirs','4']*(('/loop' in u) and r.random()<.5),env
W=d+'/why'
def run(prog,a,env):
    asked.clear();before=set(os.listdir('.'));os.mkdir('sub')
    p=subprocess.run([prog]+a,executable=prog,stdin=subprocess.DEVNULL,capture_output=True,timeout=60,env={'PATH':'/usr/bin:/bin','HOME':d,'BURL_ORIGINAL':REF,'BURL_WHY':W,**env});why=''
    if os.path.exists(W): why=open(W).read().strip();os.unlink(W)
    files={}
    for top,_,fs in os.walk('.'):
        for f in fs:
            q=os.path.join(top,f)
            if q!='./data': files[q]=open(q,'rb').read();os.unlink(q)
    os.rmdir('sub');n=lambda b:re.sub(rb'(after|in) \d+ m',rb'\1 N m',b.replace(b'%d'%A,b'PORT').replace(b'%d'%X,b'PROXY'))
    return dict(asked=[(t,n(l),[n(x) for x in h]) for t,l,h in asked],rc=p.returncode,out=n(p.stdout),err=n(p.stderr),files={n(k.encode()):n(v) for k,v in files.items()}),why
tot=[0]*3;kinds={};names=lambda a:' '.join(sorted({x for x in a if x in O or x in LONG.values()}))
for _ in range(N//K):
    a,env=call()
    for _ in range(2):
        (x,_w),(y,why)=run(REF,a,env),run(cand,a,env);diff=[k for k in x if x[k]!=y[k]]
        # Handed over after a redirect, the first server is asked again.
        again=why and diff==['asked'] and y['asked'][-len(x['asked']):]==x['asked'];
        if not diff or again: break
    tot[0]+=1;tot[2]+=not why
    if diff and not again:
        tot[1]+=1;e=lambda b:re.sub(rb"[^ -~]|'[^']*'|\d+",b'*',b)[:80].decode()
        key=(f"{x['rc']}>{y['rc']}",','.join(diff),e(x['err'])+' > '+e(y['err']) if x['err']!=y['err'] else '','handed over' if why else '');z=kinds.setdefault(key,[0,(['x']*99,)]);z[0]+=1
        s=[v.replace(str(A),'PORT') for v in a]
        if len(str(s))<len(str(z[1][0])): z[1]=(s,env,{k:(str(x[k])[:260],str(y[k])[:260]) for k in diff if k!='rc'})
subprocess.run(['rm','-rf',d]);print(repr((tot,{k:tuple(v) for k,v in kinds.items()})))
