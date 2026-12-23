"""Pipes, signals, disks and locales: a curl replacement against the original. usage: edges.py CANDIDATE"""
import subprocess,sys,os,http.server,threading,time,signal,tempfile,resource
REF=os.environ.get('CURL','/usr/bin/curl')   # which curl to compare with; burl hands calls to the same one
os.environ['BURL_ORIGINAL']=REF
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
cmp('non-UTF-8 argument',lambda c:sh(f"{c} -s {U}/ -o $'bad\\xff'; ls | grep -a bad | xxd; rm bad*"))
cmp('empty argument',lambda c:sh(f'{c} -s "" {U}/; echo $?'))
cmp('few descriptors',lambda c:sh(f'ulimit -n 9; {c} -s {U}/; echo $?'))
cmp('leaked descriptors',lambda c:sh(f'exec 7<{D}; {c} -s {U}/; echo $?'))
print(f'{ok}/{n} identical');sys.exit(ok<n)
