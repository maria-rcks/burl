"""What a server sends too much of: does burl stop where curl does, and never take more than a fixed amount of memory?
usage (root, throwaway container, after certs.sh): limits.py CANDIDATE [-v]
Counts and sizes of headers, trailers, interim replies and redirects around curl's limits, over HTTP/1.1 and HTTP/2, and
servers that never stop. Compared: exit code, errors, output and what -D wrote."""
import os,re,socket,ssl,subprocess,sys,tempfile,threading,time
from concurrent.futures import ThreadPoolExecutor
REF=os.environ.get('CURL','/usr/bin/curl');os.environ['BURL_ORIGINAL']=REF
cand=os.path.realpath(sys.argv[1]);D='/tmp/burl-certs';subprocess.run(['sh',os.path.dirname(os.path.abspath(__file__))+'/certs.sh',D],check=True)
MOST=40  # MB
C1=b'Connection: close\r\n'
import hpack
class H2:
    """One reply, written frame by frame: lists of fields for heads, bytes for the body."""
    def __init__(s,blocks,forever=None): s.blocks=blocks;s.forever=forever
    def send(s,c,enc,sid):
        def block(f,end):
            b=enc.encode(f,huffman=False);p=[b[i:i+16000] for i in range(0,len(b),16000)] or [b'']
            for i,x in enumerate(p): c.sendall(frame(1 if i==0 else 9,(end if i==0 else 0)|(4 if i==len(p)-1 else 0),sid,x))
        for i,f in enumerate(s.blocks):
            if isinstance(f,bytes): c.sendall(frame(0,int(i==len(s.blocks)-1),sid,f))
            else: block(f,int(i==len(s.blocks)-1 and not s.forever))
        while s.forever: s.forever(c,block)
def requests(c):
    """The numbers of the streams that a client opens, one after the other."""
    b=b''
    while len(b)<24: b+=c.recv(65536)
    b=b[24:]
    while 1:
        while len(b)<9 or len(b)<9+int.from_bytes(b[:3],'big'):
            d=c.recv(65536)
            if not d: return
            b+=d
        n=int.from_bytes(b[:3],'big')
        if b[3]==1: yield int.from_bytes(b[5:9],'big')
        b=b[9+n:]
def frame(t,fl,sid,p): return len(p).to_bytes(3,'big')+bytes([t,fl])+sid.to_bytes(4,'big')+p
def serve(make,tls=False):
    """`make(n)` is reply number n: bytes, a generator of bytes, or an H2."""
    l=socket.socket();l.bind(('127.0.0.1',0));l.listen(50);n=[0]
    if tls: x=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);x.load_cert_chain(D+'/good.pem',D+'/good.key');x.set_alpn_protocols(['h2'])
    def one(c):
        try:
            c.settimeout(20)
            if tls: c=x.wrap_socket(c,server_side=True)
            if tls:
                enc=hpack.Encoder();c.sendall(frame(4,0,0,b''))
                for sid in requests(c): n[0]+=1;make(n[0]-1).send(c,enc,sid)
                return
            b=b''
            while 1:
                while b'\r\n\r\n' not in b:
                    d=c.recv(65536)
                    if not d: return
                    b+=d
                b=b.split(b'\r\n\r\n',1)[1];r=make(n[0]);n[0]+=1
                for p in [r] if isinstance(r,bytes) else r: c.sendall(p)
                if isinstance(r,bytes) and C1 in r: return
        except (OSError,ssl.SSLError): pass
        finally: c.close()
    def loop():
        while 1:
            try: c=l.accept()[0]
            except OSError: return
            threading.Thread(target=one,args=(c,),daemon=True).start()
    threading.Thread(target=loop,daemon=True).start();return l,('https://good.test:' if tls else 'http://127.0.0.1:')+f'{l.getsockname()[1]}/'
OK=b'HTTP/1.1 200 OK\r\n';CH=OK+C1+b'Transfer-Encoding: chunked\r\n\r\n2\r\nok\r\n0\r\n';CL=b'Content-Length: 2\r\n\r\nok'
fill=lambda total,line: b''.join(b'X: '+b'a'*(line-5)+b'\r\n' for _ in range(total//line))+(b'X: '+b'a'*(total%line-5)+b'\r\n' if total%line>5 else b'')
T=[]
def t(name,make,*args,tls=False): T.append((name,make,list(args),tls))
for n in 4996,4997,4998,4999,5000,5001: t(f'{n} headers',lambda k,n=n:OK+C1+b'A: b\r\n'*n+CL)
for n in range(307_195-2,307_204,1): t(f'a head of {n}',lambda k,n=n:OK+C1+fill(n-len(OK+C1)-21,4000)+CL)
for n in 102_396,102_397,102_398,102_399,102_400,102_401,102_402: t(f'a header of {n}',lambda k,n=n:OK+C1+b'X: '+b'a'*(n-5)+b'\r\n'+CL)
for n in 3,4990,4997,4998,4999,5000,6000: t(f'{n} trailers',lambda k,n=n:CH+b'A: b\r\n'*n+b'\r\n','-D','h')
t('headers and trailers, 5,000',lambda k:CH.replace(C1,C1+b'A: b\r\n'*2000)+b'A: b\r\n'*2998+b'\r\n');t('headers and trailers, 5,001',lambda k:CH.replace(C1,C1+b'A: b\r\n'*2000)+b'A: b\r\n'*2999+b'\r\n')
for n in range(4089,4100):
    for end in b'\r\n',b'\n': t(f'a trailer of {n}, {end}',lambda k,n=n,end=end:CH+b'X: '+b'a'*(n-3)+end+b'\r\n','-D','h')
t('a trailer that goes on',lambda k:CH+b'A: b\r\n c\r\n d\r\n\r\n','-D','h')
hop=lambda size,line=4000: b'HTTP/1.1 302 F\r\nLocation: /\r\nContent-Length: 0\r\n'+fill(size-51,line)+b'\r\n'
for hops,size in (20,307_000),(21,300_000),(23,250_000),(24,255_990),(24,256_010),(30,250_000): t(f'{hops} redirects of {size}',lambda k,h=hops,s=size:hop(s) if k<h else OK+C1+CL,'-L')
for hops,lines in (10,400),(10,498),(10,499),(10,600): t(f'{hops} redirects with {lines} headers',lambda k,h=hops,n=lines:b'HTTP/1.1 302 F\r\nLocation: /\r\n'+b'A: b\r\n'*(n-2)+b'Content-Length: 0\r\n\r\n' if k<h else OK+C1+CL,'-L')
t('large heads again and again, retried',lambda k:b'HTTP/1.1 503 F\r\nContent-Length: 0\r\n'+fill(300_000,4000)+b'\r\n','--retry','2','--retry-delay','1')
for n in 10,200,2999,3000,5001: t(f'{n} interim replies',lambda k,n=n:b'HTTP/1.1 100 C\r\n\r\n'*n+OK+C1+CL)
for n in 500,4999,5000: t(f'{n} headers in interim replies',lambda k,n=n:b'HTTP/1.1 103 E\r\nA: b\r\n\r\n'*n+OK+C1+CL)
S=[(b':status',b'200')]
for n in 10,1000,4998,4999,5000,5001: t(f'h2, {n} headers',lambda k,n=n:H2([S+[(b'a',b'b')]*n,b'ok']),tls=True);t(f'h2, {n} trailers',lambda k,n=n:H2([S,b'ok',[(b'a',b'b')]*n]),'-D','h',tls=True)
for n in 100,4000,4090,4096,16_000,40_000,60_000,65_000,65_500,65_535,65_536,66_000,80_000,102_400: t(f'h2, a header of {n}',lambda k,n=n:H2([S+[(b'a',b'b'*n)],b'ok']),tls=True);t(f'h2, a trailer of {n}',lambda k,n=n:H2([S,b'ok',[(b'a',b'b'*n)]]),'-D','h',tls=True)
for n in 5,14,15,16,17,40,80: t(f'h2, {n} headers of 4 KB',lambda k,n=n:H2([S+[(b'a%d'%i,b'b'*4000) for i in range(n)],b'ok']),tls=True)
for n in 10,1000,4999,5001: t(f'h2, {n} interim replies',lambda k,n=n:H2([[(b':status',b'103'),(b'a',b'b')]]*n+[S,b'ok']),tls=True)
t('h2, 30 redirects of 50 KB',lambda k:H2([[(b':status',b'302'),(b'location',b'/')]+[(b'a%d'%i,b'b'*4000) for i in range(12)]]) if k<30 else H2([S,b'ok']),'-L',tls=True)
def endless(first,block):
    def g():
        yield first
        while 1: yield block
    return lambda k:g()
long=b'X-T: '+b'a'*2000+b'\r\n'
for name,make in {'trailers':endless(CH,long*50),'short trailers':endless(CH,b'A: b\r\n'*5000),'a trailer':endless(CH+b'A: ',b'b'*65536),'trailers that go on':endless(CH+b'A: b\r\n',b' ccccccccc\r\n'*5000),'headers':endless(OK,long*50),'a header':endless(OK+b'A: ',b'b'*65536),'headers that go on':endless(OK+b'A: b\r\n',b' ccccccccc\r\n'*5000),'interim replies':endless(b'',b'HTTP/1.1 100 C\r\n\r\n'*3000),'a status line':endless(b'HTTP/1.1 200 ',b'x'*65536),'nothing but line ends':endless(b'',b'\r\n'*30000),'a chunk size':endless(OK+b'Transfer-Encoding: chunked\r\n\r\n',b'0'*65536),'a chunk extension':endless(OK+b'Transfer-Encoding: chunked\r\n\r\n2;',b'x'*65536),'bytes after a chunk':endless(OK+b'Transfer-Encoding: chunked\r\n\r\n2\r\nok',b'x'*65536),'a body':endless(OK+b'\r\n',b'x'*65536),'tiny chunks':endless(OK+b'Transfer-Encoding: chunked\r\n\r\n',b'1\r\nx\r\n'*10000)}.items(): t('endless: '+name,make,'-m','2','-D','/dev/null')
t('endless: redirects of 250 KB',lambda k:hop(250_000),'-L','--max-redirs','2000');t('endless: redirects, each to a longer place',lambda k:b'HTTP/1.1 302 F\r\nLocation: '+b'a'*20000+b'/\r\nContent-Length: 0\r\n\r\n','-L','--max-redirs','2000')
t('endless: h2 interim replies',lambda k:H2([],lambda c,b:b([(b':status',b'103'),(b'a',b'b'*3000)],0)),'-m','2',tls=True);t('endless: h2 empty data',lambda k:H2([S],lambda c,b:c.sendall(frame(0,0,1,b'')*500)),'-m','2',tls=True)
for n,f in ('pings',frame(6,0,0,b'12345678')),('settings',frame(4,0,0,b'')),('priorities',frame(2,0,1,b'\0\0\0\0\0')),('unknown frames',frame(200,0,0,b'x'*16000)),('windows',frame(8,0,0,b'\0\0\0\1')),('continuations',None),('padding',frame(0,8,1,b'\xff'+b'\0'*255)): t('endless: h2 '+n,lambda k,f=f:H2([S],(lambda c,b:c.sendall(f*300)) if f else (lambda c,b:(c.sendall(frame(1,0,1,b'\x88')),[c.sendall(frame(9,0,1,b'\0\1a\1b'*3000)) for _ in range(5000)]))),'-m','2',tls=True)
E=lambda b:re.sub(rb'(after|in) \d+ m',rb'\1 N m',re.sub(rb'with \d+ (out of \d+ )?bytes',b'with N bytes',b))
def run(prog,make,args,tls):
    l,u=serve(make,tls);d=tempfile.mkdtemp();o=os.open(d+'/out',os.O_CREAT|os.O_WRONLY);e=os.open(d+'/err',os.O_CREAT|os.O_WRONLY);endless='-m' in args
    p=subprocess.Popen(['sh','-c','ulimit -v 2000000; exec "$@"','_',prog,'-sS']+args+[u],cwd=d,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL if endless else o,stderr=e,env={'PATH':os.environ['PATH'],'HOME':d,'BURL_ORIGINAL':REF,'BURL_WHY':d+'/why'});most=0
    while p.poll() is None:
        try: most=max([most]+[int(x) for x in re.findall(r'VmHWM:\s+(\d+)',open(f'/proc/{p.pid}/status').read())])
        except OSError: pass
        time.sleep(.01)
    l.close();os.close(o);os.close(e);g=lambda f:open(f'{d}/{f}','rb').read() if os.path.exists(f'{d}/{f}') else b''
    res=(p.returncode,E(g('err')),g('out')[-99:],g('h')[-300:]),most/1024,g('why').decode().strip();subprocess.run(['rm','-rf',d]);return res
def case(x):
    name,make,args,tls=x
    for _ in range(2):
        a=run(REF,make,args,tls);b=run(cand,make,args,tls)
        if a[0]==b[0] or 'endless' in name: break
    return x,a,b
bad=0
with ThreadPoolExecutor(12) as ex:
    for (name,_,args,_),(a,am,_),(b,bm,why) in ex.map(case,T):
        # Where a flood never ends, both have to stop, and burl may do it sooner. Handed over, the memory is curl's.
        ok=(a==b or name.startswith('endless') and a[0] and b[0]) and (bm<MOST or bool(why));bad+=not ok
        if not ok or '-v' in sys.argv: print('same' if ok else 'DIFF',name,*args,'|',*[str(x)[:110] for x in a],f'{am:.0f} MB','|',*[str(x)[:110] for x in b],f'{bm:.0f} MB',why)
print(f'{len(T)-bad}/{len(T)} stop alike');sys.exit(bad>0)
