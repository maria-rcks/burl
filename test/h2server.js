// HTTP/2 (and 1.1) over TLS, or clear 1.1, with awkward replies. usage: node h2server.js PORT CERT KEY
const http2=require('http2'),fs=require('fs');const [,,port,cert,key]=process.argv;let n=0
const s=http2.createSecureServer({cert:fs.readFileSync(cert),key:fs.readFileSync(key),allowHTTP1:true})
const big=Buffer.alloc(3e7);for(let i=0;i<big.length;i++)big[i]=(i*7+(i>>9))&255
s.on('sessionError',()=>{});s.on('error',()=>{})
s.on('request',(q,r)=>{const st=r.stream;const p=q.url.split('?')[0];const h2=q.httpVersion==='2.0';if(st&&st.on)st.on('error',()=>{})
 const b=[];q.on('data',d=>b.push(d));q.on('end',()=>{const body=Buffer.concat(b)
 const go=(c,h,d)=>{r.writeHead(c,h);r.end(d)}
 if(p==='/')go(200,{'content-type':'text/plain','content-length':'3','x-two':['a','b']},'hi\n')
 else if(p==='/nolen')go(200,{},'no length')
 else if(p==='/empty')go(200,{'content-length':'0'})
 else if(p==='/204')go(204,{})
 else if(p==='/404')go(404,{'content-length':'5'},'nope\n')
 else if(p==='/503')go(503,{'content-length':'5'},'busy\n')
 else if(p==='/r')go(302,{location:'/',date:'x'},'moved')
 else if(p==='/rplain')go(302,{location:'http://good.test:1/x',date:'x'},'moved')
 else if(p==='/rx')go(302,{location:`https://other.example:${port}/echo`})
 else if(p==='/echo'){const h={...q.headers};go(200,{},JSON.stringify([q.method,q.url,h,body.toString('latin1')])+'\n')}
 else if(p==='/big')go(200,{'content-length':String(big.length)},big)
 else if(p==='/bigchunk')go(200,{},big)
 else if(p==='/trailers'){r.writeHead(200,{trailer:'x-t'});r.write('body');r.addTrailers({'x-t':'yes'});r.end()}
 else if(p==='/early'){r.writeEarlyHints({link:'</a>; rel=preload'});go(200,{},'after hints')}
 else if(p==='/many'){const h={};for(let i=0;i<300;i++)h['x-h'+i]='v'.repeat(60)+i;go(200,h,'many')}
 else if(p==='/reset'&&h2){st.respond({':status':200});st.write('part');setTimeout(()=>st.close(2),50)}
 else if(p==='/reset0'&&h2){st.respond({':status':200,'content-length':'10'});st.write('part');setTimeout(()=>st.close(0),50)}
 else if(p==='/die'){r.writeHead(200,{'content-length':'10'});r.write('part');setTimeout(()=>q.socket.destroy(),50)}
 else if(p==='/hugestall'){r.writeHead(200,{'content-length':'9000000'});r.write(big.subarray(0,2500001))}
 else if(p==='/hugedie'){r.writeHead(200,{'content-length':'9000000'});r.write(big.subarray(0,2500001));setTimeout(()=>q.socket.destroy(),300)}
 else if(p==='/hugecut'){r.writeHead(200,{'content-length':'9000000'});r.write(big.subarray(0,2500001),()=>setImmediate(()=>q.socket.destroy()))}
 else if(p==='/hugeshort'&&h2){st.respond({':status':200,'content-length':'9000000'});st.end(big.subarray(0,2500001))}
 else if(p==='/hugerst'&&h2){st.respond({':status':200,'content-length':'9000000'});st.write(big.subarray(0,2500001),()=>st.close(2))}
 else if(p==='/hugetrailers'){r.writeHead(200,{trailer:'x-t'});r.write(big.subarray(0,2500001));r.addTrailers({'x-t':'yes'});r.end()}
 else if(p==='/hugereset'&&h2){st.respond({':status':200,'content-length':'9000000'});st.write(big.subarray(0,2500001));setTimeout(()=>st.close(2),300)}
 else if(p==='/slow'){r.writeHead(200,{'content-length':'10'});r.write('part')}
 else go(404,{},'none\n')})})
s.listen(+port,'127.0.0.1')
