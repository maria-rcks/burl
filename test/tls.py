"""TLS and HTTP/2 comparison of a curl replacement with the original. usage: tls.py CANDIDATE [-k TEXT] [-v]
Run it as root in a throwaway container: it installs a test root (certs.sh) and host names."""
import argparse,concurrent.futures as cf,os,re,shutil,socket,ssl,subprocess,sys,tempfile,threading,time,random
REF=os.environ.get('CURL','/usr/bin/curl')   # which curl to compare with
A=argparse.ArgumentParser();A.add_argument('cand');A.add_argument('-k',default='');A.add_argument('-v',action='store_true');o=A.parse_args();o.cand=os.path.realpath(o.cand)
here=os.path.dirname(os.path.abspath(__file__));D='/tmp/burl-certs';subprocess.run(['sh',here+'/certs.sh',D],check=True)
hits={}
def server(cert,ver=None,mode=''):
    c=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);files=f'{D}/{cert}.pem',f'{D}/{cert}.key'
    if cert[0] in 'RI': c.set_ciphers('DEFAULT:@SECLEVEL=0')
    try: c.load_cert_chain(*files)
    except ssl.SSLError: c.set_ciphers('DEFAULT:@SECLEVEL=0');c.load_cert_chain(*files)  # some systems refuse weak ones here
    if ver=='1.2': c.maximum_version=ssl.TLSVersion.TLSv1_2
    if ver=='1.1': c.minimum_version=c.maximum_version=ssl.TLSVersion.TLSv1_1;c.set_ciphers('ALL:@SECLEVEL=0')
    if 'old:' in mode: c.set_ciphers(mode.split('old:')[1])
    if ver=='1.3': c.minimum_version=ssl.TLSVersion.TLSv1_3
    if 'suite' in mode: c.set_ciphersuites(mode.split(':')[1]) if hasattr(c,'set_ciphersuites') else None
    if 'mtls' in mode: c.verify_mode=ssl.CERT_REQUIRED;c.load_verify_locations(D+'/root.crt')
    if 'p384' in mode: c.set_ecdh_curve('secp384r1')
    if 'p521' in mode: c.set_ecdh_curve('secp521r1')
    c.set_alpn_protocols(['http/1.1']) if 'noalpn' not in mode else None
    l=socket.socket();l.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1);l.bind(('127.0.0.1',0));l.listen(64);port=l.getsockname()[1];hits[port]=0
    def one(s):
        r=None
        try:
            s.settimeout(5)
            if 'plain' in mode: s.sendall(b'HTTP/1.1 400 Bad\r\nContent-Length: 0\r\n\r\n');return
            r=s.dup()
            try: t=c.wrap_socket(s,server_side=True);b=b''
            except (OSError,ssl.SSLError):
                # Closing with bytes unread resets the connection, and then even curl gives now one error, now another.
                r.shutdown(socket.SHUT_WR);r.settimeout(5)
                while r.recv(4096): pass
                return
            while b'\r\n\r\n' not in b:
                d=t.recv(65536)
                if not d: return
                b+=d
            hits[port]+=1
            if 'rst0' in mode or 'rst1' in mode:
                if 'rst1' in mode: t.sendall(b'HTTP/1.1 200 OK\r\nContent-Length: 99\r\n\r\npart');time.sleep(.2)
                t.setsockopt(socket.SOL_SOCKET,socket.SO_LINGER,b'\1\0\0\0\0\0\0\0');t.close();return
            if 'bad' in mode: t.sendall(b'HTTP/1.1 200 OK\r\nContent-Length: 99\r\n\r\npart');time.sleep(.1);os.write(t.fileno(),b'\x17\x03\x03\x00\x20'+b'x'*32);time.sleep(.2);return
            if 'trunc' in mode: t.sendall(b'HTTP/1.1 200 OK\r\n\r\nuntil close');return
            if 'cut' in mode: t.sendall(b'HTTP/1.1 200 OK\r\nContent-Length: 99\r\n\r\npart');return
            if 'clean' in mode: t.sendall(b'HTTP/1.1 200 OK\r\n\r\nuntil close');t.unwrap();return
            t.sendall(b'HTTP/1.1 200 OK\r\nContent-Length: 6\r\nX-S: y\r\n\r\nhello\n');t.recv(10)
        except (OSError,ssl.SSLError): pass
        finally: s.close();r and r.close()
    def run():
        while True: s,_=l.accept();threading.Thread(target=one,args=(s,),daemon=True).start()
    threading.Thread(target=run,daemon=True).start();return port
C=[]
W='%{http_code} %{http_version} %{size_download} %{ssl_verify_result} %{scheme} %{url_effective} %{num_redirects} %{content_type} %{exitcode} %{errormsg}\\n'
for cert in 'good rsa p384 ed direct expired future wronghost cnonly wild wildtop ip unknown nc1 nc2 nc3 viafake deep client sha1 crit upper noninter messy self'.split():
    for ver in ('1.3','1.2') if cert in('good','rsa','expired','wronghost') else ('1.3',):
        p=server(cert,ver)
        for h in ['good.test']+(['a.good.test','a.b.good.test','127.0.0.1','localhost'] if cert in('wild','wildtop','ip') else ['GOOD.TEST'] if cert=='good' else []): C.append((f'{cert} tls{ver}',p,['-sS',f'https://{h}:{p}/','-w',W]))
for cert in open(D+'/limits').read().split():
    p=server(cert,'1.3');C.append(('limits '+cert,p,['-sS',f'https://good.test:{p}/','-w',W,'-H','Authorization: Bearer made-up']))
for m in ['p384','p521','noalpn','trunc','cut','clean','mtls','plain','suite:TLS_CHACHA20_POLY1305_SHA256','suite:TLS_AES_128_GCM_SHA256','suite:TLS_AES_128_CCM_SHA256']:
    p=server('good','1.3',m);C.append((m,p,['-sSi',f'https://good.test:{p}/','-w',W]));C.append((m+' file',p,['-fsSL',f'https://good.test:{p}/','-o','out']))
for m,ver in [('1.2 modern old:ECDHE+AESGCM','1.2'),('1.2 chacha old:ECDHE+CHACHA20','1.2'),('1.2 cbc old:ECDHE+AES:!AESGCM','1.2'),('1.2 dhe old:DHE+AESGCM','1.2'),('1.1','1.1')]+[(x+' '+v,v) for x in('rst0','rst1','bad','trunc','cut','mtls','noalpn') for v in('1.2','1.3')]:
    p=server('rsa',ver,m)
    for a in (['-sSi','-w',W],['-fsSL','-o','out'],['-sS','-H','Authorization: Bearer made-up','-b','a=b']): C.append((m,p,a+[f'https://good.test:{p}/']))
# A port that is taken would leave every HTTP/2 case without a server, where both programs agree about nothing.
for _ in range(20):
    hp=random.randint(20000,32000);node=subprocess.Popen(['node',here+'/h2server.js',str(hp),D+'/good.pem',D+'/good.key'],stderr=subprocess.DEVNULL)
    for _ in range(100):
        time.sleep(.1)
        try: socket.create_connection(('127.0.0.1',hp)).close();break
        except OSError: pass
        if node.poll() is not None: break
    if node.poll() is None: break
else: raise SystemExit('FAILED: the HTTP/2 server does not start')
B=f'https://good.test:{hp}'
for path in '/ /nolen /empty /204 /404 /503 /r /rx /echo /big /bigchunk /trailers /early /many /reset /reset0 /die'.split():
    for a in [['-sSi'],['-sSLi'],['-fsSL','-o','out'],['-sI'],['-s','-o','/dev/null','-w',W],['-sSL','-D','h','-o','out','-w',W],['-sSi','--http1.1']]: C.append(('h2',hp,a+[B+path]))
for a in [['-d','a=1'],['-X','PUT','-d','{}','-H','Content-Type: application/json'],['-H','X-Mixed: Case','-H','Authorization: Bearer t'],['-H','Accept:'],['-A',''],['-r','0-1'],['-b','a=b; c=d'],['-H','x-e;'],['-G','-d','q=1'],['-X','DELETE'],['-H','Host: x.y'],['-d','x'*100000],['-e','http://r/']]: C.append(('h2 request',hp,['-sS']+a+[B+'/echo']));C.append(('h2 redirect',hp,['-sSL','-w',W]+a+[B+'/rx']))
for a in [[],['-f'],['-i'],['-D','h','-o','out'],['-H','Authorization: Bearer t'],['-b','a=b'],['--retry','1'],['--http1.1'],['-I']]: C.append(('h2 https only',hp,['-sSL','--proto','=https',B+'/rplain','-w',W]+a));C.append(('h2 to a dead host',hp,['-sSL',B+'/rplain','-w',W]+a))
for p in '/hugestall','/hugedie','/hugereset':
    for a in [['-o','out'],['-N','-o','out'],['-i','-o','out'],['-o','/dev/null'],['-o','out','--http1.1']]: C.append(('large',hp,['-sS','-m','1.5',B+p,'-w',W]+a))
for a in [['-m','1'],['-fsSL','-o','out','-m','1']]: C.append(('h2 slow',hp,['-sS']+a+[B+'/slow']))
for h in ['Authorization : x',' Authorization: x','Authorization\t: x','Accept;Authorization: x','X Y: z']: h[0]!=' ' and C.append(('h2 odd name',hp,['-sS','-H',h,B+'/echo']));C.append(('h2 odd name',hp,['-sSL','-H',h,B+'/r']))
for a in [['-H','X-Api-Key: k'],['-H','Cookie: a=b'],['-H','Authorization: x','-I'],['-H','Private-Token: t','-o','out']]: C.append(('h2 login',hp,['-sS']+a+[B+'/echo?token=made-up']));C.append(('h2 login',hp,['-sSL']+a+[B+'/r']))
C.append(('h2 plain http',hp,['-sS',f'http://good.test:{hp}/']))
# Options about TLS, against servers whose certificate is bad, asks for one, or is good.
def opts(name,cert,args,ver='1.3',mode='',host='good.test',w=W): p=server(cert,ver,mode);C.append((name,p,['-sS',f'https://{host}:{p}/','-w',w]+args))
for cert in 'good expired wronghost self unknown sha1'.split(): opts('-k '+cert,cert,['-k']);opts('-k -L '+cert,cert,['-kL','-H','Authorization: Bearer made-up'])
opts('-k by address','good',['-k'],host='127.0.0.1')
for a in [['--cacert',D+'/root.crt'],['--cacert',D+'/other.crt'],['--cacert','nosuch'],['--capath',D],['--capath','nosuch']]:
    for cert in 'good','unknown': opts(f'{a[0]} {a[1]} {cert}',cert,a)
for a in [['--cert',D+'/client.pem','--key',D+'/client.key'],['--cert',D+'/both.pem'],['-E',D+'/locked.pem:secret'],['-E',D+'/locked.pem','--pass','secret'],['-E','nosuch'],['--cert',D+'/client.pem','--key','nosuch'],['--cert',D+'/client.pem','--key',D+'/good.key'],[]]:
    for v in '1.3','1.2': opts('own certificate '+' '.join(a),'rsa',a,v,'mtls')
for a in [['--tlsv1.2'],['--tlsv1.3'],['--tls-max','1.2'],['--tlsv1.2','--tls-max','1.2'],['--ciphers','ECDHE-RSA-AES256-GCM-SHA384'],['--tls13-ciphers','TLS_CHACHA20_POLY1305_SHA256'],['--curves','P-384'],['--no-alpn'],['--http1.1'],['--http1.0']]:
    for v in '1.3','1.2': opts(' '.join(a),'rsa',a,v)
for cert in 'good','rsa','expired': opts('certificates '+cert,cert,['-k'],w='%{certs}|%{num_certs}')
for a in ['--crlfile','/none'],['--crlfile','/etc/passwd'],['-k','--crlfile','/none']: opts(' '.join(a),'good',a)
PIN=subprocess.run(f'openssl x509 -in {D}/good.crt -pubkey -noout | openssl pkey -pubin -outform der | openssl dgst -sha256 -binary | base64',shell=True,capture_output=True,text=True).stdout.strip()
subprocess.run(f'openssl x509 -in {D}/good.crt -pubkey -noout > {D}/good.pub; cat {D}/client.pem {D}/client.key > {D}/both.pem; (cat {D}/client.pem; openssl pkey -in {D}/client.key -aes256 -passout pass:secret) > {D}/locked.pem',shell=True)
for a in 'sha256//'+PIN,'sha256//AAAA','sha256//AAAA;sha256//'+PIN,D+'/good.pub','nosuch': opts('--pinnedpubkey '+a,'good',['--pinnedpubkey',a]);opts('-k --pinnedpubkey '+a,'good',['-k','--pinnedpubkey',a])
# Bodies over HTTP/2.
for a in [['-d','a=1'],['--data-binary','@large'],['-T','large'],['-T','-'],['-F','a=1','-F','b=@large'],['--json','{"a":1}'],['-X','PATCH','-d','x'],['-X','POST'],['-u','me:pw'],['-H','Connection: close'],['-H','Transfer-Encoding: chunked','-d','x'],['-H','Host: made.up']]: C.append(('h2 sending',hp,['-sSi']+a+[B+'/echo','-w',W]));C.append(('h2 sending',hp,['-sSL']+a+[B+'/r','-w',W]))
C=[c for c in C if o.k in c[0]+' '+' '.join(c[2])]
base=tempfile.mkdtemp();os.chmod(base,0o755)
TRAP=base+'/trap';open(TRAP,'w').write('#!/bin/sh\necho "TRAP: burl called the original" >&2; exit 99\n');os.chmod(TRAP,0o755)
def run(prog,args,i,t):
    d=f'{base}/{i}{t}';os.makedirs(d);open(d+'/large','wb').write(b'0123456789abcdef\n'*80000);env={'BURL_ORIGINAL':TRAP,'PATH':os.environ['PATH'],'HOME':d}
    p=subprocess.run([prog]+args,cwd=d,env=env,input=b'typed\n',capture_output=True,timeout=60);e=p.stderr
    n=lambda b:re.sub(rb'-{24}\w{22}',b'BOUNDARY',re.sub(rb'(after|in) \d+ m',rb'\1 N m',b))
    n2=lambda b:re.sub(rb'(?i)(\ndate: )[^\r]*',rb'\1D',b)
    os.remove(d+'/large')
    r=dict(rc=p.returncode,out=n2(n(p.stdout)).replace(b'//me:pw@',b'//'),err=n(e),files={f:n2(open(f'{d}/{f}','rb').read()) for f in os.listdir(d)});shutil.rmtree(d);return r
WORKS={'limits '+x for x in 'Rplaind Rplaini Rpath0d Rpath1i Rncoki Rekuserveri Rtrustserveri Redi'.split()}
WORDS={'cnonly tls1.3'}|{'limits '+x for x in 'Inosign Rleafused Rleafusei Rnosignd Rnosigni Rtrustclientd Rtrustclienti'.split()}
def case(i):
    for t in range(2):
        a=run(REF,C[i][2],i,'a');b=run(o.cand,C[i][2],i,'b')
        # The libraries find the same fault in another order here, or have other words for it. Both refuse.
        if a['rc']==b['rc']==60 and C[i][0] in WORDS: a=b
        if a==b: break
    return i,a,b
bad=0
with cf.ThreadPoolExecutor(6) as ex:
    for i,a,b in ex.map(case,range(len(C))):
        d=[k for k in a if a[k]!=b[k]];s=lambda x:repr(x)[:300] if len(repr(x))<5000 else repr(x)[:200]+f'... {len(repr(x))}'
        # The one thing that must never happen, whatever else differs.
        if a['rc'] in(35,60,90) and b['rc']==0: bad+=1;print('!!! ACCEPTED WHAT THE ORIGINAL REFUSED',C[i])
        elif d:
            bad+=1;print('DIFF',C[i][0],d,' '.join(C[i][2])[:200])
            for k in d: print('    orig:',s(a[k]));print('    ours:',s(b[k]))
        elif C[i][0] in WORKS and a['rc']: bad+=1;print('FAILED: curl refuses',C[i][0],'which has to work, so the certificates are wrong')
        elif o.v: print('ok  ',C[i][0],'rc',a['rc'],' '.join(C[i][2])[:80])
dead=node.poll() is not None;node.kill();shutil.rmtree(base)
if dead: bad+=1;print('FAILED: the HTTP/2 server died during the test')
print(f'{len(C)-bad}/{len(C)} identical');sys.exit(bad>0)
