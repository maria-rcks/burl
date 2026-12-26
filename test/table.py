"""Turns results of bench.py into the table of docs/numbers.md and the picture and the count in README.md.
usage: table.py FIRST.json SECOND.json   Both files are kept as docs/numbers.json and docs/numbers-second.json.
It is a tie when burl and the best other program are closer than the noise: what curl differs from itself, at least 5%."""
import html,json,os,re,shutil,sys
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)));from races import races,words
root=os.path.dirname(os.path.dirname(os.path.abspath(__file__)));A,B=(json.load(open(f)) for f in sys.argv[1:3])
NAME={'curl':'curl 8.14.1','curl 8.24':'curl 8.24.0','xh 0.26':'xh 0.26.3','xh':'xh 0.24.0','wget2 2.3':'wget2 2.3.0','wget2':'wget2 2.2.0','wget':'wget 1.25.0','curlie':'curlie 1.8.2','httpie':'HTTPie 3.2.4','httpie-go':'httpie-go 0.7.0','aria2':'aria2 1.37.0','axel':'axel 2.17.14','pget':'pget 0.2.1','got':'got 0.7.0','hurl':'hurl 8.1.0','reqwest':'bare reqwest','hyper':'bare hyper'}
for key, version in A.get('versions', {}).items():
    NAME[key] = (key + ' ' + version).rstrip()
for key in ('os', 'versions', 'commit', 'processor', 'processors', 'kernel', 'rounds', 'libc', 'tls'):
    if A.get(key) != B.get(key):
        raise SystemExit(f'Cannot combine runs with different {key}')
BAR={'curl 8.24':'curl 8.24','xh 0.26':'xh','wget2 2.3':'wget2','httpie':'HTTPie','reqwest':'bare reqwest','hyper':'bare hyper'}
def show(v,unit):
    if unit in ('MB', 'MiB'): return f'{v:.1f} {unit}' if v<100 else f'{v:.0f} {unit}'
    return f'{v:.2f} ms' if v<1 else f'{v:.1f} ms' if v<100 else f'{v:.0f} ms'
rows=[]
def add(name,vals,unit,noise):
    us = vals['burl']
    best = min((k for k in vals if k in NAME), key=vals.get)
    b = vals[best]
    verdict='level' if abs(b-us)/min(b,us)<=noise else 'won' if us<b else 'lost'
    if verdict == 'level':
        say = f'tied with {NAME[best]}'
    else:
        delta = abs(us / b - 1)
        say = f'{delta:.0%} {"less" if us < b else "more"} than {NAME[best]}'
    # Keep the existing JSON keys. The large inputs are multiples of 1,048,576 bytes.
    title = name.replace('300 MB', '300 MiB').replace('900 MB', '900 MiB')
    rows.append(dict(name=name,title=title,vals=vals,unit=unit,verdict=verdict,say=say,best=best,noise=noise))
for J in (A,B):
    for x in J['rows']:
        if x['name']=='start any program': continue
        n=max(.05,abs(x['curl']['ms']-x['again']['ms'])/min(x['curl']['ms'],x['again']['ms']))
        add(x['name'],{k:v['ms'] for k,v in x.items() if isinstance(v,dict) and k!='again'},'ms',n)
first={x['name']:x for x in A['rows']}
for name,row in (('memory, http, 6 bytes','http, 6 bytes'),('memory, https, 6 bytes','https, 6 bytes'),('memory, https, 300 MB to a file','https, 300 MB to a file')): add(name,{k:v['mb'] for k,v in first[row].items() if isinstance(v,dict) and k!='again'},'MiB',.05)
add('size on disk, with its own libraries',A['size'],'MB',.05)
def table(keys,rows):
    out=['| Test | burl | '+' | '.join(NAME[k] for k in keys)+' | vs. best alternative |','|---|'+'---|'*(len(keys)+2)]
    for r in rows: out.append(f"| {r['title']} | "+' | '.join(show(r['vals'][k],r['unit']) if k in r['vals'] else '' for k in ['burl']+keys)+f" | {r['say']} |")
    return '\n'.join(out)
n={v:[r['name'] for r in rows if r['verdict']==v] for v in('won','level','lost')}
count=f"Best in {len(n['won'])} of {len(rows)} tests, tied in {len(n['level'])}, behind in {len(n['lost'])}."
def put(path,mark,text):
    s=open(path).read();a,b=f'<!-- {mark} -->\n',f'<!-- end {mark} -->';i=s.index(a)+len(a);j=s.index(b,i);open(path,'w').write(s[:i]+text+'\n'+s[j:])
every=[k for k in NAME if any(k in r['vals'] for r in rows)]
put(root+'/docs/numbers.md','count',count);put(root+'/docs/numbers.md','table',table(every,rows))
machine = f"{A['processors']} {A['processor']} vCPUs, Linux {A['kernel']}, {A.get('os', 'OS unrecorded')}, {A['date']}, burl at {A['commit']}."
noise = [f"{r['title']} ({r['noise']:.0%})" for r in rows if r['unit']=='ms' and r['noise']>=.055]
if noise: machine += ' The largest differences between curl medians were ' + ', '.join(noise) + '.'
put(root+'/docs/numbers.md','machine',machine)
NOTE='[All measurements and limitations](docs/numbers.md)'
# The picture: burl, curl and the six fastest others, each program once, in its faster version.
TESTS=[('Small file, http','http, 6 bytes'),('Small file, https','https, 6 bytes'),('5 MB to disk, https','https, 5 MB to a file'),('300 MiB to disk, http','http, 300 MB to a file'),('300 MiB, https','https, 300 MB'),('Memory, https','memory, https, 6 bytes')]
def bars(row):
    r=next(r for r in rows if r['name']==row);best={}
    for k,v in r['vals'].items():
        if k=='burl' or k not in NAME: continue
        b=BAR.get(k,k);best[b]=min(v,best.get(b,v))
    others=sorted((k for k in best if k!='curl'),key=best.get)[:6];return r['unit'],{'burl':r['vals']['burl'],'curl':best['curl'],**{k:best[k] for k in others}}
tests=[(t,*bars(row)) for t,row in TESTS]
for mode,svg in races('burl',tests).items(): open(f'{root}/docs/numbers-{mode}.svg','w').write(svg)
put(root+'/README.md','picture',f'''<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/numbers-dark.svg">
  <img src="docs/numbers-light.svg" alt="{html.escape(words(tests))}" width="760">
</picture>

{count} '''+NOTE)
for f,o in zip(sys.argv[1:3],('numbers.json','numbers-second.json')):
    if os.path.realpath(f)!=os.path.realpath(root+'/docs/'+o): shutil.copy(f,root+'/docs/'+o)
print(count);[print(' ',k+':',', '.join(v)) for k,v in n.items()]
for r in rows: print(f"{r['name']}: burl {show(r['vals']['burl'],r['unit'])}, curl {show(r['vals']['curl'],r['unit']) if 'curl' in r['vals'] else '-'}, best other {NAME[r['best']]} {show(r['vals'][r['best']],r['unit'])}, {r['verdict']}, noise {r['noise']*100:.0f}%")
