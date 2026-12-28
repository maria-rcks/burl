"""Compare a curl replacement with the original on a local test server.

usage: compare.py CANDIDATE [-k TEXT] [-v] [--jobs N]   (runs as N processes; about 15 s)
Each case runs once per program in its own empty folder against its own server, so requests, files, output, errors
and exit codes can all be compared. Ports and times are evened out before comparing.
AGAIN means the result is the same, but the server was asked twice (README, "Asked twice").
"""
import argparse,concurrent.futures as cf,os,re,shutil,socket,ssl,subprocess,sys,tempfile,threading,time
R=lambda s,b=b'',h='':(f'HTTP/1.1 {s}\r\n{h}Content-Length: {len(b)}\r\n\r\n').encode()+b
BIG=bytes(range(256))*4000
def routes(path,port,n):
    if path.startswith('/odd'): return b'HTTP/1.1 302 Found\r\nLocation: '+ODD[int(path[4:])].encode()+b'\r\nContent-Length: 6\r\n\r\nmoved\n'
    p=path.split('?')[0]
    return {
    '/':R('200 OK',b'hello\n','Content-Type: text/plain\r\n'),'/empty':R('200 OK'),'/big':R('200 OK',BIG,'Content-Type: application/octet-stream\r\n'),
    '/404':R('404 Not Found',b'nope\n'),'/500':R('500 Internal Server Error',b'boom\n'),'/503once':R('503 Busy',b'later\n') if n==1 else R('200 OK',b'finally\n'),
    '/503':R('503 Busy',b'later\n'),'/429after':R('429 Slow',b'x','Retry-After: 1\r\n') if n==1 else R('200 OK',b'ok\n'),
    '/chunked':b'HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n5\r\nhello\r\n6;ext=1\r\n world\r\n0\r\n\r\n',
    '/trailers':b'HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\nTrailer: X-T\r\n\r\n5\r\nhello\r\n0\r\nX-T: yes\r\n\r\n',
    '/chunkcut':b'HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n5\r\nhel','/chunkbad':b'HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\nzz\r\nhello\r\n0\r\n\r\n',
    '/chunkbad2':b'HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n5\r\nhello\r\nzz\r\n\r\n',
    '/close':b'HTTP/1.1 200 OK\r\nConnection: close\r\n\r\nuntil close','/nolen':b'HTTP/1.1 200 OK\r\n\r\nno length','/http10':b'HTTP/1.0 200 OK\r\nContent-Type: a/b\r\n\r\nold',
    '/short':b'HTTP/1.1 200 OK\r\nContent-Length: 50\r\n\r\nonly this','/long':b'HTTP/1.1 200 OK\r\nContent-Length: 4\r\n\r\nfour and more',
    '/nothing':b'','/garbage':b'SSH-2.0-OpenSSH\r\n','/badstatus':b'HTTP/1.1 abc\r\n\r\n','/noreason':b'HTTP/1.1 200\r\nContent-Length: 2\r\n\r\nok','/lf':b'HTTP/1.1 200 OK\nContent-Length: 3\nX-A: b\n\nabc',
    '/fold':b'HTTP/1.1 200 OK\r\nX-A: b\r\n  more\r\nContent-Length: 2\r\n\r\nok','/continue':b'HTTP/1.1 100 Continue\r\n\r\nHTTP/1.1 200 OK\r\nContent-Length: 2\r\n\r\nok',
    '/early':b'HTTP/1.1 103 Early Hints\r\nLink: </a>\r\n\r\nHTTP/1.1 200 OK\r\nContent-Length: 2\r\n\r\nok','/204':b'HTTP/1.1 204 No Content\r\nX: y\r\n\r\n','/304':b'HTTP/1.1 304 Not Modified\r\nContent-Length: 9\r\n\r\n',
    '/twolen':b'HTTP/1.1 200 OK\r\nContent-Length: 2\r\nContent-Length: 3\r\n\r\nabc','/samelen':b'HTTP/1.1 200 OK\r\nContent-Length: 2\r\nContent-Length: 2\r\n\r\nabc','/commalen':b'HTTP/1.1 200 OK\r\nContent-Length: 2, 2\r\n\r\nabc','/twoloc':b'HTTP/1.1 302 F\r\nLocation: /a\r\nLocation: /b\r\nContent-Length: 0\r\n\r\n','/sameloc':b'HTTP/1.1 302 F\r\nLocation: /\r\nLocation: /\r\nContent-Length: 0\r\n\r\n','/200loc':b'HTTP/1.1 200 OK\r\nLocation: /x\r\nContent-Length: 2\r\n\r\nok','/404loc':b'HTTP/1.1 404 No\r\nLocation: ftp://x/\r\nContent-Length: 2\r\n\r\nno','/neglen':b'HTTP/1.1 200 OK\r\nContent-Length: -2\r\n\r\nabc','/latin':b'HTTP/1.1 200 OK\r\nX-N: caf\xe9\r\nContent-Type: t/caf\xe9\r\nContent-Length: 2\r\n\r\nok',
    '/crin':R('200 OK',b'x','A: b\rc\r\n'),'/crname':R('200 OK',b'x','A\rb: c\r\n'),'/crend':b'HTTP/1.1 200 OK\r\nA: b\r\r\nContent-Length: 1\r\n\r\nx','/crline':b'HTTP/1.1 200 OK\r\nContent-Length: 1\r\n\rx\n\r\ny','/crstatus':b'HTTP/1.1 200 O\rK\r\nContent-Length: 1\r\n\r\nx','/nulh':R('200 OK',b'x','A: b\0c\r\n'),'/nulcr':R('200 OK',b'x','A: b\0\rc\r\n'),'/crnul':R('200 OK',b'x','A: b\r\0c\r\n'),'/nulstatus':b'HTTP/1.1 200 O\0K\r\nContent-Length: 1\r\n\r\nx','/hex17one':b'HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n10000000000000005\r\nhello\r\n0\r\n\r\n','/hex18':b'HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n000000000000000005\r\nhello\r\n0\r\n\r\n','/hex17big':b'HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n0ffffffffffffffff\r\nhello\r\n0\r\n\r\n',
    '/nul':R('200 OK',b'a\0b\xff\n'),'/ctspace':R('200 OK',b'x','Content-Type:   text/html; charset=utf-8  \r\n'),'/twoct':R('200 OK',b'x','Content-Type: a/a\r\nContent-Type: b/b\r\n'),
    '/headcut':b'HTTP/1.1 200 OK\r\nContent-Le','/gzip':R('200 OK',b'\x1f\x8bnot really','Content-Encoding: gzip\r\n'),'/206':R('206 Partial Content',b'part','Content-Range: bytes 0-3/9\r\n'),
    '/r1':R('302 Found',b'moved\n','Location: /\r\n'),'/r2':R('301 Moved Permanently',b'x'*70000,'Location: /r1?a=b\r\n'),'/rabs':R('302 Found',b'',f'Location: http://127.0.0.1:{port}/404\r\n'),
    '/rel/a/b':R('302 Found',b'','Location: c?d=e\r\n'),'/rel/a/c':R('200 OK',path.encode()),'/rq':R('302 Found',b'','Location: ?z=1\r\n') if '?' not in path else R('200 OK',path.encode()),'/rup':R('302 Found',b'','Location: ../\r\n'),
    '/rcross':R('302 Found',b'',f'Location: http://localhost:{port}/echo\r\n'),'/loop':R('302 Found',b'','Location: /loop\r\n'),'/r303':R('303 See Other',b'','Location: /echo\r\n'),'/r307':R('307 Temporary',b'','Location: /echo\r\n'),'/r308':R('308 Permanent',b'','Location: /echo\r\n'),
    '/r302e':R('302 Found',b'','Location: /echo\r\n'),'/rspace':R('302 Found',b'','Location: /a b\r\n'),'/rftp':R('302 Found',b'','Location: ftp://127.0.0.1:1/x\r\n'),'/rdead':R('302 Found',b'gone','Location: http://127.0.0.1:1/x\r\n'),'/rnohost':R('302 Found',b'','Location: http://Nosuch.invalid/x\r\n'),'/rempty':R('302 Found',b'x','Location: \r\n'),'/rnoloc':R('302 Found',b'x'),
    '/rchunk':b'HTTP/1.1 302 Found\r\nLocation: /\r\nTransfer-Encoding: chunked\r\n\r\n3\r\nabc\r\n0\r\n\r\n','/rclose':b'HTTP/1.1 302 Found\r\nLocation: /\r\nConnection: close\r\n\r\nbye','/rct':R('302 Found',b'','Location: /204\r\nContent-Type: old/type\r\n'),'/rfrag':R('302 Found',b'','Location: /#top\r\n'),
    '/rodd':R('302 Found',b'','Location: /x{1}[2]|\\\\?a={b} c\r\n'),'/rutf':b'HTTP/1.1 302 Found\r\nLocation: /caf\xc3\xa9?q=\xc3\xa9\r\nContent-Length: 0\r\n\r\n','/rdots':R('302 Found',b'','Location: /q/../r/./s/..\r\n'),'/r10':b'HTTP/1.0 302 Found\r\nLocation: /r1b\r\n\r\n','/r1b':R('302 Found',b'','Location: /rcross\r\n'),'/r10k':b'HTTP/1.0 302 Found\r\nConnection: keep-alive\r\nContent-Length: 0\r\nLocation: /echo\r\n\r\n','/rq0':R('302 Found',b'','Location: /x?\r\n'),'/hex17':b'HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n00000000000000005\r\nhello\r\n0\r\n\r\n','/hexbig':b'HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\nffffffffffffFFFF\r\nhello\r\n0\r\n\r\n','/hexlong':b'HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n0000000000000005\r\nhello\r\n0\r\n\r\n','/201loc':R('201 Created',b'made','Location: /\r\n'),'/a%20b':R('200 OK',b'space\n'),
    }.get(p)
class Server:
    def __init__(s,tls=None):
        s.l=socket.socket();s.l.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1);s.l.bind(('127.0.0.1',0));s.l.listen(64);s.port=s.l.getsockname()[1]
        s.log=[];s.n={};s.tls=tls;threading.Thread(target=s.run,daemon=True).start()
    def run(s):
        while True:
            try: c,_=s.l.accept()
            except OSError: return
            threading.Thread(target=s.serve,args=(c,),daemon=True).start()
    def serve(s,c):
        try:
            c.settimeout(8)
            if s.tls: c=s.tls.wrap_socket(c,server_side=True)
            buf=b''
            while True:
                while b'\r\n\r\n' not in buf:
                    d=c.recv(65536)
                    if not d: return
                    buf+=d
                head,buf=buf.split(b'\r\n\r\n',1)
                m=re.search(rb'(?i)\r\ncontent-length: *(\d+)',head);need=int(m[1]) if m else 0
                while len(buf)<need: buf+=c.recv(65536)
                body,buf=buf[:need],buf[need:]
                meth,path=head.split(b'\r\n')[0].decode('latin1').split(' ')[:2]
                s.log.append(head+b'\r\n\r\n'+body);k=path.split('?')[0];s.n[k]=s.n.get(k,0)+1
                if k=='/echo': r=R('200 OK',head+b'\r\n\r\n'+body)
                elif k=='/slowhead': time.sleep(3);r=R('200 OK',b'late')
                elif k=='/slowbody': c.sendall(b'HTTP/1.1 200 OK\r\nContent-Length: 10\r\n\r\nabc');time.sleep(3);return
                elif k=='/reset': c.setsockopt(socket.SOL_SOCKET,socket.SO_LINGER,b'\1\0\0\0\0\0\0\0');c.close();return
                elif k=='/dribble':
                    for b in R('200 OK',b'slow bytes\n','X-S: 1\r\n'): c.sendall(bytes([b]));time.sleep(.002)
                    continue
                else: r=routes(path,s.port,s.n[k])
                if r is None: r=R('404 Not Found',b'none\n')
                if meth=='HEAD' and k!='/echo': r=r.split(b'\r\n\r\n')[0]+b'\r\n\r\n'
                c.sendall(r)
                low=r.split(b'\r\n\r\n')[0].lower()
                if not(b'content-length' in low or b'chunked' in low or b' 204' in low[:14] or b' 304' in low[:14]) or k in('/short','/chunkcut','/long','/chunkbad','/chunkbad2','/twolen','/neglen','/headcut'): return
        except (OSError,ValueError,ssl.SSLError): pass
        finally:
            try: c.shutdown(socket.SHUT_RDWR)
            except OSError: pass
            c.close()
W='%{http_code} %{size_download} %{content_type} %{url_effective} %{redirect_url} %{num_redirects} %{scheme} %{http_version} %{method} %{exitcode} %{errormsg} %{remote_ip} %{ssl_verify_result} %{response_code}\\n'
P=['/','/samelen','/commalen','/twoloc','/sameloc','/200loc','/404loc','/empty','/big','/404','/500','/chunked','/trailers','/chunkcut','/chunkbad','/chunkbad2','/close','/nolen','/http10','/short','/long','/nothing','/garbage','/badstatus','/noreason','/lf','/fold','/continue','/early','/204','/304','/twolen','/neglen','/latin','/crin','/crname','/crend','/crline','/crstatus','/nulh','/nulcr','/crnul','/nulstatus','/hex17one','/hex18','/hex17big','/nul','/ctspace','/twoct','/headcut','/gzip','/206','/r1','/r2','/rabs','/rel/a/b','/rq','/rup','/rcross','/r303','/r307','/r302e','/rspace','/rftp','/rempty','/rnoloc','/rchunk','/rclose','/rct','/rfrag','/201loc','/reset','/dribble','/echo','?x=1','','/a%20b','/x?y=1&z=%41#frag','/../x','/./x','/a/../b','/.hidden','/a..b','/?','/x?#f','/?#','/x??','/x?&','/rq0','/r10','/r10k','/early','/hex17','/hexbig','/hexlong','/a/%2e%2e/b','/a/b/..','/a/.','/..','/a/..?x=/../','/a|b^c`d\"e<f>','/rodd','/rutf','/rdots']
ODD=['http:evil.example:8080/end','http:x','HTTP:/x','http:','page:2','a.b-c+d:x','1:2','mailto:x@y.test','x y:z','./a:b','?a:b','#a:b','/a:b',':x','é:x','http:\\\\127.0.0.1\\x','javascript:0','//127.0.0.1:1/x','x'*50+':y']
# A handoff would also give identical output. Check that these stay native.
NO_METER=[['--no-progress-meter']+flags+['http://127.0.0.1:{port}'+path] for flags,path in [
    ([], '/'), (['-I'], '/'), (['-fL'], '/r1'), (['-f'], '/404'), (['--fail-with-body'], '/404'),
    (['-o','/dev/null','-w','%{http_code}'], '/404'), (['-D','-'], '/chunked'), ([], '/short'),
    (['-s','-f'], '/404'), (['-sS','-o','out'], '/'), (['-f','-sS'], '/404')]]
GLOBOFF=[flags+['http://127.0.0.1:{port}'+path] for flags,path in [
    (['-gsS'], '/echo?tag[]=a&tag[]=b'), (['-sS','--globoff'], '/echo?filter[name]={x,y}'),
    (['-sSg','-w','%{url_effective}'], '/items/[1-3]/{a,b}#part[0]'),
    (['-gsS'], r'/echo?raw=\[abc\]'), (['-gsS'], '/echo?unclosed=['),
    (['-gsSG','--data-urlencode','q=a b'], '/echo?x[]=1'),
    (['-gsS','--path-as-is'], '/a/../echo?arr[0]=x'), (['-gsSL'], '/r1?ids[]=2'),
    (['-gsSI'], '/?tags[]=x'), (['-gfsS'], '/404?item[0]=1'),
    (['-gsS','--fail-with-body'], '/404?item={a,b}'), (['-gsS'], '/short?ids[]=2')]]
URL_QUERY=[['-sS','--url-query',value]+flags+['-w','%{url}|%{url_effective}','http://127.0.0.1:{port}'+path]
           for value,flags,path in [
    ('+raw', [], '/echo'), ('+a=b&c=d', [], '/echo'),
    ('+a=%2F%7e%20%25&b=one+two', [], '/echo?old=%2F#part'),
    ('q=x y', ['--url-query','+x=%3D&y=2','--url-query','=/'], '/echo#frag'),
    ('+first=1', ['--url-query','+next=&flag','--url-query','last=a+b'], '/echo?old=1'),
    ('+q=%23%26%3F', ['-I'], '/'), ('+q=bad', ['-f'], '/404'), ('+a=b', ['-L'], '/r1'),
    ('a b+%2F&é', [], '/echo'), ('=a b+%2F&é', [], '/echo?old=one#frag'),
    ('=a=b', ['--url-query','bare','--url-query','k=v','--url-query','=+x'], '/echo#part'),
    ('=@literal', [], '/echo'), ('==', [], '/echo'), ('plain', ['-I'], '/'),
    ('a/b', ['-f'], '/404'), ('=again', ['-L'], '/r1'),
    ('q=a b+%2F&é', [], '/echo'), ('q=one', ['--url-query','q=two words','--url-query','empty='], '/echo?old=%2F#part'),
    ('a.b-1_~=x=y#z', [], '/echo#frag'), ('v=@literal', ['-G'], '/echo?existing=1'),
    ('q=abc', ['-I'], '/'), ('q=a/b', ['-L'], '/r1'), ('q=missing', ['-f'], '/404'),
    ('q=bad', ['--fail-with-body'], '/404'), ('filter=x', ['-g'], '/echo?tags[]=a')]]
MIXED_GET=[['-sS']+flags+['-w','%{method}|%{url}|%{url_effective}','http://127.0.0.1:{port}'+path]
           for flags,path in [
    (['-G','--url-query','q=drop','--data','a=b&c=d'], '/echo'),
    (['-G','--data-binary','x=one+two%2F&x=two','--url-query','q=drop'], '/echo?old=%2F#frag'),
    (['-G','-d','k=v','--url-query','q=drop','--data-ascii','a=1&b=2&c=3'], '/echo?old=1&'),
    (['-G','--url-query','q=drop','-d','verbose'], '/echo'),
    (['-G','--data','verbose','--url-query','q=drop','-d','k=v'], '/echo?old=%2F#frag'),
    (['-G','-d','k=v','--url-query','q=drop','--data-ascii','flag.A-1_~'], '/echo'),
    (['-G','--data-binary','a=b','--url-query','q=x','-d','v=one'], '/echo'),
    (['-G','-d','v=one','--url-query','q=x','--data-binary','a=b'], '/echo'),
    (['-G','--url-query','q=drop','--data-ascii','a=one+two%2F','--data-binary','a=two'], '/echo?old=%2F#frag'),
    (['-G','--url-query','q=drop','--data-binary','a=b'], '/echo'),
    (['--data-binary','x=one+two%2F','--data-binary','empty=','--url-query','q=drop','-G'], '/echo?old=%2F#frag'),
    (['-G','--url-query','q=drop','--data-ascii','a=b'], '/echo'),
    (['--data-ascii','x=one+two%2F','--data-ascii','empty=','--url-query','q=drop','-G'], '/echo?old=%2F#frag'),
    (['-G','--url-query','q=drop','-d','a=b'], '/echo'),
    (['--data','x=one+two%2F','--url-query','q=drop','-G'], '/echo?old=%2F#frag'),
    (['-G','-da=one','--url-query','q=drop','--data','a=two','-d','empty='], '/echo?old=1&'),
    (['-G','--url-query','q=drop','--data-urlencode','x=a b+%'], '/echo'),
    (['--data-urlencode','first=é','--url-query','+a=b&c=d','-G'], '/echo?old=%2F#part'),
    (['--url-query','one=1','--data-urlencode','x=a','-G','--url-query','two=2',
      '--data-urlencode','x=b','--data-urlencode','empty='], '/echo?existing=1&'),
    (['-G','--data-urlencode','=a=b','--url-query','drop','--data-urlencode','plain text'], '/echo#frag'),
    (['-G','--url-query','q=drop','--data-urlencode','value=@literal','-L'], '/r1'),
    (['-fG','--data-urlencode','x=a/b','--url-query','q=drop'], '/404')]]
MIXED_HEAD=[['-sS']+flags+['-w','%{method}|%{url}|%{url_effective}|%{http_code}|%{size_download}|%{num_redirects}',
                           'http://127.0.0.1:{port}'+path] for flags,path in [
    (['-IG','--url-query','q=x','--data-raw','@flag.A-1_~','--data-binary','a=b'], '/echo'),
    (['-IG','--url-query','q=x','--data-raw','@foo=one+two%2F&n=2&n=3','--data-binary','e=f'], '/echo'),
    (['-IG','--data-raw','x=one+two%2F&x=two','--url-query','q=x','-d','e=f'], '/echo'),
    (['-IG','--data-ascii','e=f','--data-raw','a=1&b=2&c=3','--url-query','q=x'], '/echo?old=1'),
    (['-IG','-d','a=b&c=d','--url-query','q=drop'], '/echo?old=1'),
    (['-IG','--url-query','q=drop','--data-binary','a=b&c=d'], '/echo'),
    (['-IG','--data-binary','verbose','--url-query','q=drop'], '/echo?old=1&'),
    (['-IG','--url-query','q=drop','--data-raw','flag.A-1_~','--data-binary','k=v'], '/echo?old=1&'),
    (['-IG','--url-query','q=drop','--data-raw','@foo=one+two%2F','--data-binary','key=value'], '/echo?old=1&'),
    (['-IG','--data-binary','a=one','--data-raw','a=two','--url-query','q=drop'], '/echo?old=%2F#frag'),
    (['-IG','--data-binary','a=one','--data','a=two','--data-binary','empty=','--url-query','q=drop'], '/echo?old=1&'),
    (['-IG','--url-query','q=drop','-da=one','--data-binary','a=two'], '/echo'),
    (['-IG','--url-query','q=drop','--data-binary','a=b'], '/echo'),
    (['-IG','--data-binary','a=one','--url-query','q=drop','--data-binary','a=two'], '/echo?old=1&'),
    (['-IG','--url-query','q=drop','-da=one','--data-ascii','a=two','--data','empty='], '/echo?old=1&'),
    (['-IG','--data-ascii','a=b','--url-query','q=drop'], '/echo'),
    (['-IG','--url-query','q=drop','--data','a=one','-d','a=two'], '/echo?old=1#frag'),
    (['-IG','-d','a=b','--url-query','q=drop'], '/echo'),
    (['-GI','--url-query','q=x','--data-raw','x=y'], '/echo'),
    (['-IG','--data-raw','x=one+two&b=%2F','--url-query','q=drop'], '/echo?old=%2F#frag'),
    (['-IG','--url-query','q=drop','--data-raw','@literal'], '/echo?old=1&'),
    (['-IG','--data-raw','@data','--url-query','q=drop'], '/echo?old=1#frag'),
    (['-GI','--url-query','q=x','--data-urlencode','x=y'], '/echo'),
    (['-I','--data-urlencode','x=a b+%','--url-query','q=drop','-G'], '/?old=%2F#frag'),
    (['-G','--url-query','+a=b&c=d','--data-urlencode','x=é','--data-urlencode','x=two','-I'], '/?old=1&'),
    (['-IGL','--url-query','q=x','--data-urlencode','value=a/b'], '/r1?old=1#part'),
    (['-GIL','--data-urlencode','value=@literal','--url-query','q=x'], '/r2'),
    (['-fIG','--url-query','q=x','--data-urlencode','value=a/b'], '/404')]]
MIXED_RAW=[['-sS']+flags+['-w','%{method}|%{url}|%{url_effective}|%{http_code}',
                          'http://127.0.0.1:{port}'+path] for flags,path in [
    (['-G','--data-raw','@literal','--url-query','q=drop','-d','a=b'], '/echo'),
    (['-G','-d','a=b','--url-query','q=drop','--data-raw','@literal'], '/echo?old=%2F#frag'),
    (['-G','--data-raw','@data','--data-raw','a=b','--url-query','q=x','-d','v=one'], '/echo'),
    (['-G','--data-raw','@foo=bar&n=2','--url-query','q=drop','-d','e=f'], '/echo'),
    (['-G','-d','e=f','--url-query','q=drop','--data-raw','@foo=bar&n=2'], '/echo?old=%2F#frag'),
    (['-G','--url-query','q=drop','--data-raw','a=b&c=d','--data','e=f'], '/echo'),
    (['-G','--data-binary','a=b','--url-query','q=x','--data-raw','v=one&x=two'], '/echo?old=%2F#frag'),
    (['-G','--data-raw','verbose','--url-query','q=drop','-d','k=v'], '/echo'),
    (['-G','-d','k=v','--data-raw','verbose','--url-query','q=drop'], '/echo?old=%2F#frag'),
    (['-G','--data-raw','@foo=bar','--url-query','q=drop','-d','key=value'], '/echo'),
    (['-G','-d','key=value','--data-raw','@foo=bar','--url-query','q=drop'], '/echo?old=%2F#frag'),
    (['-G','--data-binary','a=b','--url-query','q=x','--data-raw','v=one'], '/echo'),
    (['-G','--data-ascii','a=b','--url-query','q=x','--data-raw','v=one'], '/echo'),
    (['-G','-d','a=b','--url-query','q=x','--data-raw','v=one'], '/echo'),
    (['-G','--data-raw','v=one','--url-query','q=x','--data','a=b'], '/echo'),
    (['-G','--data-raw','a=one','--url-query','q=x','--data-raw','@data'], '/echo'),
    (['-G','--url-query','q=x','--data-raw','a=one+two%2F','--data-binary','a=two','--data-raw','empty='], '/echo?old=1&'),
    (['-G','--url-query','q=x','--data-raw','@literal'], '/echo'),
    (['-G','--data-raw','@literal','--url-query','q=x'], '/echo?old=1#frag'),
    (['-G','--url-query','q=x','--data-raw','@data'], '/echo'),
    (['-G','--url-query','q=drop','--data-raw','a=b&c=d'], '/echo'),
    (['--data-raw','a=one+two&b=%2F','--url-query','+q=drop','-G'], '/echo?old=%2F#frag'),
    (['--data-raw','x=1','-G','--url-query','q=x','--data-raw','x=2','--data-raw','empty='], '/echo?old=1&'),
    (['-GL','--url-query','q=x','--data-raw','flag&x=%23'], '/r1?old=1#frag'),
    (['-fG','--data-raw','x=y','--url-query','q=x'], '/404'),
    (['-G','--fail-with-body','--url-query','q=x','--data-raw','x=y'], '/404')]]
MIXED_QUERY=MIXED_GET+MIXED_HEAD+MIXED_RAW
MIXED_HANDOFF=[['-sS']+flags+['http://127.0.0.1:{port}/echo'] for flags in [
    ['-G','-d','a=b&c=d','--url-query','q=x','--data-binary','@-'],
    ['-G','--data','@data','--url-query','q=x','-d','a=b&c=d'],
    ['-G','-d','a=b&&c=d','--url-query','q=x'],
    ['-G','-d','a=b&','--url-query','q=x'],
    ['-G','--data','&a=b','--url-query','q=x'],
    ['-G','--data','a=b&=d','--url-query','q=x'],
    ['-G','--data-binary','a=b&c=','--url-query','q=x'],
    ['-G','-d','flag&c=d','--url-query','q=x'],
    ['-G','-d','a=b&c=%0A','--url-query','q=x'],
    ['-G','-d','verbose','--url-query','q=x','--data-binary','@-'],
    ['-G','-d','verbose','--url-query','q=x','--data-urlencode','k=v'],
    ['-G','-d','','--url-query','q=x'],
    ['-G','--url-query','q=x','--data-ascii','a+b'],
    ['-G','--data-binary','a&b','--url-query','q=x'],
    ['-G','-d','bad%','--url-query','q=x'],
    ['-G','--data-raw','verbose','--url-query','q=x','-d','@-'],
    ['-G','-d','@data','--data-raw','verbose','--url-query','q=x'],
    ['-G','--data-raw','','--url-query','q=x','-d','k=v'],
    ['-G','-d','k=v','--url-query','q=x','--data-raw','a+b'],
    ['-G','--data-raw','a&b','--url-query','q=x','-d','k=v'],
    ['-G','--data-raw','bad%','--url-query','q=x','-d','k=v'],
    ['-G','--data-raw','@foo=bar','--url-query','q=x','-d','@-'],
    ['-G','--data-binary','@data','--data-raw','@foo=bar','--url-query','q=x'],
    ['-G','--data-raw','@foo=%0A','--url-query','q=x','-d','key=value'],
    ['-G','--data-raw','@-','--url-query','q=x','-d','a=b'],
    ['-G','--data-raw','@bad%','--url-query','q=x','-d','a=b'],
    ['-G','--data-raw','@literal','--url-query','q=x','-d','@-'],
    ['-G','-d','@data','--url-query','q=x','--data-raw','@literal'],
    ['-G','--data-binary','a=b','--url-query','q=x','--data-raw','v=one&x='],
    ['-G','--data-raw','@a=b&c=','--url-query','q=x','-d','e=f'],
    ['-G','--data-raw','@a=b&c=%0A','--url-query','q=x','-d','e=f'],
    ['-G','--data-raw','@foo=bar&n=2','--url-query','q=x','-d','@-'],
    ['-G','-d','@data','--url-query','q=x','--data-raw','@foo=bar&n=2'],
    ['-G','--data-raw','a=b&&c=d','--url-query','q=x','-d','e=f'],
    ['-G','--data-raw','a=b&c=%0A','--url-query','q=x','-d','e=f'],
    ['-G','--data-raw','a=b&c=d','--url-query','q=x','-d','@-'],
    ['-G','-d','@data','--url-query','q=x','--data-raw','a=b&c=d'],
    ['-G','--data-raw','a=b','--url-query','q=x','--data-binary','@-'],
    ['-G','--data','a=b','--url-query','q=x','--data-raw','x=%0A'],
    ['--data-binary','a=b','--url-query','q=keep'],
    ['-G','--data-urlencode','v=one','--url-query','q=x','--data-binary','a=b'],
    ['-G','-d','v=one','--url-query','q=x','--data-binary','@-'],
    ['-G','--data-binary','a=b','--data-ascii','@data','--url-query','q=x'],
    ['-G','--data-binary','a=b','--url-query','q=x','-d','v=%0A'],
    ['-G','--url-query','q=x','--data-binary','a=%0A'],
    ['-G','--data-binary','@-','--url-query','q=x'],
    ['--data-ascii','a=b','--url-query','q=keep'],
    ['-G','--url-query','q=x','--data-ascii','a=%0A'],
    ['-G','--data-ascii','@-','--url-query','q=x'],
    ['-d','a=b','--url-query','q=keep'],
    ['-G','--url-query','q=x','-d','a=%0A'],
    ['-G','--data','a=b#frag','--url-query','q=x'],
    ['-G','-d','@-','--url-query','q=x'],
    ['-G','--url-query','q=x','--data','@data'],
    ['--data-raw','x=y','--url-query','q=keep'],
    ['-GI','--url-query','q=x','--data-raw','x=y','--data-binary','@data'],
    ['-G','--url-query','q=x','--data-raw','@literal#frag'],
    ['-G','--data-raw','x=y','--url-query','field@data'],
    ['-G','-d','@data','--data-raw','x=y','--url-query','q=drop'],
    ['-G','--data-raw','x=y','--url-query','q=drop','--data-binary','@data'],
    ['-G','--data-raw','x=y','--url-query','q=x','--data-urlencode','v=one'],
    ['-G','--url-query','q=x','--data-urlencode','v=one','--data-raw','x=y'],
    ['-G','--url-query','q=x','--data-raw','x=%0A'],
    ['-G','--data-raw','x=a#frag','--url-query','q=x'],
    ['--url-query','q=keep','--data-urlencode','body=a b'],
    ['--data-urlencode','body=a b','--url-query','q=keep'],
    ['-G','--url-query','x=y','--data-urlencode','field@data'],
    ['-G','--data-urlencode','@data','--url-query','x=y'],
    ['-G','--data-urlencode','v=one','--url-query','field@data'],
    ['-G','--url-query','x=y','--data-urlencode','v=one','-d','other=two'],
    ['-G','-d','other=two','--data-urlencode','v=one','--url-query','x=y'],
    ['-G','--url-query','q=x','--data-urlencode','bad&name=v'],
    ['-GI','--url-query','q=x','--data-urlencode','field@data'],
    ['-IG','--data-urlencode','x=y','--url-query','field@data'],
    ['-GI','--url-query','q=x','--data-urlencode','bad&name=v'],
    ['-G','--data-urlencode','a=b','--url-query','q=x','--data-urlencode','field@data']]]
RAW_HANDOFF=[['-sS','--url-query',raw,'http://127.0.0.1:{port}/echo'] for raw in [
    '+', '+a=%', '+q=%xz', '+x=a#frag', '+name@data', '+a=b&&c=d', '+q=a b', '+q=%0d%0A']]
def cases():
    U='http://127.0.0.1:{port}'
    for option in ['-d', '--data-ascii', '--data-binary', '-H', '-w']:
        for path in ['@data', '@missing']:
            file_args = [option, path]
            query = ['--url-query', 'q=x']
            for flags in [file_args+query, query+file_args]:
                yield ['-sSG']+flags+[U+'/echo']
    yield ['-sSG','-d@data','-A','--url-query',U+'/echo']
    yield from MIXED_QUERY
    yield from MIXED_HANDOFF
    yield from URL_QUERY
    # Empty query pieces are version dependent.
    for values in [[''], ['='], ['', 'next'], ['first', '=', 'last'], ['=', '='], ['first', '']]:
        for path in ['/echo', '/echo?old=1#part']:
            yield ['-sS']+[a for v in values for a in ('--url-query',v)]+['-w','%{url_effective}',U+path]
    for flags in [['--url-query','bare','-d','body'], ['--url-query','=x','--url-query','name@data'],
                  ['--url-query','+raw','-d','body'], ['--url-query','q=x','-d','body'], ['-d','body','--url-query','q=x'],
                  ['--url-query','q=x','-G','-d','a=b'], ['--url-query','+a=b','--url-query','field@data'],
                  ['--url-query','@data'], ['--url-query','field@data'], ['--url-query','@missing'],
                  ['--url-query','q=x','--url-query','field@data'], ['--url-query','q=x','-d','@data']]:
        yield ['-sS']+flags+[U+'/echo']
    yield from RAW_HANDOFF
    yield from GLOBOFF
    yield ['-sS',U+'/echo?glob-control={a,b}']
    yield ['-sS',U+'/echo?glob-control=[1-2]']
    yield from NO_METER
    yield ['--no-progress-meter','-o','none/out',U+'/']
    yield ['--no-progress-meter','-D','none/h',U+'/']
    yield ['--no-progress-meter','--retry','1',U+'/503once']
    for p in P:
        yield ['-sS',U+p];yield ['-fsSL',U+p,'-o','out'];yield ['-sSi',U+p];yield ['-sSLi',U+p,'-w',W];yield ['-sI',U+p];yield ['-s','-o','/dev/null','-w',W,U+p];yield ['-sSL','-D','h','-o','out',U+p,'-w',W]
    for i in range(len(ODD)):
        for a in [['-sSL'],['-sSL','-w',W],['-s','-w',W],['-sSLi','-H','Authorization: Bearer t'],['-fsSL','-o','out']]: yield a+[U+f'/odd{i}']
    for p in ['/trailers','/chunked','/big','/early','/rchunk']: yield ['-sSD','-',U+p];yield ['-sSLD','-',U+p,'-w',W];yield ['-sSLND','-',U+p]
    for p in ['/','/r1','/r2','/404']: yield ['-sSfIL',U+p];yield ['-sSfi',U+p];yield ['-sS','--fail-with-body',U+p,'-w',W];yield ['-sSD','-',U+p];yield ['-sSD','-','-o','o',U+p,'-w',W];yield ['-sO',U+p+'file.txt'];yield ['-sSfLO',U+p]
    for a in [['-H','X-A: b'],['-H','X-A:b'],['-H','x-empty;'],['-H','Accept:'],['-H','Accept: text/html'],['-H','User-Agent: me'],['-A','me/1'],['-A',''],['-H','Host: example.test'],['-e','http://r/'],['-b','a=b; c=d'],['-H','Cookie: q=1','-b','a=b'],['-r','0-3'],['-r','-5'],
              ['-d','a=1'],['-d','a=1','-d','b=2'],['-d',''],['-X','POST'],['-X','POST','-d','{"a":1}','-H','Content-Type: application/json'],['-X','PUT','-d','x'],['-X','DELETE'],['-X','PATCH','--data-raw','@x'],['-G','-d','q=1','-d','r=2'],['--data-urlencode','q=a b&c'],['--data-urlencode','a b/ü'],['-G','--data-urlencode','q=x y'],['--data-binary','@data'],['-d','@data'],
              ['--http1.1'],['-4'],['--compressed'],['-H','Authorization: Bearer t'],['-u','a:b'],['-H','bad header'],['-H','X: ü'],['-H','Content-Type: a/b'],['-H','Content-Length: 3'],['--max-time','5'],['-m','2.5'],['-m','0'],['-m','x'],['--connect-timeout','3'],['--noproxy','*'],['--path-as-is'],['-N'],['-q'],['--proto','=http,https'],['--proto','=https'],['-H'],['--nosuch'],['-Z'],['--url',U+'/'],['-F','a=b'],['-T','data'],['-H','@data'],['-v'],['--no-progress-meter']]:
        yield ['-sS',U+'/echo']+a;yield ['-sS','-i']+a+[U+'/echo?k=v']
    for p in ['/rcross','/r302e','/r303','/r307','/r308']:
        for a in [['-H','Authorization: Bearer t'],['-b','a=b'],['-H','Cookie: c=d'],['-d','a=1'],['-X','POST','-d','a=1'],['-H','X-K: v'],['-H','Content-Type: a/b','-d','x']]: yield ['-sSL',U+p,'-w','\n'+W]+a
    for h in ['X-Api-Key: k','Private-Token: k','X-Odd: 1','X-HTTP-Method-Override: DELETE','If-None-Match: "aB3dE5fG7hI9jK1lM3nO5"','Accept-Language: de','Proxy-Authorization: Basic eA==']: yield ['-sSL',U+'/echo','-H',h];yield ['-sSL',U+'/rcross','-H',h,'-w','\n'+W]
    for h in ['Authorization : x',' Authorization: x','Authorization\t: x','\tCookie: a=b','Accept;Authorization: x','Authorization;: x',': x',';','X Y: z','X(a): b','Authorization','X.y_z!: 1','X:a;b','X;y','ü: x']:
        for a in [['-sS',U+'/echo'],['-sSL',U+'/rcross','-w','\n'+W]]: yield a+['-H',h]
    for q in [['',''],['','x'],['x',''],['','x','y'],['','','x'],['a=1','','b'],['&b'],['&'],['?'],['a&']]:
        for u in ['/echo','/echo?a=1','/echo?','/echo?a=1&','/echo?&','/echo?a?']: yield ['-sSG',U+u]+[z for p in q for z in('-d',p)]
    for u in ['/#','#','/x#','/x?','/x?#','/x?#f']:
        for a in [[],['-L'],['-G','-d','a=1'],['-G','-d',''],['-G','-d','a','-d','']]: yield ['-sS',U+u,'-w',W]+a
    for u in ['/a%2fb%2F?x=%2f%2F','/a?x=%c3%A9','/%7e/%7E#%7e']:
        for a in [[],['-L'],['-G','-d','a=%2f%2F&b=%zz%2'],['-G','--data-urlencode','a=/é b'],['--path-as-is']]: yield ['-sS',U+u,'-w',W]+a
    for u in ['/a/.','/a/..','/a/../b','/.','/a/./b?x=/../y']:
        for a in [[],['-G'],['-G','-d','b'],['-O'],['-O','-L'],['-L']]: yield ['-sS','--path-as-is',U+u,'-w',W]+a
    for q in ['token=x','api_key=1','a=b&sig=z','q=hello','X-Amz-Signature=1','id=aB3dE5fG7hI9jK1lM3nO5','%74oken=1']: yield ['-sS',U+'/echo?'+q];yield ['-sSG','-d',q,U+'/echo']
    yield ['-sSL','--max-redirs','3',U+'/loop','-w',W];yield ['-sSL','--max-redirs','0',U+'/r1','-w',W];yield ['-sSL',U+'/loop','-o','out','-w',W];yield ['-sSLi','--max-redirs','2',U+'/loop']
    for a in [['--retry','2'],['--retry','2','-f'],['--retry','1','-f','--retry-delay','1'],['--retry','2','-o','out'],['--retry','3','--retry-max-time','1']]:
        for p in ['/503once','/429after','/404']+(['/503'] if a[1]!='3' else []): yield ['-sS',U+p,'-w',W]+a
    for u in [U+'/rdead',U+'/rnohost','http://127.0.0.1:1/a','http://localhost:1/','http://NoSuch.invalid./','https://127.0.0.1:1/','https://nosuch.invalid/','http://[::1]:1/']:
        for a in [[],['-f'],['-i'],['-I'],['-D','h','-o','out'],['-D','-'],['-o','sub'],['-O'],['-4'],['-m','3'],['--connect-timeout','2'],['--fail-with-body'],['--retry','1'],['--retry','1','--retry-connrefused'],['--retry','1','--retry-all-errors','-o','out'],['--retry','2','--retry-connrefused','--retry-max-time','1'],['--retry-connrefused'],['-H','Authorization: Bearer t'],['-b','a=b'],['-G','-d','q=1']]:
            yield ['-sSL',u,'-w',W]+a;yield ['-s',u]+a
    for p in ['/slowhead','/slowbody']:
        for a in [['-m','1'],['-fsSL','-m','1','-o','out'],['-i','-m','1'],['-m','1','--retry','1','-o','out']]: yield ['-sS',U+p,'-w',W]+a
    for u in ['http://127.0.0.1:1/','http://nosuch.invalid/','127.0.0.1:{port}/','localhost:{port}','LOCALHOST:{port}/','http://127.1:{port}/','http://u:p@127.0.0.1:{port}/echo','http://127.0.0.1:{port}/{{a,b}}','http://127.0.0.1:{port}/[1-2]','http://127.0.0.1:0{port}/','http://127.0.0.1:99999/','HTTP://127.0.0.1:{port}/','http:/127.0.0.1:{port}/','','http://','http://127.0.0.1:{port}/ü','http://127.0.0.1:{port}/a b','file:///etc/hostname','http://localhost:{port}/echo','http://127.0.0.1.:{port}/','http://[::1]:1/']:
        yield ['-sS',u,'-w',W]
    for p in ['/','/chunked','/trailers','/early','/continue','/r1','/r2','/rchunk','/404','/empty','/chunkbad','/garbage','/big']:
        for a in [[],['-i'],['-I'],['-L'],['-Li'],['-LI'],['-f'],['-fi']]: yield ['-sS','-o','sub','-w',W]+a+[U+p]
    yield ['-sSG','-d','',U+'/echo'];yield ['-sSG','-d','',U+'/echo?'];yield ['-sSG','-d','a=1',U+'/echo?']
    for p in ['/404','/500','/','/chunked','/empty','/short','/304']:
        for a in [['-s'],['-sS']]:
            for o in ['none/out','sub','out','/dev/full']: yield a+['--fail-with-body','-o',o,U+p,'-w',W];yield a+['--fail-with-body','-i','-o',o,U+p,'-w',W]
    yield ['-s',U+'/404','-f'];yield ['-s',U+'/short'];yield ['-S',U+'/'];yield [U+'/'];yield ['-sS'];yield [];yield ['--version'];yield ['-sS',U+'/',U+'/404'];yield ['-sS','-o','dir/none',U+'/'];yield ['-sS','-o','sub',U+'/'];yield ['-sS','--create-dirs','-o','dir/x',U+'/'];yield ['-sSo','x#1',U+'/'];yield ['-sSO',U+'/'];yield ['-sSD','nodir/h',U+'/']
    yield ['-sS','--resolve','made.up:{port}:127.0.0.1','http://made.up:{port}/echo'];yield ['-sS','-w','%%a%b\\q\\t%{nope}|%{http_code',U+'/'];yield ['-sS','-w','%{stderr}e%{stdout}o %{num_retries} %{url} %{filename_effective}','-o','out',U+'/'];yield ['-sS','-w','@fmt',U+'/'];yield ['-sS','-w','%{json}',U+'/empty'];yield ['-sSo','/dev/full',U+'/'];yield ['-sS','--',U+'/'];yield ['-sSfL','-oout',U+'/'];yield ['-sS','-Lo','out',U+'/r1'];yield ['-sSXPOST',U+'/echo','-dq=1']
A=argparse.ArgumentParser();A.add_argument('cand');A.add_argument('-k',default='');A.add_argument('-v',action='store_true');A.add_argument('--jobs',type=int,default=28);A.add_argument('--shard',type=int,default=-1);A.add_argument('--ref',default=os.environ.get('CURL','/usr/bin/curl'))
o=A.parse_args();o.cand=os.path.realpath(o.cand)
if o.shard<0:
    ps=[subprocess.Popen([sys.executable]+sys.argv+['--shard',str(i)],stdout=subprocess.PIPE,text=True) for i in range(o.jobs)]
    out=[p.communicate()[0] for p in ps];tot=[0,0,0,0]
    for t in out:
        L=t.splitlines()
        if not L or not L[-1].startswith('SUM '): print('SHARD FAILED',t[-600:]);tot[1]+=1;continue
        print('\n'.join(L[:-1])) if len(L)>1 else None
        for k,v in enumerate(L[-1].split()[1:]): tot[k]+=int(v)
    print(f'{tot[0]-tot[1]-tot[2]}/{tot[0]} identical, {tot[2]} identical but asked the server again, {tot[1]} different; {tot[3]} handled without the original')
    few=not o.k and tot[3]<tot[0]*.7
    if few: print('FAILED: burl handled too few of them for this to mean anything')
    sys.exit(tot[1]>0 or few)
base=tempfile.mkdtemp(prefix='burl-compare')
def norm(b,port):
    b=re.sub(rb'port \d+ \n',b'port N\n',b)
    b=b.replace(str(port).encode(),b'PORT')
    b=re.sub(rb'(after|in) \d+ m(illiseconds|s)',rb'\1 N ms',b)
    b=re.sub(rb'-{24}\w{22}',b'BOUNDARY',b);b=re.sub(rb'"(time_\w+|local_port|speed_\w+)":[\d.]+',rb'"\1":N',b)
    return re.sub(rb'(?s)  % Total.*',b'METER',b)
def one(prog,args,i,tag):
    s=Server();d=f'{base}/{i}{tag}';os.makedirs(d+'/sub');open(d+'/data','wb').write(b'l1\r\nl2\0x\n');open(d+'/fmt','w').write('%{http_code}\\n')
    env={k:v for k,v in os.environ.items() if 'proxy' not in k.lower()};env['HOME']=d;env['BURL_WHY']='1';env['BURL_ORIGINAL']=o.ref
    a=[x.replace('{port}',str(s.port)).replace('{{','{').replace('}}','}') for x in args]
    t=time.time()
    try: p=subprocess.run([prog]+a,cwd=d,env=env,stdin=subprocess.DEVNULL,capture_output=True,timeout=60);r=(p.returncode,p.stdout,p.stderr)
    except subprocess.TimeoutExpired: r=('timeout',b'',b'')
    t=time.time()-t
    err=r[2];why=b''
    if err.startswith(b'burl: original: '): why,err=err.split(b'\n',1)
    files={f:open(f'{d}/{f}','rb').read() for f in sorted(os.listdir(d)) if os.path.isfile(f'{d}/{f}')}
    s.l.close();time.sleep(0)
    reqs=[norm(x,s.port) for x in s.log]
    shutil.rmtree(d)
    return dict(rc=r[0],out=norm(r[1],s.port),err=norm(err,s.port),files={k:norm(v,s.port) for k,v in files.items()},reqs=reqs),why.decode(),t
C=[c for c in cases() if o.k in ' '.join(c)][o.shard::o.jobs]
# Other versions keep the original until their option precedence is verified.
mixed_native=any(c in MIXED_QUERY for c in C) and subprocess.check_output([o.ref,'-q','-V']).startswith(b'curl 8.14.1 ')
def case(i):
    a,_,ta=one(o.ref,C[i],i,'a');b,w,tb=one(o.cand,C[i],i,'b');return i,a,b,w,ta,tb
bad=nat=again=0
for i in range(len(C)):
    # A wait that ends exactly at the limit is a matter of one millisecond, in both.
    for _ in range(8 if '--retry-max-time' in C[i] else 2):
        i,a,b,w,ta,tb=case(i)
        if a==b: break
    nat+=not w
    d=[k for k in a if a[k]!=b[k]]
    if abs(ta-tb)>.7: print('TIMING',round(ta,1),round(tb,1),C[i],w)
    if d==['reqs'] and w and b['reqs'][-len(a['reqs']):]==a['reqs'] and b['reqs'][:len(b['reqs'])-len(a['reqs'])]==a['reqs'][:len(b['reqs'])-len(a['reqs'])]: again+=1;print('AGAIN',' '.join(C[i])[:70],w)
    elif d:
        bad+=1;print('DIFF',d,' '.join(C[i])[:150],w)
        for k in d:
            print('    orig:',repr(a[k])[:260 if not o.v else 3000]);print('    ours:',repr(b[k])[:260 if not o.v else 3000])
    elif w and (C[i] in NO_METER or C[i] in GLOBOFF or C[i] in URL_QUERY or (mixed_native and C[i] in MIXED_QUERY)): bad+=1;print('DIFF unexpected handoff',C[i],w)
    elif not w and (C[i] in RAW_HANDOFF or C[i] in MIXED_HANDOFF): bad+=1;print('DIFF expected handoff',C[i])
    elif o.v: print('ok',C[i],w)
shutil.rmtree(base)
print('SUM',len(C),bad,again,nat)
