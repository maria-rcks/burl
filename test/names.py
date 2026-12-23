"""src/names.blood against glibc's getaddrinfo: random zones, hosts files, resolv.conf settings, addresses and routes.
usage (root, throwaway container with blood): names.py [SETUPS] [SEED]   About a minute for 200 setups on 16 processors.
Then the name servers send damaged replies, or none, and the lookup must neither crash nor hang."""
import os,random,socket,struct,subprocess,sys,tempfile,threading,time,json
here=os.path.dirname(os.path.abspath(__file__))
MAIN='''/// For the test alone: prints what `names.resolve` says about each argument.
namespace lookup

pub fn main() -> u8 {
    provide { std.Unsafe } { provide { std.sys.SystemFs, std.sys.SystemStdio, std.sys.SystemEnv, std.os.Libc, std.sys.Clock.Live, std.sys.Net.Live, std.sys.Poll.Live, std.sys.Random.Live, names.Source } {
        for a in std.os.args() {
            let ipv4 = a.starts_with("4:")
            let host = if ipv4 { a[2..].clone() } else { a.clone() }
            let said: str = match names.resolve(host, ipv4, std.sys.Clock.now() + 20_000_000_000) {
                .Found { addrs } => { let t = ""; for x in addrs { t.push(" "); t.push(x) }; t.trim().clone() },
                .Nobody => "nobody",
                .Late => "late",
                .NotMine { why } => "not mine: $why",
            }
            std.sys.Stdio.write_out("$a $said\\n") ?? ()
        }
        0 }
    }
}
'''
if 'INSIDE' not in os.environ:
    count=int(sys.argv[1]) if len(sys.argv)>1 else 200;seed=int(sys.argv[2]) if len(sys.argv)>2 else random.randrange(10**6);P=tempfile.mkdtemp();os.mkdir(P+'/src')
    text=open(here+'/../package.blood').read().replace('entry: "burl.main"','entry: "lookup.main"');text=text if '"getsockname"' in text else text.replace('"memcpy"','"memcpy", "getsockname"')
    open(P+'/package.blood','w').write(text);subprocess.run(f'cp {here}/../package.lock {P}/; cp {here}/../src/names.blood {P}/src/',shell=True,check=True);open(P+'/src/main.blood','w').write(MAIN)
    subprocess.run('blood pkg fetch >/dev/null && blood build lookup.main -o lookup >/dev/null',shell=True,check=True,cwd=P)
    def one(i,bad): return subprocess.run(['unshare','-n','-m','--uts',sys.executable,__file__,P+'/lookup','4' if bad else '1',str(seed+i)],env=dict(os.environ,INSIDE='1',**({'BAD':'1'} if bad else {})),capture_output=True,text=True).stdout
    from concurrent.futures import ThreadPoolExecutor
    wrong=0
    # These always run: with their silent servers an early version waited without end.
    KEPT=[1,50,90,5000,5003,5007]
    for bad,n in((False,count),(True,count//4)):
        tot=[0]*4;shown=0
        with ThreadPoolExecutor(2*os.cpu_count()) as ex:
            for o in ex.map(lambda i:one(i,bad),list(range(n))+([k-seed for k in KEPT] if bad else [])):
                L=o.splitlines()
                if not L or not L[-1].startswith('SUM'): wrong+=1;print('FAILED',o[-300:]);continue
                if len(L)>1 and shown<5: shown+=1;print('\n'.join(L[:-1])[:900])
                tot=[a+int(b) for a,b in zip(tot,L[-1].split()[1:])]
        wrong+=tot[3];print(f'{n+len(KEPT)*bad} setups{" with damaged replies" if bad else ""}, {tot[0]} lookups: {tot[1]} '+('answered in time' if bad else 'the same')+f', {tot[2]} left to the C library, {tot[3]} '+('crashed or hung' if bad else 'different'))
    print('seed',seed);sys.exit(wrong>0)
look=sys.argv[1];secs=float(sys.argv[2]);seed=int(sys.argv[3]);BAD=bool(os.environ.get('BAD'));r2=random.Random(seed+7);r=random.Random(seed);sh=lambda c:subprocess.run(c,shell=True,check=True,stderr=subprocess.DEVNULL)
D=tempfile.mkdtemp()
def put(path,text): p=D+'/'+path.replace('/','_');open(p,'w').write(text);subprocess.run(['mount','--bind',p,path],check=True)
os.path.exists('/etc/gai.conf') or open('/etc/gai.conf','w').close()
sh('ip link set lo up; ip link add d0 type dummy; ip link set d0 up')
V4=r.sample(['192.0.2.7/24','10.1.2.3/8','172.16.5.5/16','169.254.9.9/16','100.64.0.9/10'],r.randrange(0,4));V6=r.sample(['2001:db8:1::7/64','fd00:1::7/64','fe80::7/64','2002:c000:207::7/48','2600:1f00::9/40'],r.randrange(0,4))
for a in V4: sh(f'ip addr add {a} dev d0')
for a in V6: sh(f'ip addr add {a} dev d0 nodad')
if V4 and r.random()<.8: subprocess.run('ip route add default dev d0',shell=True,stderr=subprocess.DEVNULL)
if [a for a in V6 if not a.startswith('fe80')] and r.random()<.8: subprocess.run('ip -6 route add default dev d0',shell=True,stderr=subprocess.DEVNULL)
r4=lambda:r.choice(['192.0.2.%d','10.9.8.%d','172.16.5.%d','169.254.3.%d','8.8.4.%d','127.0.0.%d','100.64.7.%d'])%r.randrange(1,250)
r6=lambda:r.choice(['2001:db8:1::%x','2001:db8:ffff::%x','fd00:1::%x','fd77::%x','2002:c000:207::%x','2600:1f00::%x','2600:1f00:abcd:1::%x','2a00:1450:4001:80b::%x','2001:0:53aa::%x','fec0::%x'])%r.randrange(1,65000)
W=['web','api','a-b','x_y','deep.sub','one','two','three','long'*12,'up'];DOM=['corp.test','lab.test','example.test']
zone={}
def names(): return r.choice(W)+'.'+r.choice(DOM)
for _ in range(40):
    n=names();k=r.randrange(12)
    zone[n]={'a':[r4() for _ in range(r.choice([0,1,1,1,2,4]))],'aaaa':[r6() for _ in range(r.choice([0,0,1,1,2,4]))],'cname':r.choice([names() for _ in range(3)]) if k==0 else None,'rcode':r.choice([2,5]) if k in(1,3) else 0,'only':r.choice(['a','aaaa']) if k in(2,4,5) else None}
def enc(n): return b''.join(bytes([len(l)])+l.encode() for l in n.split('.') if l)+b'\0'
def serve(ip):
    s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM);s.bind((ip,53))
    while True:
        q,who=s.recvfrom(4096);i=12;L=[]
        while q[i]: L.append(q[i+1:i+1+q[i]].decode('latin1'));i+=1+q[i]
        qt=struct.unpack('>H',q[i+1:i+3])[0];n='.'.join(L).lower();body=b'';cnt=0;own=b'\xc0\x0c';rc=3;hop=n
        for _ in range(6):
            z=zone.get(hop)
            if not z: rc=3 if hop==n else 0;break
            rc=z['rcode'] or (2 if z['only'] and {'a':1,'aaaa':28}[z['only']]!=qt else 0)
            if z['cname'] and z['cname']!=hop:
                e=enc(z['cname']);body+=own+struct.pack('>HHIH',5,1,60,len(e))+e;cnt+=1;own=e;hop=z['cname'];continue
            for a in (z['a'] if qt==1 else z['aaaa'] if qt==28 else []):
                d=socket.inet_pton(socket.AF_INET if qt==1 else socket.AF_INET6,a);body+=own+struct.pack('>HHIH',qt,1,60,len(d))+d;cnt+=1
            break
        if rc: body=b'' if rc!=0 and cnt==0 else body
        if BAD:
            m=bytearray(q[:2]+struct.pack('>HHHHH',0x8180|rc|(0x200 if r2.random()<.1 else 0),1,cnt,0,0)+q[12:i+5]+body);k=r2.randrange(6)
            if k==0: continue
            if k in(1,2):
                for _ in range(r2.randrange(1,6)): m[r2.randrange(2,len(m))]=r2.randrange(256)
            if k==3: m=m[:r2.randrange(len(m))]
            if k==4: s.sendto(bytes([m[0]^1])+bytes(m[1:]),who)
            s.sendto(bytes(m),who);continue
        s.sendto(q[:2]+struct.pack('>HHHHH',0x8180|rc,1,cnt,0,0)+q[12:i+5]+body,who)
for ip in('127.0.0.53','127.0.0.54'): threading.Thread(target=serve,args=(ip,),daemon=True).start()
put('/etc/nsswitch.conf','passwd: files\nhosts: '+r.choice(['files dns','files dns','files mdns4_minimal [NOTFOUND=return] dns','files  dns # x'])+'\n')
put('/etc/gai.conf','# nothing\n')
hosts='127.0.0.1 localhost\n::1 localhost ip6-localhost\n'
for _ in range(r.randrange(8)): hosts+=f"{r.choice([r4,r6])()}\t{names()} {r.choice(W)} # c\n"
if r.random()<.5: hosts+='::1 six.corp.test six\n127.0.1.1 own.corp.test own\n2001:db8:1::9 far.corp.test\n'+r.choice(['::1 both.corp.test\n192.0.2.44 both.corp.test\n','127.0.0.21 both.corp.test\n::1 both.corp.test\n2001:db8:1::8 both.corp.test\n'])
for n in 'six.corp.test','own.corp.test','far.corp.test': zone[n]={'a':[r4()],'aaaa':[r6()],'cname':None,'rcode':0,'only':None}
put('/etc/hosts',hosts)
res=r.choice(['','# c\n'])+f"nameserver 127.0.0.{r.choice([53,53,53,9])}\nnameserver 127.0.0.54\n"+r.choice(['','search corp.test\n','search lab.test corp.test\n','domain example.test\n','search .\n'])+r.choice(['','options ndots:2\n','options edns0 trust-ad\n','options timeout:1 attempts:1\n','options ndots:0\n','options attempts:0\n'])
res=res+'options timeout:1 attempts:1\n' if BAD else res;put('/etc/resolv.conf',res);sh('hostname '+r.choice(['box','box.corp.test']))
G='''import socket,sys
for a in sys.argv[1:]:
    v4=a.startswith('4:');h=a[2:] if v4 else a
    try: L=[x[4][0] for x in socket.getaddrinfo(h,0,socket.AF_INET if v4 else 0,socket.SOCK_STREAM)]
    except (OSError,UnicodeError) as e: L=[]
    print(a,' '.join(dict.fromkeys(L)) or 'nobody')'''
n=same=left=diff=0;t0=time.time();Q=list(zone)
while time.time()-t0<secs:
    b=[]
    for _ in range(12):
        x=r.choice([lambda:r.choice(Q),lambda:r.choice(Q),lambda:r.choice(W),lambda:r.choice(Q).split('.test')[0],lambda:r.choice(['localhost','six','own','nosuch.test','nosuch','six.corp.test','both.corp.test','both.corp.test','far.corp.test','own.corp.test']),lambda:r.choice(Q)+'.',lambda:r.choice(Q).upper()])();b.append(('4:' if r.random()<.25 else '')+x)
    if BAD:
        t=time.time()
        try: p=subprocess.run([look]+b[:4],capture_output=True,text=True,timeout=45)
        except subprocess.TimeoutExpired: n+=4;diff+=1;print('HANGS',b[:4],res.replace('\n','; '));break
        n+=4;t=time.time()-t
        if p.returncode or len(p.stdout.splitlines())!=4 or t>40: diff+=1;print('CRASH',p.returncode,round(t,1),b[:4],p.stderr[-200:])
        else: same+=4;left+=p.stdout.count('not mine')
        continue
    pa=subprocess.run([sys.executable,'-c',G]+b,capture_output=True,text=True);a=pa.stdout.splitlines();o=subprocess.run([look]+b,capture_output=True,text=True).stdout.splitlines()
    if len(a)!=len(b) or len(o)!=len(b): print('BROKEN',len(a),len(o),pa.stderr[-300:]);diff+=1;continue
    for x,y in zip(a,o):
        n+=1
        if 'not mine' in y: left+=1
        elif x==y: same+=1
        else: diff+=1;print('DIFF',repr(x),'OURS',repr(y),'|',V4,V6,res.replace('\n','; ')) if diff<3 else None
print('SUM',n,same,left,diff)
