"""Speed and memory of curl, burl and other programs that fetch a URL, taking turns, against Apache on this machine.
usage (root, throwaway container, after setup.sh): bench.py BURL [RUNS] [--json FILE]
Runs in a network of its own, where the last rows add a round trip of 20 ms. curl runs twice: "again" is the noise."""
import json,os,random,shutil,statistics as st,subprocess,sys,tempfile,time
here=os.path.dirname(os.path.abspath(__file__));D='/tmp/burl-certs'
if 'INSIDE' not in os.environ:
    subprocess.run(['sh',here+'/certs.sh',D],check=True)
    sys.exit(subprocess.run(['unshare','-n',sys.executable]+sys.argv,env=dict(os.environ,INSIDE='1')).returncode)
burl=os.path.realpath(sys.argv[1]);n=int(sys.argv[2]) if len(sys.argv)>2 and sys.argv[2].isdigit() else 40
sh=lambda c:subprocess.run(c,shell=True,check=True)
tmp=tempfile.mkdtemp();www=tmp+'/www';os.makedirs(www);os.chmod(tmp,0o755)
sh('ip link set lo up');open(www+'/small','w').write('hello\n')
sh(f'head -c 1048576 /dev/urandom > {tmp}/mb; for i in $(seq 300); do cat {tmp}/mb; done > {www}/big')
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
    os.close(w);_,s=os.waitpid(p,0);o=os.read(r,99).split();os.close(r)
    if s: raise SystemExit(f'{c} failed')
    return int(o[0])/1e3,int(o[1])/1024
def get(u,f=None):
    r={'curl':['/usr/bin/curl','-s']+(['-o',f] if f else [])+[u],'burl':[burl,'-s']+(['-o',f] if f else [])+[u],'xh':['xh','--ignore-stdin','-b']+(['-d','-q','-o',f] if f else [])+[u],
       'wget2':['wget2','-q','--no-hsts','-O',f or '-',u],'wget':['wget','-q','--no-hsts','-O',f or '-',u]}
    return {k:v for k,v in r.items() if k=='burl' or shutil.which(v[0])}
T={k:['/bin/true'] for k in('curl','burl')}
rows=[('start any program',T,n),('http, 6 bytes',get('http://good.test/small'),n),('https, 6 bytes',get('https://good.test/small'),n),('http, 300 MB to a file',get('http://good.test/big',tmp+'/out'),9),('https, 300 MB',get('https://good.test/big','/dev/null'),9)]
far=[('http, 6 bytes, 20 ms away',get('http://good.test/small'),n),('https, 6 bytes, 20 ms away',get('https://good.test/small'),n)]
out={'processor':next((l.split(':')[1].strip() for l in open('/proc/cpuinfo') if l.startswith('model name')),''),'rows':[]}
def measure(rows):
    for name,progs,k in rows:
        progs=dict(progs,again=progs['curl']);R={p:([],[]) for p in progs};order=list(progs)
        for p in order: run(progs[p])
        for _ in range(k):
            random.shuffle(order)
            for p in order:
                t,m=run(progs[p]);R[p][0].append(t);R[p][1].append(m)
        r={p:{'ms':round(st.median(a),2),'slowest':round(max(a),2),'mb':round(st.median(b),1)} for p,(a,b) in R.items()};out['rows'].append({'name':name,**r})
        print(f'{name:28}'+'  '.join(f"{p} {v['ms']:.2f} ms ({v['slowest']:.0f}) {v['mb']:.1f} MB" for p,v in r.items()),flush=True)
try:
    measure(rows);sh('tc qdisc add dev lo root netem delay 10ms');measure(far)
finally: ap.terminate();ap.wait();shutil.rmtree(tmp)
if '--json' in sys.argv: json.dump(out,open(sys.argv[sys.argv.index('--json')+1],'w'),indent=1)
