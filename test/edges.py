"""Pipes, signals, disks and locales: a curl replacement against the original. usage: edges.py CANDIDATE"""
import subprocess,sys,os,http.server,threading,time,signal,tempfile,resource
REF=os.environ.get('CURL','/usr/bin/curl')   # which curl to compare with
cand=os.path.realpath(sys.argv[1]);D=tempfile.mkdtemp();big=os.urandom(1<<20)*40
class H(http.server.BaseHTTPRequestHandler):
    protocol_version='HTTP/1.1'
    def do_GET(s):
        b=big if s.path=='/big' else b'x'*3000 if s.path=='/mid' else b'hello\n'
        if s.path=='/slow':
            s.send_response(200);s.send_header('Content-Length','20');s.end_headers();s.wfile.write(b'first\n');s.wfile.flush();time.sleep(3);s.wfile.write(b'x'*14);return
        s.send_response(200);s.send_header('Content-Length',str(len(b)));s.end_headers()
        try: s.wfile.write(b)
        except OSError: pass
    def log_message(*a): pass
h=http.server.ThreadingHTTPServer(('127.0.0.1',0),H);threading.Thread(target=h.serve_forever,daemon=True).start();U=f'http://127.0.0.1:{h.server_port}'
ok=n=0
def cmp(name,f):
    global ok,n
    a,b=f(REF),f(cand);n+=1;ok+=a==b;print('same' if a==b else 'DIFF',name,a if a==b else f'\n   orig {a}\n   ours {b}')
def sh(c,**k):
    p=subprocess.run(['bash','-c',c],capture_output=True,cwd=D,timeout=30,**k);return p.returncode,p.stdout[-200:],p.stderr[-300:]
cmp('closed pipe, silent',lambda c:sh(f'set -o pipefail; {c} -s {U}/big | head -c 5 | wc -c; echo ${{PIPESTATUS[0]}}'))
cmp('closed pipe, small body',lambda c:sh(f'{c} -s {U}/mid | true; echo ${{PIPESTATUS[0]}}')[0])
cmp('stdout closed',lambda c:sh(f'{c} -s {U}/ >&-; echo $?'))
cmp('stdin closed',lambda c:sh(f'{c} -s {U}/ <&-; echo $?'))
cmp('stderr closed',lambda c:sh(f'{c} -sS {U}/ 2>&-; echo $?'))
cmp('dev/full big',lambda c:sh(f'{c} -s {U}/big > /dev/full; echo $?'))
cmp('dev/full small',lambda c:sh(f'{c} -s {U}/ > /dev/full; echo $?'))
cmp('file size limit',lambda c:sh(f'ulimit -f 1000; trap "" XFSZ; {c} -s {U}/big -o lim; echo $?; stat -c %s lim'))
cmp('read-only folder',lambda c:sh(f'{c} -s {U}/ -o /proc/nope; echo $?'))
cmp('append to a file',lambda c:sh(f'echo start > ap; {c} -s {U}/ >> ap; cat ap'))
cmp('mode of a new file',lambda c:sh(f'umask 027; rm -f m; {c} -s {U}/ -o m; stat -c %a m'))
cmp('keeps mode and links of an old file',lambda c:sh(f'rm -f o l; echo old > o; chmod 600 o; ln -s o l; {c} -s {U}/ -o l; stat -c "%a %F" o l; cat o'))
cmp('fifo output',lambda c:sh(f'rm -f f; mkfifo f; cat f > got & {c} -s {U}/ -o f; wait; cat got'))
for s in 'INT','TERM','HUP','PIPE':
    cmp('signal '+s,lambda c:sh(f'{c} -s {U}/slow 2>/dev/null & p=$!; sleep 0.6; kill -{s} $p; wait $p 2>/dev/null; echo $?')[:2])
for l in 'C','C.UTF-8': cmp('locale '+l,lambda c:sh(f'LC_ALL={l} {c} -sS -A "ü" {U}/; LC_ALL={l} {c} -sS {U}/ -o "naïve ☃"; ls | grep na; rm na*'))
cmp('non-UTF-8 argument',lambda c:sh(f"{c} -s {U}/ -o $'bad\\xff'; ls | grep -a bad | od -An -tx1; rm bad*"))
cmp('empty argument',lambda c:sh(f'{c} -s "" {U}/; echo $?'))
cmp('few descriptors',lambda c:sh(f'ulimit -n 9; {c} -s {U}/; echo $?'))
cmp('leaked descriptors',lambda c:sh(f'exec 7<{D}; {c} -s {U}/; echo $?'))
# telnet:// against servers that say made-up things: output, what -v shows, the exit code, and what the server got
import random,re,shutil,socket
r=random.Random(7)
def piece():
    o=r.choice([0,1,3,24,31,35,39,5,34,200]);k=r.random()
    if k<.3:return r.choice([b'login: ',b'a\r\0b\r\n',b'\xff\xff',b'text\n',b'\0','é'.encode(),b'x'*5000])
    if k<.75:return bytes([255,r.choice([253,253,251,252,254]),o])
    return bytes([255,250,r.choice([24,35,39,31,5,77]),r.choice([1,1,0,2])])+r.choice([b'',b'x',b'\0A\1b'])+b'\xff\xf0' if k<.93 else r.choice([b'\xff\xf1',b'\xff\xfa\xff\xf0',b'\xff\xfa\x18\1\xff\xfd\1'])
def telnet(c,a,says,types):
    l=socket.create_server(('127.0.0.1',0));got=[]
    def serve():
        s,_=l.accept();s.settimeout(.15)
        for p in says+[b'']:
            try:
                s.sendall(p)
                while d:=s.recv(65536):got.append(d)
            except OSError:pass
        s.close()
    t=threading.Thread(target=serve);t.start();p=subprocess.run([c,'-sS','-m','8']+a+[f'telnet://127.0.0.1:{l.getsockname()[1]}'],input=types,capture_output=True,cwd=D);t.join();l.close()
    return p.returncode,p.stdout[-300:],b''.join(x+b'\n' for x in p.stderr.split(b'\n') if re.match(rb'\* (RCVD|SENT| [^ ]|[A-Z]{3}|In SUB|\()|curl:',x))[-600:],b''.join(got)[-300:]
open(D+'/up','wb').write(b'from a file\xff\n')
for i in range(30):
    a=(['-v'] if i%2 else [])+[x for _ in range(r.randrange(3)) for x in ('-t',r.choice(['TTYPE=vt100','XDISPLOC=:0','NEW_ENV=A,b','NEW_ENV=C','WS=80x24','WS=255x65535','BINARY=0','WS=80','NOPE=1','TTYPE']))]+r.choice([[],[],['-u','me:pw'],['-T','up'],['-T','-']])
    says=[b''.join(piece() for _ in range(r.choice([1,2,4]))) for _ in range(r.randrange(3))];types=r.choice([b'',b'hello\n',b'\xff\n'])
    # the original crashes when it is asked for what it wasn't given
    if telnet(REF,a,says,types)[0]>=0: cmp(f'telnet {a} {says}'[:120],lambda c:telnet(c,a,says,types))
cmp('telnet, a port that answers',lambda c:sh(f"{c} -sS -m 1 -o /dev/null -w '%{{exitcode}} %{{http_code}} %{{scheme}}' telnet://127.0.0.1:{h.server_port} < /dev/null"))
# ftp:// against a server that now and then says something odd: output, errors, exit code, files, and every command
DATA={'a.txt':b'line one\nline two\n','big':bytes(range(256))*400,'empty':b'','sp ace':b'x'}
def ftp(c,a,odd):
    shutil.rmtree(D+'/w',ignore_errors=True);os.makedirs(D+'/w');open(D+'/w/up','wb').write(b'one\ntwo\r\nthree\n');open(D+'/w/a.txt','wb').write(b'line one')
    l=socket.create_server(('127.0.0.1',0));l.settimeout(.2);port=str(l.getsockname()[1]);log=[];store={};over=[]
    def one(c):
        f=c.makefile('rb');way=[];rest=0;n={}
        def say(x):c.sendall((x+'\r\n').encode())
        def data():
            k,v=way.pop();v.settimeout(3) if k=='p' else 0
            return v.accept()[0] if k=='p' else socket.create_connection(v,3)
        say(odd['hello'])
        for raw in f:
            x,_,y=raw.decode('latin1').rstrip('\r\n').partition(' ');log.append(raw);n[x]=n.get(x,0)+1;o=odd['says'].get((x,n[x]))
            if o:
                say(o)
                if o[:3]=='421':break
                continue
            if x in('EPSV','PASV'):
                s=socket.create_server(('127.0.0.1',0));p=s.getsockname()[1];way=[('p',s)];say(f'229 x (|||{p}|)' if x=='EPSV' else f'227 x ({odd["addr"]},{p>>8},{p&255})')
            elif x=='EPRT':z=y.split('|');way=[('a',(z[2],int(z[3])))];say('200 ok')
            elif x=='PORT':z=y.split(',');way=[('a',('.'.join(z[:4]),int(z[4])*256+int(z[5])))];say('200 ok')
            elif x in('RETR','LIST','NLST') and (x!='RETR' or y in DATA):
                b=DATA[y][rest:] if x=='RETR' else b'-rw a.txt\r\n../../etc/passwd\r\n' if x=='LIST' else b'a.txt\r\nbig\r\n';rest=0;say(odd['open'])
                try:d=data();d.sendall(b);d.close()
                except OSError:pass
                say(odd['done'])
            elif x in('STOR','APPE'):
                say('150 go');b=b''
                try:
                    d=data()
                    while z:=d.recv(65536):b+=z
                    d.close()
                except OSError:pass
                store[raw]=b;say(odd['done'])
            else:
                if x=='REST':rest=int(y)
                say({'USER':'331 pw?','PASS':'230-hi\r\n230 in','PWD':'257 "/home/u" cur','SYST':'215 UNIX','CWD':'550 no' if 'nodir' in y else '250 ok','MKD':'257 made','TYPE':'200 ok','REST':'350 ok','MDTM':'213 20200102030405','PRET':'200 ok','QUIT':'221 bye','SIZE':f'213 {len(DATA[y])}' if y in DATA else '550 none','RETR':'550 none'}.get(x,'500 what'))
                if x=='QUIT':break
        c.close()
    def quiet(c):
        try:one(c)
        except Exception:pass
    def serve():
        while not over:
            try:s,_=l.accept()
            except OSError:continue
            s.settimeout(5);threading.Thread(target=quiet,args=(s,),daemon=True).start()
    t=threading.Thread(target=serve);t.start();p=subprocess.run([c,'-sS','-m','12']+[x.replace('PORT',port) for x in a],input=b'typed\n',capture_output=True,cwd=D+'/w',env={'PATH':'/usr/bin:/bin','HOME':D});time.sleep(.02);over.append(1);t.join();l.close()
    even=lambda b:re.sub(rb'(EPRT \|1\|127.0.0.1\||PORT 127,0,0,1,|\|\|\||0,0,1,)\d+(,\d+)?',rb'\1N',b).replace(port.encode(),b'N')
    return p.returncode,p.stdout[-200:],even(p.stderr[-300:]),even(b''.join(log)),store,{f:even(open(f'{D}/w/{f}','rb').read()) for f in sorted(os.listdir(D+'/w'))}
WAYS=[['-l'],['-I'],['-X','LIST -a'],['-Q','PWD'],['-Q','-PWD'],['-Q','+NOOP'],['-Q','*FAIL'],['-Q','FAIL'],['-Q','-FAIL'],['-B'],['-r','2-5'],['-r','3-'],['-r','-4'],['-C','4'],['-R','-o','o'],['-z','Tue, 02 Jan 2024 03:04:05 GMT'],['--max-filesize','50'],['--ftp-method','nocwd'],['--ftp-method','singlecwd'],['--ftp-create-dirs'],['--disable-epsv'],['-P','-'],['-P','-','--disable-eprt'],['--ftp-pret'],['-u','me:pw'],['--ftp-account','acc'],['-D','h'],['-O'],['-w','%{http_code} %{size_download} %{ftp_entry_path} %{num_connects}'],['--ssl']]
for i in range(50):
    a=[x for _ in range(r.randrange(4)) for x in r.choice(WAYS)]+(r.choice([['-T','up'],['-T','-'],['-T','up','-a'],['-T','up','-C','4']]) if r.random()<.25 else [])+[r.choice(['ftp://127.0.0.1:PORT/','ftp://u%40h:p@127.0.0.1:PORT/'])+r.choice(['a.txt','big','empty','sp%20ace','','dir/','dir/sub/a.txt','//etc/a.txt','none','nodir/a.txt','a.txt;type=a','dir/;type=d','a.txt?x','a%0d%0aDELE%20x'])]
    says={} if r.random()<.5 else {(x,1):r.choice(y) for x,y in [r.choice([('USER',['530 no','332 acct','421 bye']),('PASS',['530 bad']),('PWD',['500 no','257 "a""b"']),('CWD',['550 no']),('EPSV',['500 no','229 odd']),('PASV',['227 1,2','500 no']),('SIZE',['500 no','213 x 7']),('RETR',['425 no']),('LIST',['450 none','550 no']),('TYPE',['500 no']),('REST',['500 no'])])]}
    odd=dict(hello=r.choice(['220 hi']*8+['220-a\r\n220 b','500 no']),addr=r.choice(['127,0,0,1','10,0,0,1']),open=r.choice(['150 go','125 go']),done=r.choice(['226 done']*6+['426 broke','552 full']),says=says)
    cmp(f'ftp {a} {odd}'[:150],lambda c:ftp(c,a,odd))
print(f'{ok}/{n} identical');sys.exit(ok<n)
