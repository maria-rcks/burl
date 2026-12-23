#!/bin/sh
# Test certificates in DIR, made once with OpenSSL 3.4 or newer, and their roots added to this machine's. Only for
# a throwaway container.
set -eu
grep -q good.test /etc/hosts || echo '127.0.0.1 good.test bad.test a.good.test a.b.good.test other.example' >> /etc/hosts
# Where this system takes roots of its own: Debian and Ubuntu, Fedora and RHEL, or Arch.
anchors=/usr/local/share/ca-certificates; update=update-ca-certificates; [ ! -d /etc/pki/ca-trust/source/anchors ] || { anchors=/etc/pki/ca-trust/source/anchors; update=update-ca-trust; }
[ ! -d /etc/ca-certificates/trust-source/anchors ] || { anchors=/etc/ca-certificates/trust-source/anchors; update=update-ca-trust; }
d=$1; mkdir -p "$d"; cd "$d"
# Trusts what is in roots, unless this system does already.
trust() {
  for r in roots/*.crt; do cmp -s "$r" "$anchors/$(basename "$r")" || { rm -f "$anchors"/burltest-*; cp roots/*.crt "$anchors"; $update >/dev/null 2>&1; return; }; done; }
if [ -f done ]; then trust; exit 0; fi
mkdir -p roots
new() { openssl req -newkey "$2" $3 -nodes -keyout "$1.key" -subj "/CN=$1" -out "$1.csr" 2>/dev/null; }
sign() { n=$1; ca=$2; ext=$3; shift 3; printf '%b' "$ext" > "$n.ext"; openssl x509 -req -in "$n.csr" -CA "$ca.crt" -CAkey "$ca.key" -CAcreateserial -extfile "$n.ext" -out "$n.crt" "$@" 2>/dev/null; }
EC="ec -pkeyopt ec_paramgen_curve:P-256"
for r in root other; do openssl req -x509 -newkey rsa:2048 -nodes -keyout $r.key -out $r.crt -days 3650 -subj "/CN=burltest $r" -addext basicConstraints=critical,CA:TRUE -addext keyUsage=critical,keyCertSign,cRLSign 2>/dev/null; done
CA='basicConstraints=critical,CA:TRUE\nkeyUsage=critical,keyCertSign,cRLSign\n'
new inter ec "-pkeyopt ec_paramgen_curve:P-256"; sign inter root "$CA" -days 3000
new ncok ec "-pkeyopt ec_paramgen_curve:P-256"; sign ncok root "${CA}nameConstraints=critical,permitted;DNS:good.test\n" -days 3000
new ncbad ec "-pkeyopt ec_paramgen_curve:P-256"; sign ncbad root "${CA}nameConstraints=critical,permitted;DNS:elsewhere.test\n" -days 3000
new ncex ec "-pkeyopt ec_paramgen_curve:P-256"; sign ncex root "${CA}nameConstraints=critical,excluded;DNS:good.test\n" -days 3000
new notca ec "-pkeyopt ec_paramgen_curve:P-256"; sign notca root "basicConstraints=critical,CA:FALSE\n" -days 3000
new path0 ec "-pkeyopt ec_paramgen_curve:P-256"; sign path0 root "basicConstraints=critical,CA:TRUE,pathlen:0\nkeyUsage=critical,keyCertSign\n" -days 3000
new below0 ec "-pkeyopt ec_paramgen_curve:P-256"; sign below0 path0 "$CA" -days 3000
S='subjectAltName=DNS:good.test\n'
leaf() { n=$1; ca=$2; k=$3; ext=$4; shift 4; case $k in rsa) new $n rsa:2048 "";; p384) new $n ec "-pkeyopt ec_paramgen_curve:P-384";; ed) new $n ed25519 "";; *) new $n ec "-pkeyopt ec_paramgen_curve:P-256";; esac; sign $n $ca "$ext" "$@"; }
leaf good inter ec "$S" -days 300; leaf rsa inter rsa "$S" -days 300; leaf p384 inter p384 "$S" -days 300; leaf ed inter ed "$S" -days 300; leaf direct root rsa "$S" -days 300
leaf expired inter ec "$S" -not_before 20200101000000Z -not_after 20210101000000Z; leaf future inter ec "$S" -not_before 20400101000000Z -not_after 20410101000000Z
leaf wronghost inter ec 'subjectAltName=DNS:bad.test\n' -days 300; leaf cnonly inter ec '\n' -days 300; leaf wild inter ec 'subjectAltName=DNS:*.good.test\n' -days 300; leaf wildtop inter ec 'subjectAltName=DNS:*.test\n' -days 300
leaf ip inter ec 'subjectAltName=IP:127.0.0.1\n' -days 300; leaf unknown other ec "$S" -days 300; leaf nc1 ncok ec "$S" -days 300; leaf nc2 ncbad ec "$S" -days 300; leaf nc3 ncex ec "$S" -days 300; leaf viafake notca ec "$S" -days 300; leaf deep below0 ec "$S" -days 300
leaf client inter ec "${S}extendedKeyUsage=clientAuth\n" -days 300; leaf sha1 inter rsa "$S" -days 300 -sha1; leaf crit inter ec "${S}1.2.3.4=critical,DER:0500\n" -days 300; leaf upper inter ec 'subjectAltName=DNS:GOOD.test\n' -days 300
openssl req -x509 -newkey rsa:2048 -nodes -keyout self.key -out self.crt -days 300 -subj /CN=good.test -addext subjectAltName=DNS:good.test 2>/dev/null
for l in good rsa p384 ed expired future wronghost cnonly wild wildtop ip client sha1 crit upper; do cat $l.crt inter.crt > $l.pem; done
cp good.crt noninter.pem; cp good.key noninter.key; cat good.crt other.crt inter.crt root.crt > messy.pem; cp good.key messy.key
cp direct.crt direct.pem; cat unknown.crt other.crt > unknown.pem; cp self.crt self.pem
cat nc1.crt ncok.crt > nc1.pem; cat nc2.crt ncbad.crt > nc2.pem; cat nc3.crt ncex.crt > nc3.pem; cat viafake.crt notca.crt > viafake.pem; cat deep.crt below0.crt path0.crt > deep.pem
# Roots with limits of their own, each trusted, with a leaf directly below (NAMEd) and one behind an intermediate (NAMEi).
KS='keyUsage=critical,keyCertSign,cRLSign'; BC='basicConstraints=critical,CA:TRUE'
under() { # ROOT: makes both leaves
  new $1i0 ec "-pkeyopt ec_paramgen_curve:P-256"; sign $1i0 $1 "$CA" -days 3000; leaf $1i $1i0 ec "$S" -days 300; leaf $1d $1 ec "$S" -days 300
  cat $1i.crt $1i0.crt > $1i.pem; cp $1d.crt $1d.pem; }
top() { r=$1; shift; printf '[req]\ndistinguished_name=dn\n[dn]\n' > empty.cnf; openssl req -config empty.cnf -x509 -nodes -keyout $r.key -out $r.crt -subj "/CN=burltest $r" "$@" 2>/dev/null; cp $r.crt roots/burltest-$r.crt; under $r; }
P256="-newkey ec -pkeyopt ec_paramgen_curve:P-256"; TEN="-days 3650"
top Rplain $P256 $TEN -addext $BC -addext $KS;              top Rpath0 $P256 $TEN -addext $BC,pathlen:0 -addext $KS
top Rpath1 $P256 $TEN -addext $BC,pathlen:1 -addext $KS;    top Rnotca $P256 $TEN -addext basicConstraints=critical,CA:FALSE
top Rbare $P256 $TEN;                                       top Rv1 $P256 $TEN -x509v1
top Rnosign $P256 $TEN -addext $BC -addext keyUsage=critical,cRLSign; top Rleafuse $P256 $TEN -addext $BC -addext keyUsage=critical,digitalSignature
top Rekuclient $P256 $TEN -addext $BC -addext $KS -addext extendedKeyUsage=clientAuth; top Rekuserver $P256 $TEN -addext $BC -addext $KS -addext extendedKeyUsage=serverAuth
top Rncbad $P256 $TEN -addext $BC -addext $KS -addext "nameConstraints=critical,permitted;DNS:elsewhere.test"; top Rncex $P256 $TEN -addext $BC -addext $KS -addext "nameConstraints=critical,excluded;DNS:good.test"
top Rncok $P256 $TEN -addext $BC -addext $KS -addext "nameConstraints=critical,permitted;DNS:good.test"; top Rcrit $P256 $TEN -addext $BC -addext $KS -addext 1.2.3.4=critical,DER:0500
top Rexpired $P256 -not_before 20100101000000Z -not_after 20200101000000Z -addext $BC -addext $KS; top Rfuture $P256 -not_before 20400101000000Z -not_after 20450101000000Z -addext $BC -addext $KS
top Rsha1 -newkey rsa:2048 $TEN -sha1 -addext $BC -addext $KS; top Rshort -newkey rsa:1024 $TEN -addext $BC -addext $KS; top Red -newkey ed25519 $TEN -addext $BC -addext $KS
# A root whose file says what it may be trusted for.
for t in "Rreject -addreject serverAuth" "Rtrustclient -addtrust clientAuth" "Rtrustserver -addtrust serverAuth"; do set -- $t
  openssl req -x509 -nodes $P256 -keyout $1.key -out $1.crt $TEN -subj "/CN=burltest $1" 2>/dev/null; openssl x509 -in $1.crt -trustout $2 $3 -out roots/burltest-$1.crt; under $1; done
# Two intermediates below a root that allows one, and intermediates with faults of their own below a good root.
new two ec "-pkeyopt ec_paramgen_curve:P-256"; sign two Rpath1i0 "$CA" -days 3000; leaf Rpath1two two ec "$S" -days 300; cat Rpath1two.crt two.crt Rpath1i0.crt > Rpath1two.pem
bad() { me=$1; new ${me}0 $2 ""; what=$3; shift 3; sign ${me}0 Rplain "$what" "$@"; leaf $me ${me}0 ec "$S" -days 300; cat $me.crt ${me}0.crt > $me.pem; }
bad Inosign rsa:2048 "$BC\nkeyUsage=critical,cRLSign\n" -days 300; bad Iekuclient rsa:2048 "$BC\n$KS\nextendedKeyUsage=clientAuth\n" -days 300; bad Icrit rsa:2048 "$BC\n$KS\n1.2.3.4=critical,DER:0500\n" -days 300
bad Iexpired rsa:2048 "$BC\n$KS\n" -not_before 20100101000000Z -not_after 20200101000000Z; bad Ibare rsa:2048 "\n" -days 300; bad Ishort rsa:1024 "$BC\n$KS\n" -days 300; bad Isha1 rsa:2048 "$BC\n$KS\n" -days 300 -sha1; bad Incip rsa:2048 "$BC\n$KS\nnameConstraints=critical,permitted;IP:10.0.0.0/255.0.0.0\n" -days 300
ls R*[di].pem Rpath1two.pem I*.pem | sed 's/\.pem//' > limits
# Both forms the original reads: the bundle and the folder of hashed names.
cp root.crt roots/burltest-root.crt
touch done; trust
