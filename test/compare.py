"""Compare burl with curl 8.14.1 on a local test server.

usage: compare.py CANDIDATE [-k TEXT] [-v] [--jobs N]   (runs as N processes; about 15 s)
Each case runs once per program in its own empty folder against its own server, so requests, files, output, errors
and exit codes can all be compared. Ports, times and speeds are evened out before comparing. A trap stands where the
original used to be looked for: burl has to do every call itself.
"""
import argparse,concurrent.futures as cf,os,re,shutil,socket,ssl,subprocess,sys,tempfile,threading,time
R=lambda s,b=b'',h='':(f'HTTP/1.1 {s}\r\n{h}Content-Length: {len(b)}\r\n\r\n').encode()+b
BIG=bytes(range(256))*4000
def routes(path,port,n):
    if path.startswith('/odd'): return b'HTTP/1.1 302 Found\r\nLocation: '+ODD[int(path[4:])].encode()+b'\r\nContent-Length: 6\r\n\r\nmoved\n'
    p=path.split('?')[0]
    return {
    '/':R('200 OK',b'hello\n','Content-Type: text/plain\r\n'),'/lastmod':R('200 OK',b'dated\n','Last-Modified: Tue, 02 Jan 2024 03:04:05 GMT\r\n'),'/etag':R('200 OK',b'tagged\n','ETag: "a-1"\r\n'),'/named':R('200 OK',b'named\n','Content-Disposition: attachment; filename="../given.txt"\r\n'),'/plain':R('200 OK',b'plain\n'),'/empty':R('200 OK'),'/big':R('200 OK',BIG,'Content-Type: application/octet-stream\r\n'),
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
def must(c):
    d=c.recv(65536)
    if not d: raise OSError('cut')
    return d
def packed(e):
    import gzip,zlib
    t=b'some text, some text, and more\n'*(1 if e!='big' else 40000);z=lambda b: gzip.compress(b,mtime=0)
    raw=zlib.compressobj(9,8,-15);bad=b'not compressed at all'
    b={'gzip':z(t),'x-gzip':z(t),'deflate':zlib.compress(t),'rawdeflate':raw.compress(t)+raw.flush(),'gzip2':z(z(t)),'identity':t,'nope':t,'badgzip':bad,'cutgzip':z(t)[:-12],'cutdeflate':zlib.compress(t)[:-8],'gzipchunked':z(t),'badbr':bad,'badzstd':bad,'empty':b'','big':z(t),
       'br':b'\x0b\x0f\x80some text, some text, and more\n\x03','zstd':b'(\xb5/\xfd \x1f\xf9\x00\x00some text, some text, and more\n'}[e]
    name={'rawdeflate':'deflate','gzip2':'gzip, gzip','badgzip':'gzip','cutgzip':'gzip','cutdeflate':'deflate','badbr':'br','badzstd':'zstd','empty':'gzip','big':'gzip'}.get(e,e)
    if e=='gzipchunked': return b'HTTP/1.1 200 OK\r\nContent-Encoding: gzip\r\nTransfer-Encoding: chunked\r\n\r\n'+b''.join(b'%x\r\n'%len(b[i:i+7])+b[i:i+7]+b'\r\n' for i in range(0,len(b),7))+b'0\r\n\r\n'
    return R('200 OK',b,'Content-Encoding: '+name+'\r\n')
def greet(x,*ports):
    # GSSAPI is something that burl doesn't offer a SOCKS proxy.
    if x[:1]==b'\5' and x[1:2] in b'\1\2\3' and len(x)==2+x[1]: return b'\5 '+bytes(m for m in x[2:] if m!=1)
    if x[:1] in (b'\4',b'\5'):
        for p in ports: x=x.replace(p.to_bytes(2,'big'),b'PORT')
    return x
def pipe(a,b):
    try:
        while True:
            d=a.recv(65536)
            if not d: break
            b.sendall(d)
    except OSError: pass
    try: b.shutdown(socket.SHUT_WR)
    except OSError: pass
def through(c,to,rest=b''):
    u=socket.create_connection(to);rest and u.sendall(rest);t=threading.Thread(target=pipe,args=(c,u),daemon=True);t.start();pipe(u,c);t.join(5);u.close()
class Server:
    def __init__(s,tls=None):
        s.l=socket.socket();s.l.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1);s.l.bind(('127.0.0.1',0));s.l.listen(64);s.port=s.l.getsockname()[1]
        s.log=[];s.n={};s.tls=tls;s.other=s.port;threading.Thread(target=s.run,daemon=True).start()
    def run(s):
        while True:
            try: c,_=s.l.accept()
            except OSError: return
            threading.Thread(target=s.serve,args=(c,),daemon=True).start()
    def serve(s,c):
        try:
            c.settimeout(8)
            if s.tls: c=s.tls.wrap_socket(c,server_side=True)
            buf=c.recv(65536)
            # The same port is a SOCKS proxy, for whom made-up names are this machine.
            if buf[:1]==b'\x04':
                while buf[8:].count(b'\0')<(2 if buf[4:7]==b'\0\0\0' else 1): buf+=must(c)
                s.log.append(buf);c.sendall(b'\0\x5a'+bytes(6));through(c,('127.0.0.1',int.from_bytes(buf[2:4],'big')));return
            if buf[:1]==b'\x05':
                s.log.append(buf)
                if 2 in buf[2:]:
                    c.sendall(b'\5\2');a=must(c);s.log.append(a);c.sendall(b'\1'+(b'\0' if a.endswith(b'pp') else b'\1'))
                    if not a.endswith(b'pp'): return
                else: c.sendall(b'\5\0')
                q=must(c);s.log.append(q);c.sendall(b'\5\0\0\1'+bytes(6));through(c,('127.0.0.1',int.from_bytes(q[-2:],'big')));return
            while True:
                while b'\r\n\r\n' not in buf:
                    d=c.recv(65536)
                    if not d: return
                    buf+=d
                head,buf=buf.split(b'\r\n\r\n',1)
                m=re.search(rb'(?i)\r\ncontent-length: *(\d+)',head);need=int(m[1]) if m else 0
                first=head.split(b' ')[1].split(b'?')[0];asks=re.search(rb'(?i)\r\nexpect: *100-c',head)
                # A server may refuse before the body comes, take it all without a word, or say yes.
                if first==b'/refuse': s.log.append(head);c.sendall(R('413 Too Large',b'too large\n','Connection: close\r\n'));c.settimeout(.3);need=0
                elif first==b'/no417' and asks: s.log.append(head);c.sendall(R('417 Expectation Failed',b'no\n'));continue
                elif asks and first!=b'/mute': c.sendall(b'HTTP/1.1 100 Continue\r\n\r\n')
                if re.search(rb'(?i)\r\ntransfer-encoding: *chunked',head) and first!=b'/refuse':
                    body=b''
                    while True:
                        while b'\r\n' not in buf: buf+=must(c)
                        size,buf=buf.split(b'\r\n',1);n=int(size,16)
                        while len(buf)<n+2: buf+=must(c)
                        body+=buf[:n];buf=buf[n+2:]
                        if not n: break
                    body=b'CHUNKED '+body
                else:
                    while len(buf)<need: buf+=must(c)
                    body,buf=buf[:need],buf[need:]
                if first==b'/refuse': return
                meth,path=head.split(b'\r\n')[0].decode('latin1').split(' ')[:2]
                if meth=='CONNECT':
                    s.log.append(head)
                    if b'bm86d2F5' in head: c.sendall(R('407 No',b'who?\n','Proxy-Authenticate: Basic realm="p"\r\n'));continue
                    c.sendall(b'HTTP/1.1 200 Tunnel\r\nX-Via: me\r\n\r\n');through(c,('127.0.0.1',int(path.rsplit(':',1)[1])),buf);return
                if path.startswith('http://'): path='/'+path.split('/',3)[3]
                s.log.append(head+b'\r\n\r\n'+body);k=path.split('?')[0];s.n[k]=s.n.get(k,0)+1
                if k in('/echo','/mute','/no417'): r=R('200 OK',head+b'\r\n\r\n'+body)
                elif k=='/cookies': r=R('200 OK',b'set\n','Set-Cookie: a=1\r\nset-cookie: b=2; Path=/deep; HttpOnly\r\nSet-Cookie: c="q r"; Max-Age=1000000\r\nSet-Cookie: gone=x; Max-Age=0\r\nSet-Cookie: s=1; Secure\r\nSet-Cookie: bad\r\nSet-Cookie: d=4; Domain=other.example\r\nSet-Cookie: e=5; expires=Wed, 01 Jan 2031 00:00:00 GMT; path=/\r\nSet-Cookie: a=2; Path=/\r\nSet-Cookie: __Host-h=1; Path=/\r\nSet-Cookie: far=1; expires=Fri, 01 Jan 2100 00:00:00 GMT\r\n')
                elif k=='/domains': r=R('200 OK',b'set\n','Set-Cookie: a=1; Domain=example.com\r\nSet-Cookie: b=1; Domain=.example.co.uk\r\nSet-Cookie: c=1; Domain=co.uk\r\nSet-Cookie: d=1; Domain=com\r\nSet-Cookie: e=1; Domain=b.example.com\r\nSet-Cookie: f=1; Domain=x.b.example.com\r\nSet-Cookie: g=1; Domain=ample.com\r\n')
                elif k=='/setgo': r=R('302 Go',b'','Set-Cookie: hop=1; Path=/\r\nLocation: http://localhost:%d/echo\r\n'%s.port)
                elif k=='/togo': r=R('302 Go',b'','Location: /echo/\xff\xe9?a=\xc3\r\n'.encode('latin1').decode('latin1')).replace('\xff\xe9?a=\xc3'.encode(),b'\xff\xe9?a=\xc3')
                elif k=='/oddcookie': r=R('200 OK',b'odd\n','Set-Cookie: o=ODD; Path=/\r\nX-Odd: ODD\r\nContent-Disposition: attachment; filename="ODD"\r\n').replace(b'ODD',b'\xff\xe9\xc3z')
                elif k=='/tofile': r=R('302 Go',b'','Location: file:///etc/passwd\r\n')
                elif k.startswith('/z/'): r=packed(k[3:])
                elif k.startswith('/to/'): _,_,code,where=k.split('/',3);r=R(code+' Go',b'moved\n','Location: '+{'here':'/echo','back':'http://127.0.0.1:%d/to/%s/here'%(s.port,code),'host':'http://localhost:%d/echo'%s.port,'port':'http://127.0.0.1:%d/echo'%s.other,'twice':'http://localhost:%d/to/%s/back'%(s.port,code)}[where]+'\r\n')
                elif k=='/basic': r=R('200 OK',b'in\n') if b'Authorization: Basic bWU6cHc=' in head else R('401 No',b'who?\n','WWW-Authenticate: Basic realm="x"\r\n')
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
def usual():
    """The calls that agents made most in two weeks on one machine, by shape, with every kind of answer."""
    U='http://127.0.0.1:{port}'
    F='%{http_code}\\n'
    for p in ['/','/404','/500','/r1','/r2','/to/302/host','/to/301/port','/empty','/big','/chunked','/short','/nothing','/loop','/rdead']:
        for a in [['-fsSL','-o','out'],['-s','-o','out','-w',F],['-fsSL','--max-time','20','-o','out','-w',F],['-fsSL','--max-time','20','-o','out'],['-s','-m','20','-o','/dev/null','-w',F],['-sf','-o','out'],
                  ['-s','-XPOST','-o','out','-w',F],['-fsS'],['-fsSO'],['-fsSL'],['-s'],['-sfL','-o','out'],['-sI'],[],['-L'],['-o','out'],['-LO'],['-I'],['-f'],['-sL','-o','/dev/null','-w','%{url_effective} %{time_total}'.replace(' %{time_total}','')],['-fsSL','--retry','2','--retry-delay','1','-o','out'],['-#','-o','out'],['-v'][:0]+['-sS','-i']]:
            q=p+('/' if 'O' in ''.join(x for x in a if x[0]=='-' and x[1:2]!='-') and p in('/',) else '')
            yield a+[U+(p+'name' if '-fsSO' in a or '-LO' in a else p)]
BODIES=[['-d','a=1'],['-d',''],['-d','a=1','-d','b=2&c'],['-d','@data'],['--data-binary','@data'],['--data-raw','@data'],['--data-ascii','@data'],['--data-urlencode','x=a b/é'],['--data-urlencode','@data'],['--data-urlencode','n@data'],['--data-urlencode','=a=b','-d','c'],
        ['--json','{"a":1}'],['--json','{"a":','--json','1}'],['--json','@data'],['--json','{}','-H','Accept: x/y'],['--json','{}','-H','content-type: x/y'],['-T','data'],['-T','-'],['-T','.'],['-T','large'],['--data-binary','@large'],['-d','@-'],['--data-binary','@-'],['-T','nosuch'],['-d','@nosuch'],
        ['-F','a=1'],['-F','a=1','-F','b=@data'],['-F','b=@data;type=text/plain;filename=x"y.txt'],['-F','b=<data'],['-F','a=1;type=text/html'],['-F','b=@data,fmt'],['-F','b=@data;headers="X-A: 1"'],['-F','b=@data;encoder=base64'],['-F','b=é= ;encoder=quoted-printable'],['--form-string','a=@x;type=y'],
        ['-F','=(;type=multipart/mixed','-F','a=1','-F','b=2','-F','=)'],['-F','b=@nosuch'],['-F','b=@-'],['-F','bad'],['-F','a="x;y"; type=a/b'],['-F','a=1','-H','Content-Type: multipart/x'],['-F','b=@pic.png'],['-F','b=@data','--form-escape','-F','q"r=1'],['-F','b=@large']]
METHODS=[[],['-X','POST'],['-X','PUT'],['-X','PATCH'],['-X','DELETE'],['-X','get'],['-X','OPTIONS']]
def sending():
    U='http://127.0.0.1:{port}'
    for b in BODIES:
        for m in METHODS: yield ['-sS']+m+b+[U+'/echo']
        for a in [['-i'],['-w',W+'%{size_upload} %{size_request} %{num_headers} %{size_header}'],['-H','Transfer-Encoding: chunked'],['-H','Expect:'],['-H','Expect: 100-continue'],['-0'],['-I'],['-G'],['-o','out'],['-s','-H','Content-Type: a/b'],['-r','2-4'],['-C','2']]: yield (['-sS'] if a!=['-o','out'] else [])+a+b+[U+'/echo']
        for p in ['/mute','/refuse','/no417','/404','/nothing','/up/','/up/?q']: yield ['-sS']+b+[U+p]
        yield ['-sSf']+b+[U+'/refuse'];yield b+[U+'/echo'];yield ['-sS','--expect100-timeout','0.1','-H','Expect: 100-continue']+b+[U+'/mute']
    short=[b for b in BODIES if b in(['-d','a=1'],['--data-binary','@data'],['-T','data'],['-T','-'],['-F','a=1','-F','b=@data'],['--json','{"a":1}'],['--data-binary','@large'])]+[[]]
    for code in ['301','302','303','307','308','300']:
        for where in ['here','host','port','twice']:
            for b in short:
                for a in [[],['-X','POST'],['-X','PUT'],['-X','DELETE'],['--post301','--post302','--post303']]+([['-I']] if not b else []): yield ['-sSL','-w',W]+a+b+[U+f'/to/{code}/{where}']
                yield ['-sSL','-u','me:pw','-H','X-Api-Key: k','-H','Authorization: Bearer t' if where!='here' else 'X: y','-H','Cookie: c=1','-b','s=x']+b+[U+f'/to/{code}/{where}']
    for where in ['here','host','port','twice']:
        for a in [['-u','me:pw'],['-u','me:pw','--location-trusted'],['-H','Authorization: Bearer t'],['-H','Authorization: Bearer t','--location-trusted'],['-H','Cookie: a=b'],['-b','s=x'],['-H','X-Api-Key: k'],['--oauth2-bearer','tok'],['-H','Host: made.up'],['-e','http://r/;auto'],['-e',';auto'],['--proto-redir','=https']]: yield ['-sSL','-w',W]+a+[U+f'/to/302/{where}']
        yield ['-sSL','http://u:p%40w@127.0.0.1:{port}'+f'/to/302/{where}'];yield ['-sS','-w','%{redirect_url}','http://u:pw@127.0.0.1:{port}'+f'/to/302/{where}']
    for a in [['-u','me:pw'],['-u','me:wrong'],['-u','me:pw','--anyauth'],['-u','me:pw','--anyauth','-d','x=1'],['-u','me:'],['-u',':'],['-u','me:pw','-f'],['-u','me:no','-f'],['-f'],['-u','me:pw','--basic'],['-u','me:pw','-H','Authorization: x']]: yield ['-sS',U+'/basic','-w',W]+a
    for a in [['-H','X: a\r\nY: b'],['-H','Content-Length: 5'],['-H','Content-Length: 1','-d','abc'],['-H','Content-Length: 3','-d','abc'],['-H','Content-Length: 0','-X','POST'],['-X','GET /x HTTP/1.1\r\nA:'],['-A','a\nb'],['-b','a=b\r\nX: y'],['-e','a\nb']][3:5]: yield ['-sS',U+'/echo']+a
def outputs():
    U='http://127.0.0.1:{port}'
    for a in [['-o','a','-o','b',U+'/',U+'/404'],[U+'/',U+'/empty'],['-O','-O',U+'/a',U+'/b'],['-O',U+'/a',U+'/'],['--remote-name-all',U+'/a',U+'/b'],['-o','a',U+'/','--next','-d','x=1',U+'/echo'],['-o','f#1',U+'/{{a,b}}'],['-o','f#1_#2',U+'/[1-2]/{{x,y}}'],[U+'/[a-c:2]'],[U+'/[01-03]'],[U+'/{{a'],[U+'/[5-1]'],[U+'/a}}'],
              ['-o','a','-o','b',U+'/'],['-f',U+'/404',U+'/'],['--fail-early','-f',U+'/404',U+'/'],['-T','{{data,fmt}}',U+'/up/'],['-T','data',U+'/up/','-T','fmt',U+'/up/'],['--url',U+'/','--url',U+'/404'],['--url','@urls'],['-K','conf',U+'/echo'],['-K','nosuch',U+'/echo'],['-K','badconf',U+'/echo'],
              ['--create-dirs','-o','n/e/w',U+'/'],['--output-dir','sub','-o','x',U+'/'],['--output-dir','no','-o','x',U+'/'],['--output-dir','no','--create-dirs','-O',U+'/x'],['--no-clobber','-o','data',U+'/'],['--no-clobber','-o','new',U+'/'],['--clobber','-O','-J',U+'/x'],['--skip-existing','-o','data',U+'/'],['--remove-on-error','-o','out',U+'/short'],
              ['-C','3','-o','data',U+'/206'],['-C','-','-o','data',U+'/206'],['-C','-','-o','data',U+'/'],['-C','-','-o','new',U+'/'],['-C','2',U+'/206'],['-C','-','-r','1-2',U+'/'],['-C','x',U+'/'],['-R','-o','out',U+'/lastmod'],['-z','Mon, 01 Jan 2024 00:00:00 GMT',U+'/lastmod'],['-z','-Mon, 01 Jan 2024 00:00:00 GMT',U+'/lastmod'],['-z','2030-01-01',U+'/lastmod'],['-z','nonsense',U+'/lastmod'],['-z','data',U+'/lastmod'],
              ['--etag-save','tag',U+'/etag'],['--etag-compare','fmt',U+'/echo'],['--etag-compare','nosuch',U+'/echo'],['--etag-save','tag','--etag-compare','tag',U+'/etag'],['-J','-O',U+'/named'],['-J','-O','-i',U+'/named'],['-J','-O',U+'/plain'],['--max-filesize','3',U+'/'],['--max-filesize','10M',U+'/'],['--max-filesize','1x',U+'/'],
              ['-D','h','-D','g',U+'/'],['-D','%',U+'/'],['-i','-D','-',U+'/'],['-i','-D','o','-o','o',U+'/'],['--stderr','e',U+'/nothing'],['--stderr','-',U+'/nothing'],['--raw',U+'/chunked'],['--ignore-content-length',U+'/close'],['--http0.9',U+'/garbage'],['-0',U+'/echo'],['--request-target','*','-X','OPTIONS',U],['--path-as-is',U+'/a/../echo'],
              ['--limit-rate','1M',U+'/'],['-Y','1','-y','5',U+'/'],['--connect-to','::127.0.0.1:{port}','http://made.up/echo'],['--connect-to','made.up:80:127.0.0.1:{port}','http://made.up/echo'],['--resolve','*:{port}:127.0.0.1','http://made.up:{port}/echo'],['--resolve','made.up:{port}','http://made.up:{port}/echo'],['--interface','127.0.0.1',U+'/echo'],['--interface','nosuch0',U+'/echo'],['--local-port','30000-40000',U+'/echo'],['-6',U+'/'],['--keepalive-time','5',U+'/'],['--no-keepalive',U+'/'],['--tcp-nodelay',U+'/'],
              ['--variable','v=a b','--expand-url',U+'/echo?{{{{v:url}}}}'],['--variable','%V','--expand-header','X: {{{{V:trim:b64}}}} {{{{V:json}}}}',U+'/echo'],['--variable','%NOPE',U+'/'],['--variable','%NOPE=d','--expand-data','{{{{NOPE}}}}',U+'/echo'],['--rate','100/s',U+'/',U+'/'],['--disallow-username-in-url','http://u:p@127.0.0.1:{port}/'],['--proto-default','http','127.0.0.1:{port}/'],['--proto','-http',U+'/'],['--proto','=nope',U+'/']]:
        yield ['-sS']+a
        yield a
    for a in [['--foo'],['-?'],['-d'],['--no-url','x'],['-m','x'],['--retry','-1'],['--max-redirs','-2'],['--retry','x'],['-o','',U],['--http3',U][:0]+['--fail','--fail-with-body',U],['-X','',U],['--create-file-mode','999',U],['--next',U],['--rate','0',U],['-w','@nosuch',U],['-H','@nosuch',U],['-sI','-d','x',U],['--tls-max','9',U],['--expect100-timeout','x',U],['-Y','x',U],['--local-port','9-1',U],['--sslv2',U+'/'],['--npn',U+'/'],['-o','-x',U+'/'],['-H','\u201cX: y',U+'/'],['ftp://127.0.0.1:1/x'][:0]+['nope://x/'],['http:///x'],['http://a b/'],['http://[::1/'],['http://127.0.0.1:x/'],['http://1.2.3.4.5:1/'],['http:////x/']]: yield a;yield ['-s']+a
def state():
    """Cookies, netrc, compression, proxies and what -v says."""
    U='http://127.0.0.1:{port}';L='http://localhost:{port}';X='http://127.0.0.1:{other}'
    J=['-c','jar']
    for a in [[U+'/cookies'],['-b','',U+'/cookies',U+'/echo'],J+[U+'/cookies'],J+[U+'/cookies',U+'/echo',U+'/deep/er/x',L+'/echo'],['-b','cookies',U+'/echo',L+'/echo',L+'/deep/x'],['-b','cookies']+J+[U+'/cookies',U+'/echo'],['-b','cookies','-j',U+'/echo'],['-b','cookies','-b','a=b; c=d',U+'/echo'],['-b','a=b','-b','c=d',U+'/echo'],
              ['-b','nosuch',U+'/echo'],['-b','headers',U+'/echo'],J+['-L',U+'/setgo'],J+['-L','-b','x=y',U+'/setgo'],['-b','cookies','-H','Cookie: own=1',U+'/echo'],['-b','cookies','-H','Host: localhost',U+'/echo'],J+['-H','Host: shop.example.co.uk',U+'/domains'],J+['-H','Host: a.b.example.com',U+'/domains',U+'/echo'],['-c','-',U+'/cookies'],['-c','no/jar',U+'/cookies'],J+[U+'/cookies','--next','-b','jar',U+'/echo'],J+['-b','cookies',L+'/cookies',L+'/echo','-v'][:-1]]: yield ['-sS']+a
    for f in ['net1','net2','net3','net4','nosuch']:
        for u in [U+'/echo',L+'/echo','http://bob@127.0.0.1:{port}/echo','http://bob:x@127.0.0.1:{port}/echo']:
            for o in [['--netrc-file',f],['--netrc-optional','--netrc-file',f]]: yield ['-sS']+o+[u]
        yield ['-sSL','--netrc-file',f,U+'/to/302/host'];yield ['-sS','--netrc-file',f,'-u','me:pw',U+'/echo']
    yield ['-sS','-n',U+'/echo'];yield ['-sS','--netrc-optional',U+'/echo']
    for e in ['gzip','x-gzip','deflate','rawdeflate','br','zstd','gzip2','identity','nope','badgzip','cutgzip','cutdeflate','gzipchunked','badbr','badzstd','empty','big']:
        for a in [['--compressed'],['--compressed','-o','out'],['--compressed','-w','%{size_download}'],[],['--compressed','--raw'],['--compressed','-I'],['--tr-encoding']]: yield ['-sS']+a+[U+'/z/'+e]
    P='127.0.0.1:{other}'
    for x in [['-x',P],['-x','http://'+P],['-x','http://pu:pp@'+P],['-x',P,'-U','pu:pp'],['-x',P,'-p'],['-x',P,'-p','-U','pu:pp'],['--proxy1.0',P],['--proxy1.0',P,'-p'],['-x',P,'--proxy-header','X-P: 1'],['-x',P,'-p','--proxy-header','X-P: 1','-H','X-Own: 2'],['-x',P,'-p','--proxy-header','User-Agent: p'],['-x',''],['-x',P,'--noproxy','*'],['-x',P,'--noproxy','127.0.0.0/8'],['-x',P,'--noproxy','localhost,x.y'],
              ['--socks4',P],['--socks4a',P],['--socks5',P],['--socks5-hostname',P],['-x','socks5h://pu:pp@'+P],['-x','socks4://pu@'+P],['--socks5',P,'-U','pu:bad'],['--preproxy','socks5h://'+P,'-x','127.0.0.1:{port}'],['-x','gopher://'+P],['-x','http://['],['-x','127.0.0.1:1'],['-x','nosuch.invalid:1'],['-x',P,'-p','--suppress-connect-headers'],['-x',P,'-U','pu:pp','--proxy-anyauth'],['-x',P,'-p','--proxy-user','no:way']]:
        for u in [['-i',U+'/echo'],['-i','-d','a=1',U+'/echo'],['-u','me:pw','-H','Authorization: Bearer t'][:2]+[L+'/echo'],['-L',U+'/to/302/host'],['-w',W+'%{http_connect} %{proxy_used}',U+'/']]: yield ['-sS']+x+u
    for v in ['http_proxy','HTTP_PROXY','all_proxy','ALL_PROXY','https_proxy']:
        for u in [U+'/echo',L+'/echo']: yield ['ENV '+v+'='+P,'-sS',u];yield ['ENV '+v+'='+P,'ENV no_proxy=localhost, .example','-sS',u];yield ['ENV '+v+'='+P,'-sS','--noproxy','',u]
    for f in ['data','nosuch','sub','large']:
        for a in [[],['-i'],['-I'],['-r','2-4'],['-r','-3'],['-C','2'],['-o','out'],['-w','%{http_code} %{size_download} %{scheme}']]: yield ['-sS']+a+['file://{dir}/'+f]
    yield ['-sS','-T','data','file://{dir}/new'];yield ['file://{dir}/data'];yield ['-sS','file://elsewhere/x'];yield ['-sSL',U+'/tofile']
    for a in [[U+'/'],['-d','a=1',U+'/echo'],['-L',U+'/r1'],['-u','me:pw',U+'/echo'],['-I',U+'/'],['-o','out',U+'/']]: yield ['-sv']+a;yield ['-s','--trace-ascii','t']+a;yield ['-s','--trace','-']+a
    for h in ['m\u00fcnchen','B\u00dcCHER.example','\u0441\u0442\u0440\u0430\u043d\u0430.\u0440\u0444','stra\u00dfe','\u4f8b\u3048']: yield ['-sS','--noproxy','x','-x',P,'http://'+h+':{port}/echo?q=\u00e9'];yield ['-sS','http://'+h+'.invalid/']
    for u in ['/chunked','/big','/trailers','/z/gzipchunked','/plain']:
        for m in ['1','5','6','11','4096']: yield ['-sS','--max-filesize',m,U+u];yield ['-sS','--compressed','-o','out','-w','%{size_download} %{exitcode}','--max-filesize',m,U+u]
    for b in [['-T','data'],['-T','{data,large}']]:
        # With several files curl asks for a second URL once for each, which burl doesn't.
        for u in [[U+'/echo',U+'/plain'],[U+'/echo','-T','data',U+'/echo'],[U+'/echo','-o','out',U+'/plain'],[U+'/404','--next',U+'/echo']][3 if '{' in b[1] else 0:]: yield ['-sS']+b+u
    yield ['-sS','-d','a',U+'/echo',U+'/echo'];yield ['-sS','--retry','1','-d','moo','-L',U+'/503once'];yield ['-sS','-F','a=@data',U+'/echo',U+'/echo']
    # Bytes that aren't UTF-8, here as Python has them in text.
    o='\udcff\udce9x\udcc3'
    for a in [['-o',o,U+'/'],['-o',o+'/'+o,'--create-dirs',U+'/'],['-d','a='+o,U+'/echo'],['--data-urlencode','n='+o,U+'/echo'],['--data-urlencode',o,U+'/echo'],['-G','-d',o,U+'/echo'],['-H','X-O: '+o,U+'/echo'],['-b','a='+o,U+'/echo'],['-A',o,'-e',o,U+'/echo'],['-u',o+':'+o,U+'/echo'],['-F','f='+o,U+'/echo'],['-F',o+'=@data;filename='+o,U+'/echo'],[U+'/echo/'+o+'?q='+o],['-d','@'+o,U+'/echo'],['-w',o,U+'/'],['-T',o,U+'/'],['--json',o,U+'/echo'],['-D',o,U+'/'],['-K','odd',U+'/echo'],['-L',U+'/togo'],['-c','jar',U+'/oddcookie',U+'/echo'],['-c',o,U+'/cookies'],['-w','%header{x-odd} %{json}'[:14],U+'/oddcookie'],['-OJ',U+'/oddcookie'],['--data-binary','@odd',U+'/echo'],['-F','f=@odd',U+'/echo'],[o]]: yield ['-sS']+a
def program():
    U='http://127.0.0.1:{port}'
    # the program in C that does the same
    for a in [[],['-v'],['-d','a=b&c=?"\\'],['-G','-d','q=ä'],['--data-binary','@bin'],['-I'],['-F','n=v','-F','f=@data;type=a/b;headers=X: y'],['-F','f=<data;filename=q','-F','(=)' ],['-T','data'],['-L','--post301','--max-redirs','-1','-e',';auto'],['-H','A: b','-H','C;','-u','me:pw','--digest'],
              ['--anyauth','--oauth2-bearer','t'],['-x',U,'--proxy-user','a:b','--proxy-header','P: q'],['-k','--tls-max','1.2','--tlsv1','--ciphers','AES256-SHA','-E','c.pem:pw','--ssl-reqd'],['-b','a=b','-b','c=d','-b','data','-c','jar','-j'],['-z','Tue, 02 Jan 2024 03:04:05 GMT','-R'],['-z','nonsense'],
              ['--limit-rate','50K','-y','3','-m','9','--connect-timeout','2.5','-4'],['--proto','=https,http','--resolve','a:80:127.0.0.1','--keepalive-time','7','--no-tcp-nodelay','--no-alpn'],['-Q','A','-Q','-B','-t','X=1','--mail-rcpt','b','--create-file-mode','0644','-l','-B'],['-s','-f','--compressed','--raw','-w','%{http_code}']]:
        yield a+[U+'/echo','--libcurl','s.c']
    yield ['-sS',U+'/',U+'/echo','--libcurl','-'];yield ['-sS',U+'/','--libcurl','nowhere/s.c'];yield ['-sS','http://a%00b/','--libcurl','s.c'];yield [U+'/','--libcurl','']
def cases():
    yield from program()
    yield from state()
    yield from usual()
    yield from sending()
    yield from outputs()
    yield from plain()
def plain():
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
    for a in [['made.onion'],['http://made.onion./','-i'],['--interface','good.test',U+'/echo'],['--interface','host!good.test',U+'/echo'],['--interface','lo',U+'/echo'],['--interface','none-such',U+'/echo'],['--proxy','socks5h://localhost/none/such',U+'/']]: yield ['-w',W]+a
    yield ['-sS','--resolve','made.up:{port}:127.0.0.1','http://made.up:{port}/echo'];yield ['-sS','-w','%%a%b\\q\\t%{nope}|%{http_code',U+'/'];yield ['-sS','-w','%{stderr}e%{stdout}o %{num_retries} %{url} %{filename_effective}','-o','out',U+'/'];yield ['-sS','-w','@fmt',U+'/'];yield ['-sS','-w','%{json}',U+'/empty'];yield ['-sSo','/dev/full',U+'/'];yield ['-sS','--',U+'/'];yield ['-sSfL','-oout',U+'/'];yield ['-sS','-Lo','out',U+'/r1'];yield ['-sSXPOST',U+'/echo','-dq=1']
A=argparse.ArgumentParser();A.add_argument('cand');A.add_argument('-k',default='');A.add_argument('--part',default='1/1',help='2/5 runs the second fifth');A.add_argument('--only',default='cases',help='usual, sending, outputs, plain, program or cases, which is all of them');A.add_argument('-v',action='store_true');A.add_argument('--jobs',type=int,default=28);A.add_argument('--shard',type=int,default=-1);A.add_argument('--ref',default=os.environ.get('CURL','/usr/bin/curl'))
o=A.parse_args();o.cand=os.path.realpath(o.cand)
if o.shard<0:
    ps=[subprocess.Popen([sys.executable]+sys.argv+['--shard',str(i)],stdout=subprocess.PIPE,text=True) for i in range(o.jobs)]
    out=[p.communicate()[0] for p in ps];tot=[0,0]
    for t in out:
        L=t.splitlines()
        if not L or not L[-1].startswith('SUM '): print('SHARD FAILED',t[-600:]);tot[1]+=1;continue
        print('\n'.join(L[:-1])) if len(L)>1 else None
        for k,v in enumerate(L[-1].split()[1:]): tot[k]+=int(v)
    print(f'{tot[0]-tot[1]}/{tot[0]} identical, {tot[1]} different')
    sys.exit(tot[1]>0)
base=tempfile.mkdtemp(prefix='burl-compare')
def meter(m):
    # The last line of each meter without what depends on time: how much came and went.
    last=m[0].rstrip(b'\n').split(b'\r')[-1].split()
    return b'METER '+b' '.join(last[:6])+b'\n'
def norm(b,port,other):
    b=re.sub(rb'/tmp/burl-compare\w+/\d+[ab]',b'DIR',b)
    # Of what -v says only the wire itself has to be the same, with how it was cut left out.
    b=re.sub(rb'(?m)^(?:\*|== Info:|[{}] \[|(?:=>|<=) (?:Send|Recv) data).*\n',b'',b)
    # The port is in the hex of --trace too.
    b=re.sub(rb'(?m)^([0-9a-f]{4}): [0-9a-f ]{47} ',rb'\1: ',b)
    b=b.replace(str(port).encode(),b'PORT').replace(str(other).encode(),b'OTHER')
    b=re.sub(rb'port \d+ \n',b'port N\n',b)
    b=re.sub(rb'(after|in) \d+ m(illiseconds|s)',rb'\1 N ms',b)
    b=re.sub(rb'-{24}\w{22}',b'BOUNDARY',b);b=re.sub(rb'"(time_\w+|local_port|speed_\w+)":[\d.]+',rb'"\1":N',b);b=re.sub(rb'cnonce="[^"]*"|response="[^"]*"',b'',b)
    b=re.sub(rb'"curl_version":"[^"]*"',b'',b)
    # curl shows the login of -u in the URL after a redirect. burl doesn't, on purpose.
    b=b.replace(b'http://me:pw@',b'http://')
    b=re.sub(rb'\b\d{10}\b',lambda m: b'IN-DAYS' if abs(int(m[0])-time.time()-1000000)<60 else m[0],b)
    b=b.replace(b'== Info: Connection #0 to host 127.0.0.1 left intact\n',b'')
    b=re.sub(rb'(\r[ \d]{3} [^\r\n]*?\d)(curl: \()',rb'\1\n\2',b)
    b=re.sub(rb'(?:\*\* Res[^\n]*\n)?  % Total[^\n]*\n[^\n]*Speed\n(?:\r[^\r\n]*)+\n?',meter,b)
    return re.sub(rb'(?m)^\r[ \d]{3} [^\r\n]*\n',lambda m:meter([m[0]]),b)
TRAP=base+'/trap';open(TRAP,'w').write('#!/bin/sh\necho "TRAP: burl called the original" >&2; exit 99\n');os.chmod(TRAP,0o755)
def one(prog,args,i,tag):
    s=Server();s2=Server();s.other=s2.port;s2.other=s.port;d=f'{base}/{i}{tag}';os.makedirs(d+'/sub');open(d+'/data','wb').write(b'l1\r\nl2\0x\n');open(d+'/fmt','w').write('%{http_code}\\n');os.utime(d+'/data',(1e9,1e9));open(d+'/large','wb').write(b'0123456789abcdef\n'*80000);open(d+'/pic.png','w').write('png');open(d+'/cookies','w').write('# Netscape HTTP Cookie File\n127.0.0.1\tFALSE\t/\tFALSE\t0\tsess\t1\n127.0.0.1\tFALSE\t/\tFALSE\t2000000000\tkeep\t2\n127.0.0.1\tFALSE\t/\tFALSE\t100\told\t3\n#HttpOnly_localhost\tFALSE\t/deep\tTRUE\t0\thid\t4\n.other.example\tTRUE\t/\tFALSE\t0\tno\t5\n127.0.0.1\tFALSE\t/\tFALSE\t0\tnovalue\nbroken line\n');open(d+'/odd','wb').write(b'header = "X-F: \xff\xe9"\n# \xf4\x8f\xbf\xbf\n');open(d+'/headers','w').write('Set-Cookie: f=1; Domain=127.0.0.1; Path=/\nset-cookie: g=2\n')
    for n,t in {'net1':'machine 127.0.0.1 login al password one\nmachine localhost login lo password two\n','net2':'default login d password dd\n','net3':'machine 127.0.0.1\n login bob\n password "b b"\nmachine 127.0.0.1 login al password one\n','net4':'machine x login a\n# c\nmacdef m\nmachine 127.0.0.1 login no password no\n\nmachine 127.0.0.1 login "bad','.netrc':'machine 127.0.0.1 login home password h\n'}.items(): open(d+'/'+n,'w').write(t)
    for f in os.listdir(d): os.utime(d+'/'+f,(1.7e9,1.7e9))
    open(d+'/urls','w').write(f'# two\nhttp://127.0.0.1:{s.port}/a\n\nhttp://127.0.0.1:{s.port}/b\n');open(d+'/conf','w').write('# x\nheader = "X-C: \\"q\\" d"\nuser-agent: me\n-i\ndata a=b c\n');open(d+'/badconf','w').write('silent\nnosuch\n')
    env={k:v for k,v in os.environ.items() if 'proxy' not in k.lower()};env['HOME']=d;env['V']=' a\tb"c ';env['BURL_ORIGINAL']=TRAP
    a=[x.replace('{port}',str(s.port)).replace('{other}',str(s2.port)).replace('{dir}',d).replace('{{','{').replace('}}','}') for x in args]
    env.update(x[4:].split('=',1) for x in a if x.startswith('ENV '));a=[x for x in a if not x.startswith('ENV ')]
    t=time.time()
    try: p=subprocess.run([prog]+a,cwd=d,env=env,input=b'from\nstdin\0\n',capture_output=True,timeout=60);r=(p.returncode,p.stdout,p.stderr)
    except subprocess.TimeoutExpired: r=('timeout',b'',b'')
    t=time.time()-t
    err=r[2]
    files={f:open(f'{d}/{f}','rb').read() for f in sorted(os.listdir(d)) if os.path.isfile(f'{d}/{f}')}
    s.l.close();s2.l.close()
    reqs=[norm(x,s.port,s2.port) for x in s.log]+[b'OTHER '+norm(greet(x,s.port,s2.port),s.port,s2.port) for x in s2.log]
    shutil.rmtree(d)
    return dict(rc=r[0],out=norm(r[1],s.port,s2.port),err=norm(err,s.port,s2.port),files={k:norm(v,s.port,s2.port) for k,v in files.items()},reqs=reqs),t
C=[c for c in globals()[o.only]() if o.k in ' '.join(c)][int(o.part.split('/')[0])-1::int(o.part.split('/')[1])][o.shard::o.jobs]
def case(i):
    a,ta=one(o.ref,C[i],i,'a');b,tb=one(o.cand,C[i],i,'b');return i,a,b,ta,tb
bad=0
for i in range(len(C)):
    # A wait that ends exactly at the limit is a matter of one millisecond, in both.
    for _ in range(8 if '--retry-max-time' in C[i] else 2):
        i,a,b,ta,tb=case(i)
        if a==b: break
    d=[k for k in a if a[k]!=b[k]]
    if abs(ta-tb)>.7: print('TIMING',round(ta,1),round(tb,1),C[i])
    if d:
        if 'files' in d: a['files'],b['files']=[{k:v for k,v in x.items() if y.get(k)!=v} for x,y in [(a['files'],b['files']),(b['files'],a['files'])]]
        bad+=1;print('DIFF',d,' '.join(C[i])[:200].encode('utf-8','backslashreplace').decode())
        for k in d: print('    orig:',repr(a[k])[:360 if not o.v else 3000]);print('    ours:',repr(b[k])[:360 if not o.v else 3000])
    elif o.v: print('ok',C[i])
shutil.rmtree(base)
print('SUM',len(C),bad)
