"""Speed and memory of curl, burl and other programs that fetch a URL, taking turns, against Apache on this machine.
usage (root, throwaway container, after setup.sh): bench.py BURL [RUNS] [--json FILE] [--old BURL] [--rows REGEX] [--second] [--rivals DIR]
Runs in a network of its own, where some rows add a round trip of 20 ms. curl runs twice: "again" is the noise.
--old adds an earlier build in the same rounds. --second measures other sizes and only two processors: don't tune with it.
--rivals adds what test/rivals.sh built in DIR, each in its fastest mode: aria2, axel and got open 16 connections, pget the 4 it allows without a question."""
import argparse,datetime,json,os,random,re,shutil,statistics as st,subprocess,sys,tempfile,time
A=argparse.ArgumentParser();A.add_argument('burl');A.add_argument('runs',type=int,nargs='?',default=25);A.add_argument('--json');A.add_argument('--old');A.add_argument('--rows',default='');A.add_argument('--second',action='store_true');A.add_argument('--rivals');o=A.parse_args()
here=os.path.dirname(os.path.abspath(__file__));D='/tmp/burl-certs'
if 'INSIDE' not in os.environ:
    subprocess.run(['sh',here+'/certs.sh',D],check=True)
    sys.exit(subprocess.run(['unshare','-n',sys.executable]+sys.argv,env=dict(os.environ,INSIDE='1')).returncode)
burl=os.path.realpath(o.burl);n=o.runs
sh=lambda c:subprocess.run(c,shell=True,check=True)
tmp=tempfile.mkdtemp();www=tmp+'/www';os.makedirs(www);os.chmod(tmp,0o755)
sh('ip link set lo up');open(www+'/small','w').write('hello\n')
sh(f'head -c 1048576 /dev/urandom > {tmp}/mb; for i in $(seq 300); do cat {tmp}/mb; done > {www}/big')
if o.second: sh(f'cd {www}; head -c 100000 big > 100k; head -c 5000000 big > 5m; cat big big big > 900m')
open(tmp+'/ap.conf','w').write(f"""ServerRoot /etc/apache2
PidFile {tmp}/ap.pid
ErrorLog /dev/null
Listen 127.0.0.1:80
Listen 127.0.0.1:443
ServerName good.test
LoadModule mpm_event_module /usr/lib/apache2/modules/mod_mpm_event.so
LoadModule authz_core_module /usr/lib/apache2/modules/mod_authz_core.so
LoadModule ssl_module /usr/lib/apache2/modules/mod_ssl.so
LoadModule http2_module /usr/lib/apache2/modules/mod_http2.so
DocumentRoot {www}
<Directory {www}>
Require all granted
</Directory>
<VirtualHost 127.0.0.1:443>
SSLEngine on
Protocols h2 http/1.1
SSLCertificateFile {D}/good.pem
SSLCertificateKeyFile {D}/good.key
</VirtualHost>
""")
ap=subprocess.Popen(['apache2','-f',tmp+'/ap.conf','-DFOREGROUND']);time.sleep(1)
null=os.open('/dev/null',os.O_RDWR)
sh(f'gcc -O2 -static -o {tmp}/launch {here}/launch.c')
def run(c):
    r,w=os.pipe();p=os.posix_spawn(tmp+'/launch',['launch']+c,os.environ,file_actions=[(os.POSIX_SPAWN_DUP2,null,0),(os.POSIX_SPAWN_DUP2,null,1),(os.POSIX_SPAWN_DUP2,null,2),(os.POSIX_SPAWN_DUP2,w,3)])
    os.close(w);_,s=os.waitpid(p,0);o_=os.read(r,99).split();os.close(r)
    if s: raise SystemExit(f'{c} failed')
    return int(o_[0])/1e3,int(o_[1])/1e3,int(o_[2])/1024
def hurl(u):
    p=tmp+'/'+re.sub(r'\W','_',u)+'.hurl';open(p,'w').write(f'GET {u}\n');return p
def get(u,f=None):
    r={'curl':['/usr/bin/curl','-s']+(['-o',f] if f else [])+[u],'burl':[burl,'-s']+(['-o',f] if f else [])+[u],'xh':['xh','--ignore-stdin','-b']+(['-d','-q','-o',f] if f else [])+[u],
       'wget2':['wget2','-q','--no-hsts','-O',f or '-',u],'wget':['wget','-q','--no-hsts','-O',f or '-',u]}
    if o.old: r['old']=[os.path.realpath(o.old)]+r['burl'][1:]
    if o.rivals:
        V=os.path.realpath(o.rivals)+'/';g=f or tmp+'/any';h,b=os.path.split(g);big='big' in u or '900m' in u or '5m' in u
        if g=='/dev/null': h,b=tmp,'any'
        r.update({'curl 8.24':[V+'curl-new']+r['curl'][1:],'xh 0.26':[V+'xh']+r['xh'][1:],'wget2 2.3':[V+'wget2-new']+r['wget2'][1:],'curlie':[V+'curlie']+r['curl'][1:],
            'httpie':['http','--ignore-stdin','-b']+(['-d','-q','-o',f] if f else [])+[u],'httpie-go':[V+'ht','--ignore-stdin','-b']+(['-d','-o',f,'--overwrite'] if f else [])+[u],
            'aria2':['aria2c','-q','--no-conf','--async-dns=false','--allow-overwrite=true','--auto-file-renaming=false','--file-allocation=none','--ca-certificate=/etc/ssl/certs/ca-certificates.crt']+(['-x16','-s16','-k1M'] if big else [])+['-d',h,'-o',b,u],
            'axel':['axel','-q','-n','16' if big else '1','-o',h+'/'+b,u],'pget':[V+'pget','-p','4','-o',h+'/'+b,u],'got':[V+'got','-c','16','-o',h+'/'+b,u],
            'hurl':[V+'hurl']+(['--output',f] if f else [])+[hurl(u)],'reqwest':[V+'mini-reqwest',u,f or '/dev/null'],'hyper':[V+'mini-hyper',u,f or '/dev/null']})
        if u.startswith('https'): del r['hyper']
    return {k:v for k,v in r.items() if k in('burl','old') or shutil.which(v[0])}
def version():
    d=get('http://good.test/small');d={k:[v[0],'version' if k=='curlie' else '--version'] for k,v in d.items() if k not in('reqwest','hyper','pget','got')}
    return d
def size(name,p):
    # An older burl opens OpenSSL only when it needs it, and curlie starts curl: neither shows in the program itself.
    p=os.path.realpath(shutil.which(p) or p);more=['/usr/lib/x86_64-linux-gnu/libssl.so.3','/usr/lib/x86_64-linux-gnu/libcrypto.so.3'] if name=='old' else ['/usr/bin/curl'] if name=='curlie' else []
    if open(p,'rb').read(2)==b'#!': return 0
    F=set()
    for q in [p]+more: F|={os.path.realpath(q)}|{os.path.realpath(m) for m in re.findall(r'(/\S+) \(',subprocess.run(['ldd',q],capture_output=True,text=True).stdout) if not re.search(r'/(ld-linux|libc\.so|libm\.so)',m)}
    return sum(map(os.path.getsize,F))/1e6
T={k:['/bin/true'] for k in('curl','burl')}
B='http://good.test/';S='https://good.test/';F=tmp+'/out'
two=lambda d:{k:['taskset','-c','0,1']+v for k,v in d.items()}
near=[('start any program',T,n),('print the version',version(),n),('http, 6 bytes',get(B+'small'),n),('https, 6 bytes',get(S+'small'),n),('http, 300 MB to a file',get(B+'big',F),n),('http, 300 MB over an existing file',get(B+'big',F),n),('https, 300 MB to a file',get(S+'big',F),n),('https, 300 MB',get(S+'big','/dev/null'),n)]
far=[('http, 6 bytes, 20 ms away',get(B+'small'),n),('https, 6 bytes, 20 ms away',get(S+'small'),n)]
if o.second:
    near=[('http, 100 KB to a file',get(B+'100k',F),n),('https, 5 MB to a file',get(S+'5m',F),n),('https, 900 MB to a file',get(S+'900m',F),n),('http, 900 MB',get(B+'900m','/dev/null'),n),('https, 300 MB, 2 processors',two(get(S+'big','/dev/null')),n)]
    far=[('https, 5 MB, 20 ms away',get(S+'5m','/dev/null'),n)]
said=lambda c:subprocess.run(c,shell=True,capture_output=True,text=True).stdout.strip()
out={'date':datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d %H:%M UTC'),'commit':said(f'cd {here}/..; git -c safe.directory=* describe --always; git -c safe.directory=* diff --quiet HEAD -- src package.blood || echo changed').replace('\n',' and '),'processor':said("sed -n 's/^model name[^:]*: //p' /proc/cpuinfo | head -1"),'processors':os.cpu_count(),'kernel':os.uname().release,'rows':[]}
if not o.second:
    out['size']={k:z for k,v in get('http://good.test/small').items() if (z:=round(size(k,v[0]),2))};print('size on disk with its own libraries, MB:',', '.join(f'{k} {v}' for k,v in sorted(out['size'].items(),key=lambda x:x[1])),flush=True)
def measure(rows):
    for name,progs,k in rows:
        if not re.search(o.rows,name): continue
        progs=dict(progs,again=progs['curl']);R={p:([],[],[]) for p in progs};order=list(progs)
        for i in range(k+1):
            random.shuffle(order)
            for p in list(order):
                # Otherwise each program pays for writing out what the one before it left in memory.
                if os.path.exists(F):
                    if 'existing' not in name or p in('axel','pget','got'): os.unlink(F)
                    os.sync()
                try: t=run(progs[p])
                except SystemExit as e:
                    print('left out of',name+':',e);order.remove(p);R[p][0].clear();del R[p];continue
                for x in(tmp+'/any',tmp+'/any.st'):
                    if os.path.exists(x): os.unlink(x)
                if i: [a.append(x) for a,x in zip(R[p],t)]
        r={p:{'ms':round(st.median(a),2),'fastest':round(min(a),2),'slowest':round(max(a),2),'cpu':round(st.median(c),2),'mb':round(st.median(b),1)} for p,(a,c,b) in R.items()};out['rows'].append({'name':name,**r})
        print(name+'\n'+'\n'.join(f"  {p:10}{v['ms']:9.2f} ms  ({v['fastest']:.2f} to {v['slowest']:.2f}), processor {v['cpu']:8.2f} ms, {v['mb']:5.1f} MB" for p,v in r.items()),flush=True)
try:
    # Loopback's packets of 64 KB would keep Linux from opening the receive window, and no real network has them.
    measure(near);sh('ip link set lo mtu 1500; tc qdisc add dev lo root netem delay 10ms limit 100000');measure(far)
finally: ap.terminate();ap.wait();shutil.rmtree(tmp)
# Record the installed clients rather than assuming a particular distribution.
out['os'] = said('. /etc/os-release && printf "%s" "$PRETTY_NAME"')
out['rounds'] = n
out['versions'] = {}
for key, exe in [('curl', '/usr/bin/curl'), ('wget', 'wget'), ('wget2', 'wget2'), ('aria2', 'aria2c'), ('axel', 'axel')]:
    if not any(key in row for row in out['rows']): continue
    line = subprocess.run([exe, '--version'], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True).stdout
    version = re.search(r'\b\d+\.\d+(?:\.\d+)*', line.partition('\n')[0])
    out['versions'][key] = version[0] if version else ''
if o.json: json.dump(out,open(o.json,'w'),indent=1)
