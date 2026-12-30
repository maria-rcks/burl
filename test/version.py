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
T=lambda n:f'{n//10**9}.{n%10**9:09d}'
def says(path): s=os.stat(path);return f'{s.st_size} {T(s.st_mtime_ns)} {s.st_ino} {T(s.st_ctime_ns)} '
def check(what,original,want,opens=None,run=b,code=1,**more):
    """`want` is the version the server has to see, or None when the call has to go to the original."""
    global bad,n
    n+=1;seen.clear();e={'PATH':os.environ['PATH'],'HOME':d,**({'BURL_ORIGINAL':original} if original else {}),**more}
    t=subprocess.run(['strace','-f','-e','trace=open,openat,execve','-o',d+'/trace',run,'-s',U],env=e,capture_output=True,cwd=d);trace=open(d+'/trace').read()
    got=seen[0].split('/')[1] if seen else None;opened=bool(original) and f'"{original}", O_' in trace
    ok=got==want and t.returncode==(0 if want else code) and (opens is None or opens==opened)
    if not ok: bad+=1;print('DIFF',what,'| followed',got,'expected',want,'| exit',t.returncode,'| opened curl:',opened)
os.chmod(d,0o755);note('');a=curl('a','8.11.1');z=curl('b','8.16.0')
check('no note',a,'8.11.1',True);check('no note, the other curl',z,'8.16.0',True);check('the curl of this system',None,now)
note(says(a)+'8.11.1');check('a note',a,'8.11.1',False);check('a note, called by a link',a,'8.11.1',False,d+'/link');check('a note, called from its folder',a,'8.11.1',False,'./curl')
check('a note for another curl',curl('c','8.16.0',time=1),'8.16.0',True);check('a note, and the curl of this system',None,now)
for v,s,t in ('8.12.1',len(real)+1,None),('8.12.1',len(real),5),('8.9.1',len(real)-1,5): check('curl replaced by '+v,curl('a',v,s,**({'time':t} if t else {})),v,True)
a=curl('a','8.11.1')
for t in ' ','x','1 2 8.11.1',says(a),says(a)+'x',says(a)+'8.11',says(a)+'8.11.1.1',says(a)+'8.11.1 ',says(a)+'8.11.1\n',says(a)+'-1.2.3',says(a)+'8..1',says(a)+'8.111.1','9'*95,'9'*96,'9'*300,says(a)+'9'*60: note(t);check('damaged note '+repr(t)[:60],a,'8.11.1')
note('');open(b+'.for','w').write(says(a)+'8.12.1');check('a file for a note',a,'8.11.1',True);os.unlink(b+'.for');os.mkdir(b+'.for');check('a folder for a note',a,'8.11.1',True)
note(says(a)+'8.99.0');check('a note with an unknown version',a,None);note('')
for v in '8.99.0','8.6.0','7.88.1','8.16.0-DEV','8.16','8.5.0x','9.0.0',None: check(f'a curl that says {v}',curl('a',v),None)
# The same size and times, but another file; and notes that somebody else could have left.
s=os.stat(a:=curl('a','8.11.1'));note(says(a)+'8.11.1');curl('a','8.12.1',time=s.st_mtime_ns);check('replaced by one of the same size and time',a,'8.12.1',True)
a=curl('a','8.11.1');note(says(a)+'8.12.1');check('a note is believed',a,'8.12.1',False)
for x in b+'.for',d+'/link.for': os.lchown(x,65534,65534)
check('a note of another user',a,'8.11.1',True);note(says(a)+'8.12.1')
for m in 0o1777,0o777,0o775: os.chmod(d,m);check(f'a folder with {m:o}',a,'8.11.1',True)
os.chmod(d,0o755);os.chown(d,65534,65534);check('a folder of another user',a,'8.11.1',True);os.chown(d,0,0);check('all is well again',a,'8.12.1',False)
os.chown(b,65534,65534);check('burl of another user, a note of root',a,'8.12.1',False);os.chown(b,0,0);note('')
# Whatever makes curl do something else than its own file says.
check('LD_PRELOAD',a,None,LD_PRELOAD='/no/such.so');os.mkdir(d+'/libs');check('LD_LIBRARY_PATH',a,'8.11.1',LD_LIBRARY_PATH=d+'/libs');open(d+'/libs/libcurl.so.4','w').close();check('LD_LIBRARY_PATH with a libcurl',a,None,LD_LIBRARY_PATH='/x:'+d+'/libs')
# What stands in the place of an original.
check('an original that is missing',d+'/missing',None,code=127);check('burl as its own original',b,None,code=127);check('a link to burl as its original',d+'/link',None,code=127)
shutil.copy(cand,d+'/copy');os.chmod(d+'/copy',0o755);check('a copy of burl',d+'/copy',None,code=127);subprocess.run(['objcopy','--remove-section=.note.blood-tool',d+'/copy',d+'/bare'],check=True);check('a copy without its mark',d+'/bare',None,code=127)
def script(text): open(d+'/s','w').write(text);os.chmod(d+'/s',0o755);return d+'/s'
for t in f'#!/bin/sh\nexec {b} "$@"\n','#!/bin/sh\nexec burl "$@"\n',f'#!{b}\n','#!/bin/sh\nexec ~/curl "$@"\n': check('a script that leads back: '+' '.join(t.split()[1:3])[:30],script(t),None,code=127)
for t in '#!/bin/sh\n# not burl\nexit 1\n','#!/bin/sh\necho x > /var/log/burl.txt\nexit 1\n': check('another script',script(t),None)
def only(text):
    """burl with `text` in the place of the system's curl, which nothing else in this process sees."""
    global bad,n
    n+=1;put=script(text) if text else b;r=subprocess.run(['unshare','-m','sh','-c','for c in /usr/bin/curl /bin/curl; do mount --bind "$1" $c 2>/dev/null; done; exec "$2" -s "$3"','_',put,b,U],env={'PATH':'/usr/bin:/bin','HOME':'/x'},capture_output=True,timeout=20);return r
seen.clear();r=only('');ok=r.returncode==0 and seen==['curl/8.16.0'];bad+=not ok;ok or print('DIFF only burl there',r,seen)
r=only(f'#!/bin/sh\nexec {b} "$@"\n');ok=r.returncode==127;bad+=not ok;ok or print('DIFF only a script to burl there',r)
r=only('#!/bin/sh\nexit 9\n');ok=r.returncode==9;bad+=not ok;ok or print('DIFF a script instead of curl',r)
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
# What curl says to --version, answered from beside burl only as long as every file it comes from is the same.
subprocess.run([top+'/check-version.sh',b],capture_output=True);kept=b+'.version';good=open(kept).read() if os.path.exists(kept) else '';mine=subprocess.run(['/usr/bin/curl','-q','--version'],capture_output=True).stdout
def says_it(what,itself,args=['--version'],run=b,**more):
    global bad,n
    n+=1;e={'PATH':os.environ['PATH'],'HOME':d,**more};t=subprocess.run(['strace','-f','-e','trace=execve','-o',d+'/trace',run,*args],env=e,capture_output=True,cwd=d);alone=open(d+'/trace').read().count('execve(')==1
    if alone!=itself or args in(['--version'],['-V']) and (t.stdout,t.stderr,t.returncode)!=(mine,b'',0): bad+=1;print('DIFF --version,',what,'| itself',alone,'expected',itself,t.returncode,t.stdout[:60],t.stderr[:60])
def keep(text,mode=0o644): open(kept,'w').write(text);os.chmod(kept,mode)
says_it('as noted',True);says_it('-V',True,['-V']);says_it('called from its folder',True,run='./curl');says_it('with a proxy',True,http_proxy='http://127.0.0.1:1');says_it('and more',False,['--version','-s'])
for k in 'LD_DEBUG_OUTPUT','LD_BIND_NOW','LD_LIBRARY_PATH','GLIBC_TUNABLES','CURL_SSL_BACKEND': says_it(k,False,**{k:'x' if k=='LD_DEBUG_OUTPUT' else ''})
# Prefixes count even at the end of a large environment and before a non-UTF-8 suffix.
settings = {f'SYNTHETIC_AGENT_SETTING_{i}': 'value' for i in range(128)}
for key in (b'LD_', b'GLIBC_', b'LD_\xff', b'GLIBC_\xfe', b'LD', b'GLIBC', b'XLD_', b'ld_', b'\xffLD_', b'GLIB\xffC_'):
    says_it(repr(key), not key.startswith((b'LD_', b'GLIBC_')), **settings, **{os.fsdecode(key): ''})
open(d+'/.curlrc','w').close();says_it('a curlrc',False);os.unlink(d+'/.curlrc')
rows=good.split('\n\n')[0].split('\n')
# Truncated records must hand off before the next separator search goes past the line.
for value in ('broken', '1 ', '1 2', '1 2 3', '1 2 3 4', '1 2 3 4 '):
    for index in (0, -1):
        keep(good.replace(rows[index], value, 1))
        says_it(f'truncated row {index}: {value!r}', False)
keep(good)
says_it('valid copy after truncated records', True)
for i,r in enumerate(rows): keep(good.replace(r,r.replace(' ','1 ',1),1));says_it('another '+r.split(' ',4)[4],False)
for what,text in ('empty',''),('only marks','\n'.join(rows)+'\n'),('no answer','\n'.join(rows)+'\n\n'),('no marks','\n'+good.split('\n\n',1)[1]),('no curl','\n'.join(rows[1:])+'\n\nx\n'),('a line without a path',good.replace(rows[1],'1 2 3 4',1)),('a path that is gone',good.replace(rows[1],rows[1]+'x',1)): keep(text);says_it('a copy with '+what,False)
keep(good,0o666);says_it('a copy that others may write',False);keep(good);os.chown(kept,65534,65534);says_it('a copy of another user',False);os.chown(kept,0,0);says_it('all is well',True)
os.rename(kept,kept+'2');os.symlink(kept+'2',kept);says_it('a link',False);os.unlink(kept);says_it('no copy',False);os.rename(kept+'2',kept)
note('');says_it('no note',False)
for out in '/dev/full','closed':
    n+=1;subprocess.run([top+'/check-version.sh',b],capture_output=True);r=[subprocess.run(['sh','-c','"$0" --version '+('>&-' if out=='closed' else '>/dev/full'),p],env={'HOME':d},capture_output=True) for p in(b,'/usr/bin/curl')]
    if (r[0].returncode,r[0].stderr)!=(r[1].returncode,r[1].stderr): bad+=1;print('DIFF --version to',out,r)
# Every library that curl opens is in there, but for the plug-ins that OpenLDAP's SASL looks through, which have no say in the answer.
n+=1;subprocess.run(['strace','-f','-e','trace=open,openat','-o',d+'/trace','/usr/bin/curl','-q','--version'],capture_output=True);loaded={os.path.realpath(x) for x in re.findall(r'"(/[^"]*\.so[^"]*)".* = \d',open(d+'/trace').read().split('/sasl2/')[0].rsplit('\n',1)[0])};known={os.path.realpath(r.split(' ',4)[4]) for r in rows}
if not loaded or loaded-known: bad+=1;print('DIFF libraries that check-version.sh missed',loaded-known)
note('')
shutil.rmtree(d);print(f'{n-bad}/{n} as expected');sys.exit(bad>0)
