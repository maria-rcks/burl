"""Does burl follow the curl that is here, and notice when it changes? usage (root, throwaway container): version.py CANDIDATE
Copies of the real curl get another version written into them. What a server then sees as the user agent tells which
one burl followed; the copies fail when they are run, so a call that burl hands over shows as well."""
import http.server,os,re,shutil,subprocess,sys,tempfile,threading
cand=os.path.realpath(sys.argv[1]);top=os.path.dirname(os.path.dirname(os.path.abspath(__file__)));d=tempfile.mkdtemp();b=d+'/curl';shutil.copy(cand,b);os.chmod(b,0o755);os.symlink('curl',d+'/link')
real=open('/usr/bin/curl','rb').read();now=re.search(rb'\0(?:lib)?curl/([\d.]+)\0',real)[1].decode();bad=n=0;seen=[]
class H(http.server.BaseHTTPRequestHandler):
    def do_GET(s): seen.append(s.headers['User-Agent']);s.send_response(200);s.send_header('Content-Length','0');s.end_headers()
    def log_message(*a): pass
l=http.server.HTTPServer(('127.0.0.1',0),H);threading.Thread(target=l.serve_forever,daemon=True).start();U=f'http://127.0.0.1:{l.server_port}/'
def curl(name,version,size=len(real),time=1_700_000_000_000_000_000):
    """A file that says it's curl `version`, or nothing with None."""
    p=f'{d}/{name}';t=(b'\0curl/'+version.encode()+b'\0' if version else b'').rjust(size//2+99,b'x').ljust(size,b'x')
    open(p+'.new','wb').write(b'#!/bin/false\n'+t[13:]);os.chmod(p+'.new',0o755);os.utime(p+'.new',ns=(time,time));os.rename(p+'.new',p);return p
def note(text):
    for x in b+'.for',d+'/link.for':
        shutil.rmtree(x) if os.path.isdir(x) and not os.path.islink(x) else os.path.lexists(x) and os.unlink(x)
        if text: os.symlink(text,x)
def says(path): s=os.stat(path);return f'{s.st_size} {s.st_mtime_ns} '
def check(what,original,want,opens=None,run=b):
    """`want` is the version the server has to see, or None when the call has to go to the original."""
    global bad,n
    n+=1;seen.clear();e={'PATH':os.environ['PATH'],'HOME':d,**({'BURL_ORIGINAL':original} if original else {})}
    t=subprocess.run(['strace','-f','-e','trace=open,openat,execve','-o',d+'/trace',run,'-s',U],env=e,capture_output=True,cwd=d);trace=open(d+'/trace').read()
    got=seen[0].split('/')[1] if seen else None;opened=bool(original) and f'"{original}", O_' in trace
    ok=got==want and t.returncode==(0 if want else 1) and (opens is None or opens==opened)
    if not ok: bad+=1;print('DIFF',what,'| followed',got,'expected',want,'| exit',t.returncode,'| opened curl:',opened)
note('');a=curl('a','8.11.1');z=curl('b','8.16.0')
check('no note',a,'8.11.1',True);check('no note, the other curl',z,'8.16.0',True);check('the curl of this system',None,now)
note(says(a)+'8.11.1');check('a note',a,'8.11.1',False);check('a note, called by a link',a,'8.11.1',False,d+'/link');check('a note, called from its folder',a,'8.11.1',False,'./curl')
check('a note for another curl',curl('c','8.16.0',time=1),'8.16.0',True);check('a note, and the curl of this system',None,now)
for v,s,t in ('8.12.1',len(real)+1,None),('8.12.1',len(real),5),('8.9.1',len(real)-1,5): check('curl replaced by '+v,curl('a',v,s,**({'time':t} if t else {})),v,True)
a=curl('a','8.11.1')
for t in ' ','x','1 2 8.11.1',says(a),says(a)+'x',says(a)+'8.11',says(a)+'8.11.1.1',says(a)+'8.11.1 ',says(a)+'8.11.1\n',says(a)+'-1.2.3',says(a)+'8..1',says(a)+'8.111.1','9'*95,'9'*96,'9'*300,says(a)+'9'*60: note(t);check('damaged note '+repr(t)[:60],a,'8.11.1')
note('');open(b+'.for','w').write(says(a)+'8.12.1');check('a file for a note',a,'8.11.1',True);os.unlink(b+'.for');os.mkdir(b+'.for');check('a folder for a note',a,'8.11.1',True)
note(says(a)+'8.99.0');check('a note with an unknown version',a,None);note('')
for v in '8.99.0','8.6.0','7.88.1','8.16.0-DEV','8.16','8.5.0x','9.0.0',None: check(f'a curl that says {v}',curl('a',v),None)
# At every place around the pieces in which burl reads the file.
for size in 32_800,40_000,65_568,70_000:
    for at in [*range(13,20),*range(size//2-14,size//2+3),*range(32_754,32_772),*range(size//2+32_754,size//2+32_772),size-12]:
        if at+12<=size:
            t=bytearray(b'x'*size);t[:13]=b'#!/bin/false\n';t[at:at+12]=b'\0curl/8.9.1\0';open(d+'/e','wb').write(t);os.chmod(d+'/e',0o755);n+=1
            if 'is 8.9.1, which' not in subprocess.run([b,'--built-with'],env={'BURL_ORIGINAL':d+'/e'},capture_output=True,text=True).stdout: bad+=1;print('DIFF not found at',at,'of',size)
# The script that makes the note.
note('');out=subprocess.run([top+'/check-version.sh',d+'/link'],capture_output=True,text=True,cwd='/');want=says('/usr/bin/curl')+now
for x in b,d+'/link':
    n+=1
    if not os.path.islink(x+'.for') or os.readlink(x+'.for')!=want: bad+=1;print('DIFF check-version.sh left no good note beside',x,out)
a=curl('a','8.99.0');n+=1
if subprocess.run([top+'/check-version.sh',b],env={'PATH':os.environ['PATH'],'BURL_ORIGINAL':a},capture_output=True).returncode==0: bad+=1;print('DIFF check-version.sh is content with an unknown curl')
shutil.rmtree(d);print(f'{n-bad}/{n} as expected');sys.exit(bad>0)
