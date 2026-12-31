"""Fuzz a curl replacement with broken replies, against the original. usage: fuzz.py CANDIDATE [SECONDS] [SEED] [-v]
HTTP/1.1 in clear and HTTP/2 over TLS (needs python3-h2 and certs.sh). Runs on 24 processes."""
import sys,os,random,socket,ssl,subprocess,threading,time,tempfile,shutil,re
REF=os.environ.get('CURL','/usr/bin/curl')   # which curl to compare with
cand=os.path.realpath(sys.argv[1]);secs=float(sys.argv[2]) if len(sys.argv)>2 else 40;seed=int(sys.argv[3]) if len(sys.argv)>3 else 1
D='/tmp/burl-certs';here=os.path.dirname(os.path.abspath(__file__))
if os.environ.get('SHARD') is None:
    subprocess.run(['sh',here+'/certs.sh',D],check=True)
    ps=[subprocess.Popen([sys.executable]+sys.argv,env={**os.environ,'SHARD':str(i)},stdout=subprocess.PIPE,text=True) for i in range(24)]
    out=[p.communicate()[0] for p in ps];n=same=again=crash=0;seen={}
    for t in out:
        for l in t.splitlines():
            if l.startswith('SUM'): a=l.split();n+=int(a[1]);same+=int(a[2]);again+=int(a[3]);crash+=int(a[4])
            else: k=l.split('|')[0];seen.setdefault(k,[]).append(l)
    for k,v in sorted(seen.items(),key=lambda x:-len(x[1])): print(len(v),v[0][:900])
    print(f'{n} cases, {same} identical, {again} of them by asking the server again, {crash} crashes');sys.exit(same<n or crash>0)
import hpack
r=random.Random(seed*1000+int(os.environ['SHARD']))
H1=[b'HTTP/1.1 200 OK\r\nContent-Length: 5\r\nContent-Type: a/b\r\n\r\nhello',b'HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n5\r\nhello\r\n3;x=y\r\nabc\r\n0\r\nT: v\r\n\r\n',b'HTTP/1.0 200 OK\r\n\r\nclose',
 b'HTTP/1.1 100 Continue\r\n\r\nHTTP/1.1 404 Not Found\r\nContent-Length: 3\r\n\r\nno\n',b'HTTP/1.1 302 Found\r\nLocation: /next?a=b\r\nContent-Length: 0\r\n\r\n',b'HTTP/1.1 204 No Content\r\nConnection: close\r\nX: y\r\n\r\n',b'HTTP/1.1 503 Busy\r\nRetry-After: 1\r\nContent-Length: 1\r\n\r\nx']
TOK=[b'\r\n',b'\n',b'\r',b'\r\n\r\n',b':',b' ',b'\t',b'\0',b'\xff',b'0',b'-1',b'99999999999999999999',b'ffffffffffffffff',b'7fffffffffffffff',b'HTTP/1.1 ',b'HTTP/2 ',b'Content-Length: 3\r\n',b'Content-Length: ',b'Transfer-Encoding: chunked\r\n',b'Transfer-Encoding: gzip, chunked\r\n',b'Location: //x/\r\n',b'Location: http://[::1',b'Location: ..\r\n',b'Connection: keep-alive\r\n',b'chunked',b'\x80',b'%',b'\xc3\xa9',b'101',b'000',b'999',b'Set-Cookie: a=b\r\n',b';']
def mut(b):
    b=bytearray(b)
    for _ in range(r.choice([0,1,1,2,3,6])):
        i=r.randrange(len(b)+1);k=r.randrange(6)
        if k==0 and b: b[min(i,len(b)-1)]=r.randrange(256)
        elif k==1: b[i:i]=r.choice(TOK)
        elif k==2: del b[i:i+r.choice([1,2,5,20])]
        elif k==3: b[i:i+r.randrange(1,8)]=r.choice(TOK)
        elif k==4: j=r.randrange(len(b)+1);b[i:i]=b[j:j+r.randrange(1,30)]
        else: del b[i:]
        if not b: b=bytearray(b'x')
    return bytes(b)
def frame(t,f,s,p): return len(p).to_bytes(3,'big')+bytes([t,f])+s.to_bytes(4,'big')+p
def h2():
    e=hpack.Encoder();st=r.choice(['200','200','200','404','302','204','103','100','abc','99','503']);h=[(':status',st)]
    for _ in range(r.randrange(4)): h.append(r.choice([('content-length',r.choice(['5','3','0','-1','x','5'])),('content-type','a/b'),('location','/n'),('x-a','b'*r.randrange(200)),('Upper','x'),('x y','z'),('connection','close'),('transfer-encoding','chunked'),(':path','/'),('x','a\0b'),('x','a\r\nb'),(':status','200'),('','v')]))
    hb=e.encode(h);F=[frame(4,0,0,r.choice([b'',b'\0\3\0\0\0\1',b'\0\5\0\0\0\1'])),frame(4,1,0,b'')]
    if r.random()<.2: F.append(frame(1,4,1,hpack.Encoder().encode([(':status','103'),('link','x')])))
    end=r.random()<.15
    if r.random()<.2: c=r.randrange(len(hb)+1);F+=[frame(1,int(end),1,hb[:c]),frame(9,4,1,hb[c:])]
    else: F.append(frame(1,4|int(end),1,hb))
    d=b'hello';
    for _ in range(r.randrange(3)): F.append(r.choice([frame(0,0,1,d[:3]),frame(0,8,1,bytes([2])+d+b'\0\0'),frame(0,8,1,bytes([200])+d),frame(6,0,0,b'12345678'),frame(6,0,0,b'1'),frame(8,0,0,b'\0\0\0\1'),frame(8,0,1,b'\0\0\0\0'),frame(3,0,1,r.choice([0,1,2,7,8,11,13,99]).to_bytes(4,'big')),frame(7,0,0,r.choice([0,1,2**31-1]).to_bytes(4,'big')+r.randrange(14).to_bytes(4,'big')),frame(5,4,1,b'\0\0\0\2'+hb),frame(99,1,1,b'zz'),frame(0,0,3,b'x'),frame(0,0,0,b'x'),frame(1,5,1,hpack.Encoder().encode([('x-t','v')]))]))
    F.append(frame(0,1,1,r.choice([d,d,d[:2],b'',b'x'*20000])))
    if r.random()<.25: F[r.randrange(2,len(F))]=mut(F[-1])
    return b''.join(F)
# Harsher ones: every kind of frame, headers that aren't allowed, blocks in many parts, and connections that stop anywhere.
def raw(h):
    out=b''
    for n,v in h: n=n.encode() if isinstance(n,str) else n; v=v.encode() if isinstance(v,str) else v; out+=b'\x00'+hl(len(n))+n+hl(len(v))+v
    return out
def hl(n,b=7,f=0):
    m=(1<<b)-1
    if n<m: return bytes([f|n])
    o=[f|m]; n-=m
    while n>127: o.append(n&127|128); n>>=7
    return bytes(o+[n])
NM=[':status',':status',':path',':foo','content-length','content-type','x-a','x','te','upgrade','keep-alive','proxy-connection','connection','transfer-encoding','host','X','x y','','x\0y',b'\xff','location','set-cookie','trailer','content-encoding','date','a'*300,':']
VL=['200','404','100','103','101','204','304','5','3','0','05','+5','','a','a b',' a ','\t','a\0b','a\nb',b'\xff\xfe','\x7f','trailers','TRAILERS','gzip','/n','x-t','v'*300,'99999999999999999999','9223372036854775807']
def block():
    k=r.random(); h=[(':status',r.choice(['200','200','200','200','404','302','204','304','103','100','101','20','2000','abc','']))] if r.random()<.93 else []
    for _ in range(r.choice([0,0,1,1,2,4])): h.append((r.choice(NM[4:12]) if r.random()<.6 else r.choice(NM),r.choice(VL)))
    if r.random()<.1: r.shuffle(h)
    b=raw(h) if k<.5 else enc([(n if isinstance(n,bytes) else n.encode(),v if isinstance(v,bytes) else v.encode()) for n,v in h])
    q=r.random()
    if q<.05: b=r.choice([b'\x20',b'\x3f\xe1\x1f',b'\x3f\xe2\x1f',b'\x3f\x00'])+b
    elif q<.08: b+=r.choice([b'\x20',b'\x80',b'\xff\x80\x80\x80\x80\x01',b'\xbe',b'\xbf',b'\xc4',b'\x00',b'\x40',b'\x00\x81',b'\x00\x81\xff\x01a',b'\x00\x01x\x7f\xff\xff\x03'])
    elif q<.12 and b: b=b[:r.randrange(len(b))]
    return b
def enc(h):
    global E
    return E.encode(h,huffman=r.random()<.7)
def h2x():
    global E
    E=hpack.Encoder(); F=[]
    if r.random()<.95: F.append(frame(4,r.choice([0]*12+[1,255]),r.choice([0]*20+[1]),r.choice([b'']*6+[b'\0\3\0\0\0\1',b'\0\2\0\0\0\0',b'\0\2\0\0\0\1',b'\0\4\x80\0\0\0',b'\0\4\x7f\xff\xff\xff',b'\0\5\0\0\x40\0',b'\0\5\0\0\0\1',b'\0\1\0\0\0\0',b'\0\x08\0\0\0\1'*2,b'\0\x08\0\0\0\2',b'\0\x09\0\0\0\1',b'\0\x09\0\0\0\3',b'\0\x63\0\0\0\1',b'\0\3\0\0\0\1'*32,b'\0\3\0\0\0\1'*33,b'\0\3\0'])))
    if r.random()<.93: F.append(frame(4,1,0,b''))
    def headers(end,id_=1):
        b=block(); pre=b''; post=b''; fl=0
        if r.random()<.15: n=r.choice([0,1,5,200]); pre=bytes([n]); post=bytes(r.choice([n,n,n,0,3])); fl|=8
        if r.random()<.12: pre+=r.choice([b'\0\0\0\0\x10',b'\0\0\0\1\x10']); fl|=32
        if r.random()<.05: fl|=r.choice([2,16,64,128])
        k=r.random()
        if k<.2:
            n=r.choice([1,1,2,3,7,8,9]); c=sorted(r.randrange(len(b)+1) for _ in range(n)); parts=[b[x:y] for x,y in zip([0]+c,c+[len(b)])]
            F.append(frame(1,fl|int(end),id_,pre+parts[0]+post))
            for i,p in enumerate(parts[1:]):
                if r.random()<.04: F.append(r.choice([frame(6,0,0,b'12345678'),frame(0,0,1,b'x'),frame(9,4,3,b'')]))
                F.append(frame(9,4 if i==n-1 and r.random()<.95 else 0,id_,p))
        else: F.append(frame(1,fl|(4 if r.random()<.97 else 0)|int(end),id_,pre+b+post))
    if r.random()<.15: F.append(frame(1,4|int(r.random()<.1),1,raw([(':status',r.choice(['100','103','102','199'])),('link','x')])))
    if r.random()<.95: headers(r.random()<.12)
    d=b'hello'
    for _ in range(r.choice([0,0,1,1,2,3])):
        F.append(r.choice([lambda:frame(0,0,1,d[:r.randrange(6)]),lambda:frame(0,8,1,r.choice([b'\2'+d+b'\0\0',b'\xc8'+d,b'',b'\0',b'\5'+d])),lambda:frame(0,1,1,d),lambda:frame(0,r.choice([0,1]),r.choice([0,2,3]),b'x'),
          lambda:frame(3,r.choice([0,255]),r.choice([1,1,1,0,2,3]),r.choice([0,0,1,2,5,7,7,8,11,13,99,2**32-1]).to_bytes(4,'big')),lambda:frame(3,0,1,b'\0\0\0'),
          lambda:frame(6,r.choice([0,1]),r.choice([0,0,0,1]),r.choice([b'12345678',b'12345678',b'1'])),lambda:frame(7,0,r.choice([0,0,0,0,1]),r.choice([0,1,1,2,3,2**31-1]).to_bytes(4,'big')+r.randrange(16).to_bytes(4,'big')+r.choice([b'',b'why',b'a\0b'])),lambda:frame(7,0,0,b'\0\0'),
          lambda:frame(8,0,r.choice([0,1,1,2,3]),r.choice([0,1,1,65535,2**31-1,2**31]).to_bytes(4,'big')),lambda:frame(8,0,0,b''),lambda:frame(2,0,r.choice([1,1,0,3]),r.choice([b'\0\0\0\0\1',b'\0\0\0\1\1',b'\0'])),
          lambda:frame(4,0,0,r.choice([b'',b'\0\4\0\0\0\0',b'\0\x09\0\0\0\1'])),lambda:frame(4,1,0,b''),lambda:frame(5,r.choice([0,4,4,12]),r.choice([1,1,0,3]),r.choice([b'\0\0\0\2',b'\0\0\0\3',b'\0\0'])+raw([(':method','GET'),(':path','/x'),(':scheme','http'),(':authority','a')])),
          lambda:frame(9,4,1,b''),lambda:frame(r.choice([10,12,16,99]),r.choice([0,255]),r.choice([0,1,3]),r.choice([b'',b'zz',b'\0\0abc'])),lambda:frame(1,5,1,raw([('x-t','v')])),lambda:frame(1,4,1,raw([('x-t','v')])),lambda:frame(1,5,1,raw([('x-t','v'),('content-length','5')]))])())
        if r.random()<.04: headers(r.random()<.5,r.choice([1,1,3,2,0]))
    k=r.random()
    if k<.75: F.append(frame(0,1,1,r.choice([d,d,d,d[:3],b'',b'x'*16384,b'x'*20000])))
    elif k<.85: F.append(frame(3,0,1,r.choice([0,0,2,7,8]).to_bytes(4,'big')))
    if r.random()<.2: j=r.randrange(len(F)); F[j]=mut(F[j])
    b=b''.join(F)
    return b if r.random()<.95 else b[:r.randrange(len(b)+1)]
class S:
    def __init__(s,tls):
        s.tls=tls;s.l=socket.socket();s.l.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1);s.l.bind(('127.0.0.1',0));s.l.listen(9);s.p=s.l.getsockname()[1];s.reply=b'';s.n=0
        if tls: s.c=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);s.c.load_cert_chain(D+'/good.pem',D+'/good.key');s.c.set_alpn_protocols(['h2'])
        threading.Thread(target=s.run,daemon=True).start()
    def run(s):
        while True: c,_=s.l.accept();threading.Thread(target=s.one,args=(c,),daemon=True).start()
    def one(s,c):
        try:
            c.settimeout(3)
            if s.tls:
                c=s.c.wrap_socket(c,server_side=True);b=b''
                while len(b)<60: x=c.recv(9999);b+=x;assert x
                s.n+=1;c.sendall(s.reply);time.sleep(.02)
                try: c.settimeout(.15);[c.recv(9999) for _ in range(3)]
                except OSError: pass
                c.unwrap()
            else:
                b=b''
                while b'\r\n\r\n' not in b: x=c.recv(9999);b+=x;assert x
                s.n+=1;a=s.reply if b.split(b' ')[1]==b'/' else b'HTTP/1.1 200 OK\r\nContent-Length: 4\r\n\r\nnext'
                c.sendall(a);c.shutdown(socket.SHUT_WR);c.recv(9)
        except (OSError,AssertionError,ssl.SSLError): pass
        finally: c.close()

A,B=S(False),S(True);d=tempfile.mkdtemp();env={'PATH':os.environ['PATH'],'HOME':d}
W='%{http_code} %{size_download} %{content_type} %{exitcode} %{num_redirects} %{url_effective}'
def run(p,a,s):
    s.n=0;[os.unlink(f'{d}/{f}') for f in os.listdir(d)]
    q=subprocess.run([p]+a,cwd=d,env=env,capture_output=True,stdin=subprocess.DEVNULL,timeout=30)
    return (q.returncode,q.stdout,re.sub(rb'OpenSSL/3[.\d]+',b'',q.stderr),{f:open(f'{d}/{f}','rb').read() for f in os.listdir(d)}),'',s.n
n=same=again=crash=0;t0=time.time()
while time.time()-t0<secs:
    tls=r.random()<.45;s=B if tls else A;s.reply=(h2x() if r.random()<.6 else h2()) if tls else mut(r.choice(H1))
    u=f'https://good.test:{s.p}/' if tls else f'http://127.0.0.1:{s.p}/'
    a=r.choice([['-sS'],['-sSi'],['-sS','-w',W],['-fsS','-o','o','-w',W],['-sSI'],['-sSL','-w',W],['-sSD','h','-o','o']])+['-m','4',u]
    x,_,nx=run(REF,a,s);y,w,ny=run(cand,a,s);n+=1
    if x!=y: x,_,nx=run(REF,a,s);y,w,ny=run(cand,a,s)
    if y[0] in(101,-11,-6,134,139): crash+=1;print('CRASH',y[0],'|',a[:-1],s.reply,y[2][:200])
    if x==y: same+=1;again+=ny>nx
    else:
        f=[i for i in range(4) if x[i]!=y[i]];print(f"{'h2' if tls else 'h1'} {x[0]}->{y[0]} {'out ' if 1 in f else ''}{'files ' if 3 in f else ''}{x[2][:60]} => {y[2][:60]}|",a[:-3],'REPLY',s.reply[:260],'WHY',w,'\n'[:0],'ORIG',x[1][:120],x[3],'OURS',y[1][:120],y[3])
print('SUM',n,same,again,crash);shutil.rmtree(d)
