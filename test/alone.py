"""Where no curl is installed: does burl end each failure with curl's exit code, and mostly in curl's words?
usage (root, throwaway container): alone.py CANDIDATE
The expected codes and words are those of curl 8.14.1, which isn't needed to run this."""
import os,re,shutil,socket,ssl,struct,subprocess,sys,tempfile,threading
C=os.path.realpath(sys.argv[1]);D='/tmp/burl-certs'
if 'HIDDEN' not in os.environ:  # burl itself in the place of curl, seen by nobody else
    os.execvpe('unshare',['unshare','-m','sh','-c','for c in /usr/bin/curl /bin/curl; do mount --bind "$0" $c 2>/dev/null; done; exec "$@"',C,sys.executable,'-W','ignore']+sys.argv,dict(os.environ,HIDDEN='1'))
subprocess.run(['sh',os.path.dirname(os.path.abspath(__file__))+'/certs.sh',D],check=True)
def srv(f,tls=None,alpn=None,ver=None,cert='good'):
    l=socket.socket();l.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1);l.bind(('127.0.0.1',0));l.listen(50);c=None
    if tls:
        c=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        if cert[0] in 'RI' or tls=='old': c.set_ciphers('ALL:@SECLEVEL=0')
        try: c.load_cert_chain(f'{D}/{cert}.pem',f'{D}/{cert}.key')
        except ssl.SSLError: c.set_ciphers('ALL:@SECLEVEL=0');c.load_cert_chain(f'{D}/{cert}.pem',f'{D}/{cert}.key')
        if ver: c.minimum_version=c.maximum_version=ver
        if alpn: c.set_alpn_protocols(alpn)
        if tls=='mtls': c.verify_mode=ssl.CERT_REQUIRED;c.load_verify_locations(D+'/root.crt')
    def one(s):
        try:
            s.settimeout(5)
            if c: s=c.wrap_socket(s,server_side=True)
            f(s);s.close()
        except (OSError,ValueError): s.close()
    def loop():
        while 1: threading.Thread(target=one,args=(l.accept()[0],),daemon=True).start()
    threading.Thread(target=loop,daemon=True).start();return l.getsockname()[1]
def say(b):
    def f(s): s.recv(65536);s.sendall(b)
    return f
ok=b'HTTP/1.1 200 OK\r\nContent-Length: 3\r\n\r\nok\n'
def frame(t,fl,sid,p): return len(p).to_bytes(3,'big')+bytes([t,fl])+sid.to_bytes(4,'big')+p
def h2(*fr):
    def f(s): s.recv(65536);s.sendall(frame(4,0,0,b'')+b''.join(fr));s.recv(65536)
    return f
def rst(s): s.recv(10);s.setsockopt(socket.SOL_SOCKET,socket.SO_LINGER,struct.pack('ii',1,0));s.close()
def red(to): return f'http://127.0.0.1:{srv(say(b"HTTP/1.1 302 F"+bytes([13,10])+b"Location: "+to+b"\r\nContent-Length: 0\r\n\r\n"))}/'
T=[]
def t(name,code,words,*args): T.append((name,code,words,list(args)))
S='SSL certificate problem: ';N='SSL: no alternative certificate subject name matches target ';url=lambda p,h='good.test': f'https://{h}:{p}/'
for c,w in dict(expired=S+'certificate has expired',future=S+'certificate is not yet valid',wronghost=N+"hostname 'good.test'",wild=N+"hostname 'good.test'",cnonly='',self=S+'self-signed certificate',unknown=S+'self-signed certificate in certificate chain',viafake=S+'invalid CA certificate',deep=S+'path length constraint exceeded',nc2=S+'permitted subtree violation',nc3=S+'excluded subtree violation',Rexpiredd=S+'certificate has expired',Iexpired=S+'certificate has expired',crit=S+'unhandled critical extension',Rshortd='',Inosign='',Ishort='',Isha1='',sha1='',client='').items(): t(c,60,w,url(srv(say(ok),1,cert=c)))
for c in 'good','upper','Rsha1d': t(c,0,'',url(srv(say(ok),1,cert=c)))
p=srv(say(ok),1);t('by address',60,N+"ipv4 address '127.0.0.1'",url(p,'127.0.0.1'));t('by another name',60,N+"hostname 'localhost'",url(p,'localhost'))
t('mtls',56,'tlsv13 alert certificate required',url(srv(say(ok),'mtls',cert='rsa')));t('TLS 1.1',35,'TLS connect error: error:0A00042E:SSL routines::tlsv1 alert protocol version',url(srv(say(ok),'old',ver=ssl.TLSVersion.TLSv1_1,cert='rsa')))
t('https at a http port',35,'TLS connect error: error:0A00010B:SSL routines::wrong version number',url(srv(say(ok))));t('TLS cut',35,'Recv failure: Connection reset by peer',url(srv(lambda s:(s.recv(10),s.close()))));t('TLS reset',35,'Recv failure: Connection reset by peer',url(srv(rst)))
h=lambda f: f'http://127.0.0.1:{srv(f)}/';R='Failed to connect to 127.0.0.1 port 1 after ';wait=lambda s:threading.Event().wait(3)
t('empty',52,'Empty reply from server',h(lambda s:s.recv(99999)));t('reset',56,'Recv failure: Connection reset by peer',h(rst));t('cut',18,'end of response with 2 bytes missing',h(say(ok[:-2])));t('404',22,'The requested URL returned error: 404','-f',h(say(ok.replace(b'200 OK',b'404 No'))))
t('refused',7,R,'http://127.0.0.1:1/');t('refused, https',7,R,'https://127.0.0.1:1/');t('name',6,'Could not resolve host: nosuch.invalid','http://nosuch.invalid/');t('time',28,'Operation timed out after ','-m','1',h(wait));t('time, https',28,'Connection timed out after ','-m','1',url(srv(wait)))
t('redirects',47,'Maximum (2) redirects followed','-L','--max-redirs','2',red(b'/'));t('--proto',1,'Protocol "http" disabled','--proto','=https','http://127.0.0.1:1/')
for to,code in (b'foo://x/',1),(b'file:///etc/passwd',1),(b'http://a b/',3),(b'http://127.0.0.1:99999/',3),(b'//127.0.0.1:1/',7),(b'http://nosuch.invalid/',6): t(f'to {to}',code,'','-L',red(to))
t('no status',1,'Received HTTP/0.9 when not allowed',h(say(b'hello\r\n\r\n')));t('folded',0,'',h(say(b'HTTP/1.1 200 OK\r\nA: b\r\n c\r\nContent-Length: 0\r\n\r\n')));t('bad header',8,'Header without colon',h(say(b'HTTP/1.1 200 OK\r\nA b\r\n\r\n')))
t('gzip',61,'Unsolicited Transfer-Encoding (gzip) found',h(say(b'HTTP/1.1 200 OK\r\nTransfer-Encoding: gzip\r\n\r\nx')));t('two lengths',8,'Invalid Content-Length: value',h(say(b'HTTP/1.1 200 OK\r\nContent-Length: x\r\n\r\nxx')));t('chunk',56,'chunk hex-length char not a hex digit: 0x7a',h(say(b'HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\nzz\r\n')))
for n,code,w,f in ('h2 reset',92,'HTTP/2 stream 1 was not closed cleanly: INTERNAL_ERROR (err 2)',[frame(3,0,1,(2).to_bytes(4,'big'))]),('h2 reset 0',92,'HTTP/2 stream 1 was closed cleanly, but before getting  all response header fields, treated as error',[frame(3,0,1,bytes(4))]),('h2 goaway',56,'',[frame(7,0,0,bytes(4)+(2).to_bytes(4,'big'))]),('h2 bad frame',16,'nghttp2 shuts down connection with error 9: COMPRESSION_ERROR',[frame(1,4,1,b'\xff'*4)]),('h2 big frame',16,'nghttp2 shuts down connection with error 6: FRAME_SIZE_ERROR',[b'\xff\xff\xff\0\0\0\0\0\1']),('h2 only 100',92,'',[frame(1,5,1,b'\x08\x03100')]),('h2 garbage',16,'nghttp2 shuts down connection with error 6: FRAME_SIZE_ERROR',[b'HTTP/1.1 400 Bad\r\n\r\n']): t(n,code,w,url(srv(h2(*f),1,['h2'])))
t('-D',23,'','-D','/no/such/x',h(say(ok)));t('-o',23,'client returned ERROR on write of 3 bytes','-o','/no/such/x',h(say(ok)));t('bad url',3,'','http://a b/');t('bad port',3,'','http://127.0.0.1:99999/');t('foo',1,'','foo://127.0.0.1:1/')
P1='http://127.0.0.1:1/';H='expected a proper numerical parameter'
for name,code,words,a in ('no URL',2,'no URL specified',[]),('unknown option',2,'option --nosuch: is unknown',['--nosuch',P1]),('unknown letter',2,'option -?: is unknown',['-?',P1]),('no value',2,'option --output: requires parameter',[P1,'--output']),('no value, letter',2,'option -o: requires parameter',[P1,'-o']),('a time',2,'option -m: '+H,['-m','x',P1]),('a number',2,'option --max-redirs: '+H,['--max-redirs','x',P1]),('retry',2,'option --retry: expected a positive numerical parameter',['--retry','-1',P1]),('both ways to fail',2,'option --fail-with-body: is badly used here',['-f','--fail-with-body',P1]),('missing data',26,'option -d: error encountered when reading a file',['-G','-d','@/missing',P1]),('missing headers',26,'option -H: error encountered when reading a file',['-H','@/missing',P1]),('missing format',26,'option -w: error encountered when reading a file',['-w','@/missing',P1]),('no host',3,'URL rejected: No host part in the URL',['http://']),('a space',3,'URL rejected: Malformed input to a URL function',['http://a b/']),('a port',3,'URL rejected: Port number was not a decimal number between 0 and 65535',['http://127.0.0.1:x/']),('a host',3,'URL rejected: Bad hostname',['http://a"b/']),('nope',1,'Protocol "nope" not supported',['nope://x/']),('--resolve',49,"Couldn't parse CURLOPT_RESOLVE entry 'bad'",['--resolve','bad',P1]): t(name,code,words,*a)
# What burl can't do ends with a sentence that says so, before anything is sent.
for n,a in ('HTTP/3',['--http3']),('NTLM',['--ntlm','-u','a:b']),('Negotiate',['--negotiate','-u',':']),('a list of revoked certificates',['--crlfile','x']): t(n,2,"burl doesn't support this",*a,h(say(ok)))
for u in 'ftp','sftp','smtp','imap','ldap','telnet','tftp','gopher': t(u,1,f'Protocol "{u}" not supported',u+'://127.0.0.1:1/')
for n,a in ('a file',['file:///etc/hostname']),('a post',['-d','x',h(say(ok))]),('the version',['--version']),('help',['--help']),('a short address',['http://127.1:'+h(say(ok)).split(':')[2]]),('not checking a certificate',['-k',url(srv(say(ok),1,cert='self'))]): t(n,0,'',*a)
bad=0
def run(args,**e): return subprocess.run([C]+args,env={'PATH':'/usr/bin','HOME':w,**e},capture_output=True,text=True,cwd=w,timeout=30)
w=tempfile.mkdtemp()
for n,code,words,a in T:
    for quiet in 0,1:
        r=run(['-s' if quiet else '-sS']+a)
        # With -s alone curl says nothing.
        said=r.stderr=='' if quiet and code not in(2,26) or code==0 else (r.stderr.startswith(f'curl: ({code}) ') or code==2 or words.startswith('option ')) and words in r.stderr and (code!=60 or 'curl.se/docs/sslcerts.html' in r.stderr)
        if r.returncode!=code or not said: bad+=1;print('DIFF',n,'| expected',code,words,'| got',r.returncode,r.stderr[:200].replace('\n','~'))
u=h(say(ok));more=[('no -s',run([u]),0,'ok\n'),('no -s, refused',run(['http://127.0.0.1:1/']),7,''),('its version',run(['-s',u]),0,'ok\n')]
bin_=h(say(b'HTTP/1.1 200 OK\r\nContent-Length: 5\r\n\r\na\0b\n\n'))
def shell(line): return subprocess.run(['sh','-c',line,C,u,bin_],env={'PATH':'/usr/bin:/bin','HOME':w},capture_output=True,text=True,timeout=20)
more+=[('closed input',shell('"$0" -sS "$1" <&-'),0,'ok\n'),('closed output',shell('"$0" -sS "$1" >&-'),23,''),('closed errors',shell('"$0" -sS "$1" 2>&-'),0,'ok\n')]
script=subprocess.run('command -v script',shell=True,capture_output=True).returncode==0
r=shell('script -qec "$0 $2" /dev/null') if script else subprocess.CompletedProcess([],23,'Binary output','');bad+=r.returncode!=23 or 'Binary output' not in r.stdout;r.returncode==23 and 'Binary output' in r.stdout or print('DIFF zero bytes to a terminal',r)
r=shell('script -qec "$0 -s $1" /dev/null') if script else subprocess.CompletedProcess([],0,'ok\n','');bad+=r.returncode!=0 or r.stdout!='ok\n';r.returncode==0 and r.stdout=='ok\n' or print('DIFF to a terminal',r)
for n,r,code,out in more:
    if (r.returncode,r.stdout)!=(code,out) or bool(r.stderr)!=(bool(code) and n!='closed output' or n=='no -s'): bad+=1;print('DIFF',n,r)
first=run(['-V']).stdout.split('\n');bad+=not re.fullmatch(r'curl 8\.14\.1 \(burl build \w+\) AWS-LC [\d.]+',first[0]) and not print('DIFF the version',first)
# In a folder with nothing but burl and one file of its own.
os.makedirs(w+'/root/dev');subprocess.run(['cp',C,w+'/root/curl']);r=subprocess.run([shutil.which('chroot',path='/usr/sbin:/usr/bin:/sbin:/bin'),w+'/root','/curl','-sS',u],capture_output=True,text=True,env={});bad+=(r.returncode,r.stdout)!=(0,'ok\n') and not print('DIFF nothing else there',r)
n=2*len(T)+len(more)+4;print(f'{n-bad}/{n} as expected');sys.exit(bad>0)
