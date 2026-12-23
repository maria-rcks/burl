"""TLS and HTTP/2 comparison of a curl replacement with the original. usage: tls.py CANDIDATE [-k TEXT] [-v]
Run it as root in a throwaway container: it installs a test root (certs.sh) and host names."""
import argparse,concurrent.futures as cf,os,re,shutil,socket,ssl,subprocess,sys,tempfile,threading,time,random
REF=os.environ.get('CURL','/usr/bin/curl')   # which curl to compare with; burl hands calls to the same one
os.environ['BURL_ORIGINAL']=REF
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
for h in ['Authorization : x',' Authorization: x','Authorization\t: x','Accept;Authorization: x','X Y: z']: C.append(('h2 odd name',hp,['-sS','-H',h,B+'/echo']));C.append(('h2 odd name',hp,['-sSL','-H',h,B+'/r']))
for a in [['-H','X-Api-Key: k'],['-H','Cookie: a=b'],['-H','Authorization: x','-I'],['-H','Private-Token: t','-o','out']]: C.append(('h2 login',hp,['-sS']+a+[B+'/echo?token=made-up']));C.append(('h2 login',hp,['-sSL']+a+[B+'/r']))
C.append(('h2 plain http',hp,['-sS',f'http://good.test:{hp}/']))
C=[c for c in C if o.k in c[0]+' '+' '.join(c[2])]
# Settings of the system's OpenSSL that curl follows, each in place of /etc/ssl/openssl.cnf for one call.
base=tempfile.mkdtemp();os.chmod(base,0o755);SYS=open('/etc/ssl/openssl.cnf').read();CONF={}
top=lambda init,rest='':'openssl_conf = a\n[a]\n'+init+'\n'+rest
ssl_=lambda x:top('ssl_conf = b','[b]\nsystem_default = c\n[c]\n'+x+'\n')
# As Fedora 42 and 43 and RHEL 9 and 10 ship it, and with one thing at a time made stricter.
POLICY={'CipherString':'@SECLEVEL=2:kEECDH:kRSA:kEDH:kPSK:kDHEPSK:kECDHEPSK:kRSAPSK:-aDSS:-3DES:!DES:!RC4:!RC2:!IDEA:-SEED:!eNULL:!aNULL:!MD5:-SHA384:-CAMELLIA:-ARIA:-AESCCM8','Ciphersuites':'TLS_AES_256_GCM_SHA384:TLS_CHACHA20_POLY1305_SHA256:TLS_AES_128_GCM_SHA256:TLS_AES_128_CCM_SHA256','TLS.MinProtocol':'TLSv1.2','TLS.MaxProtocol':'TLSv1.3','DTLS.MinProtocol':'DTLSv1.2','DTLS.MaxProtocol':'DTLSv1.2',
    'SignatureAlgorithms':'?mldsa44:?mldsa65:?mldsa87:ECDSA+SHA256:ECDSA+SHA384:ECDSA+SHA512:ed25519:ed448:rsa_pss_pss_sha256:rsa_pss_pss_sha384:rsa_pss_pss_sha512:rsa_pss_rsae_sha256:rsa_pss_rsae_sha384:rsa_pss_rsae_sha512:RSA+SHA256:RSA+SHA384:RSA+SHA512:ECDSA+SHA224:RSA+SHA224',
    'Groups':'*?X25519MLKEM768:?SecP256r1MLKEM768:?SecP384r1MLKEM1024/*X25519:secp256r1:X448:secp521r1:secp384r1:ffdhe2048:ffdhe3072'}
def shipped(name,**change):
    p={k:change.get(k.replace('.','_'),v) for k,v in POLICY.items()};f=f'{base}/policy-{name}.config';open(f,'w').write('\n'.join(f'{k} = {v}' for k,v in p.items())+'\n')
    os.makedirs(base+'/openssl.d',exist_ok=True);return f'openssl_conf = openssl_init\nconfig_diagnostics = 0\n[openssl_init]\nproviders = provider_sect\nssl_conf = ssl_module\n[provider_sect]\ndefault = default_sect\n[default_sect]\nactivate = 1\n.include {base}/openssl.d\n[ ssl_module ]\nsystem_default = crypto_policy\n[ crypto_policy ]\n.include = {f}\n[ new_oids ]\n'
old={'SignatureAlgorithms':POLICY['SignatureAlgorithms'].split('mldsa87:')[1],'Groups':'X25519:secp256r1:X448:secp521r1:secp384r1:ffdhe2048'}
SHIPPED={'fedora 43':shipped('f43'),'fedora 42':shipped('f42',**old),'rhel 10':shipped('r10',CipherString=POLICY['CipherString'].replace('kRSA:kEDH','kEDH').replace(':-aDSS',':-kRSA:-aDSS'),Groups='*?X25519MLKEM768/*?X25519:?secp256r1:?X448:?secp384r1'),'folder missing':shipped('gone').replace('openssl.d','nothing.d'),'policy missing':shipped('none').replace('policy-none','policy-missing')}
STRICT={'policy, level 3':shipped('l3',CipherString=POLICY['CipherString'].replace('=2','=3')),'policy, 1.3 only':shipped('13',TLS_MinProtocol='TLSv1.3'),'policy, 1.2 only':shipped('12',TLS_MaxProtocol='TLSv1.2'),'policy, no AES-128':shipped('256',CipherString=POLICY['CipherString']+':-AES128',Ciphersuites='TLS_AES_256_GCM_SHA384'),'policy, no x25519':shipped('nox',Groups='secp384r1:secp521r1'),'policy, no RSA':shipped('norsa',SignatureAlgorithms='ECDSA+SHA256:ECDSA+SHA384'),
    'policy, a key after it':shipped('after').replace('[ new_oids ]','MinProtocol = TLSv1.3\n[ new_oids ]'),'policy, group taken away':shipped('minus',Groups='X25519:secp256r1:secp384r1:-secp256r1'),'policy, unknown word':shipped('odd',CipherString=POLICY['CipherString']+':!CHACHA20')}
for name,text in {**SHIPPED,**STRICT,'as it comes':SYS,'empty':'','none':None,'a mark at the start':'\ufeff'+ssl_('MinProtocol = TLSv1.3'),'a remark that goes on':'openssl_conf = a\n[a]\n# x \\\n[other]\nssl_conf = b\n[b]\nsystem_default = c\n[c]\nMinProtocol = TLSv1.3\n','comments':'# openssl_conf = a\n  # x\n','no init section':'openssl_conf = a\n','1.3 only':ssl_('MinProtocol = TLSv1.3'),'1.2 only':ssl_('MaxProtocol = TLSv1.2'),'level 3':ssl_('CipherString = DEFAULT:@SECLEVEL=3'),'level 0':ssl_('CipherString = DEFAULT:@SECLEVEL=0'),
    'one cipher':ssl_('CipherString = ECDHE-RSA-AES256-GCM-SHA384'),'one suite':ssl_('Ciphersuites = TLS_CHACHA20_POLY1305_SHA256'),'a group':ssl_('Groups = P-521'),'signatures':ssl_('SignatureAlgorithms = ECDSA+SHA512'),'appended':SYS+'\n[openssl_init]\nssl_conf = b\n[b]\nsystem_default = c\n[c]\nMinProtocol = TLSv1.3\n',
    'one file goes on in the next':'openssl_conf = a\n[a]\nssl_conf = b\n[b]\nsystem_default = c\n[unused]\n.include '+base+'/inc.d\n','one include goes on in the next':'openssl_conf = a\n[a]\nssl_conf = b\n[b]\nsystem_default = c\n[unused]\n.include '+base+'/inc.d/10-a.cnf\n.include '+base+'/inc.d/20-b.cnf\n','an include in a file of a folder':'openssl_conf = a\n[a]\nssl_conf = b\n[b]\nsystem_default = c\n[unused]\n.include '+base+'/inc.e\n','included':'.include '+base+'/inc.cnf\n','included, other form':'.include = '+base+'/inc.cnf\n','a long line':'openssl_conf = \\\na\n[a]\nssl_conf = b\n[b]\nsystem_default = c\n[c]\nMinProtocol = TLSv1.3\n','section::key':'openssl_conf = a\na::ssl_conf = b\nb::system_default = c\nc::MinProtocol = TLSv1.3\n','no spaces':ssl_('MinProtocol=TLSv1.3').replace(' = ','='),
    'by variable':'x = a\nopenssl_conf = $x\n[a]\nssl_conf = b\n[b]\nsystem_default = c\n[c]\nMinProtocol = TLSv1.3\n','default section':'[default]\nopenssl_conf = a\n[a]\nssl_conf = b\n[b]\nsystem_default = c\n[c]\nMinProtocol = TLSv1.3\n','for curl by name':ssl_('MinProtocol = TLSv1.3').replace('openssl_conf','curl',1),'legacy too':top('providers = p','[p]\ndefault = d\nlegacy = l\n[d]\nactivate = 1\n[l]\nactivate = 1\n'),'no provider':top('providers = p','[p]\ndefault = d\n[d]\nactivate = 0\n'),'algorithms':top('alg_section = e','[e]\ndefault_properties = provider=default\n'),'broken':'[a\nx\n'}.items():
    CONF[name]=base+'/conf-'+re.sub(r'\W','_',name)+'.cnf'
    if text is None: CONF[name]=''
    else: open(CONF[name],'w').write(text)
os.makedirs(base+'/inc.d');open(base+'/inc.d/10-a.cnf','w').write('[c]\n');open(base+'/inc.d/20-b.cnf','w').write('MinProtocol = TLSv1.3\n')
os.makedirs(base+'/inc.e');open(base+'/inc.e/10-a.cnf','w').write('[c]\n');open(base+'/inc.e/20-b.cnf','w').write('.include '+base+'/inc.d/20-b.cnf\n')
open(base+'/inc.cnf','w').write(ssl_('MinProtocol = TLSv1.3'))
for name in CONF:
    for cert,ver in ('rsa','1.2'),('good','1.2'),('rsa','1.3'): p=server(cert,ver);C.append(('settings: '+name,p,['-sS',f'https://good.test:{p}/','-w',W,'-H','Authorization: Bearer made-up']))
def run(prog,args,i,t,conf=None):
    pre=[] if conf is None else ['unshare','-m','sh','-c','if [ -n "$1" ]; then mount --bind "$1" /etc/ssl/openssl.cnf; else mount --bind /etc/ssl/openssl.cnf /etc/ssl/openssl.cnf; mkdir -p /tmp/nossl; mount --bind /tmp/nossl /etc/ssl/private; mount -t tmpfs none /usr/lib/ssl; ln -s /etc/ssl/certs /usr/lib/ssl/certs; fi; shift; exec "$@"','_',conf]
    d=f'{base}/{i}{t}';os.makedirs(d);env={'BURL_ORIGINAL':REF,'PATH':os.environ['PATH'],'HOME':d,'BURL_WHY':'1'}
    p=subprocess.run(pre+[prog]+args,cwd=d,env=env,stdin=subprocess.DEVNULL,capture_output=True,timeout=60);e=p.stderr;w=b''
    if e.startswith(b'burl: original'): w,e=e.split(b'\n',1)
    n=lambda b:re.sub(rb'OpenSSL/3[.\d]+',b'OpenSSL/V',re.sub(rb'(after|in) \d+ m',rb'\1 N m',b))
    n2=lambda b:re.sub(rb'(?i)(\ndate: )[^\r]*',rb'\1D',b)
    r=dict(rc=p.returncode,out=n2(n(p.stdout)),err=n(e),files={f:n2(open(f'{d}/{f}','rb').read()) for f in os.listdir(d)});shutil.rmtree(d);return r,w.decode()
WORKS={'limits '+x for x in 'Rplaind Rplaini Rpath0d Rpath1i Rncoki Rekuserveri Rtrustserveri Redi'.split()}
HERE=WORKS|{'settings: '+x for x in ('as it comes','empty','none','comments',*SHIPPED)}|{'good tls1.3','good tls1.2','p384'}
# What burl leaves to curl by its own rules. curl does these, so without them the output would be the same.
AWAY={'cnonly tls1.3','1.2 cbc old:ECDHE+AES:!AESGCM','1.2 dhe old:DHE+AESGCM','1.1'}
def case(i):
    for t in range(2):
        conf=CONF[C[i][0][10:]] if C[i][0].startswith('settings: ') else None
        a,_=run(REF,C[i][2],i,'a',conf);b,w=run(o.cand,C[i][2],i,'b',conf)
        if a==b: break
    return i,a,b,w
bad=nat=0
with cf.ThreadPoolExecutor(12) as ex:
    for i,a,b,w in ex.map(case,range(len(C))):
        nat+=not w;d=[k for k in a if a[k]!=b[k]];s=lambda x:repr(x)[:300] if len(repr(x))<5000 else repr(x)[:200]+f'... {len(repr(x))}'
        accepted=not w and a['rc'] in(35,60) and b['rc']==0
        if accepted: print('!!! ACCEPTED A CERTIFICATE THE ORIGINAL REFUSED')
        if d or accepted:
            bad+=1;print('DIFF',C[i][0],d,' '.join(C[i][2])[:140],w)
            for k in d: print('    orig:',s(a[k]));print('    ours:',s(b[k]))
        elif not w and C[i][0][10:] in STRICT: bad+=1;print('FAILED:',C[i][0],'was not followed')
        elif w and C[i][0] in HERE: bad+=1;print('FAILED:',C[i][0],'went to the original:',w)
        elif not w and C[i][0] in AWAY: bad+=1;print('FAILED:',C[i][0],'was done without the original')
        elif C[i][0] in WORKS and a['rc']: bad+=1;print('FAILED: curl refuses',C[i][0],'which has to work, so the certificates are wrong')
        elif o.v: print('ok  ',C[i][0],'rc',a['rc'],' '.join(C[i][2])[:80],w)
dead=node.poll() is not None;node.kill();shutil.rmtree(base)
if dead: bad+=1;print('FAILED: the HTTP/2 server died during the test')
few=nat<len(C)*.5
if few: print('FAILED: burl handled too few of them for this to mean anything')
print(f'{len(C)-bad}/{len(C)} identical, {nat} handled without the original');sys.exit(bad>0 or few)
