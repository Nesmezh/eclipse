"""Add a private startup provider to Android binary XML without changing existing IDs."""
import struct
from pathlib import Path
import re, zipfile, shutil, sys, xml.etree.ElementTree as ET
U16=lambda b,p:struct.unpack_from('<H',b,p)[0]
U32=lambda b,p:struct.unpack_from('<I',b,p)[0]
P=lambda *v:struct.pack('<'+'I'*len(v),*v)
N=0xffffffff
ANDROID='http://schemas.android.com/apk/res/android'
PROVIDER='eclipse.offline.seed.SaveSeedProvider'
BLOCK={'android.permission.'+p for p in ('INTERNET','ACCESS_NETWORK_STATE','CHANGE_NETWORK_STATE','ACCESS_WIFI_STATE','CHANGE_WIFI_STATE','CHANGE_WIFI_MULTICAST_STATE','NEARBY_WIFI_DEVICES')}
def chunks(raw):
    assert U16(raw,0)==3 and U32(raw,4)==len(raw)
    p=U16(raw,2)
    while p<len(raw):
        t,h,n=struct.unpack_from('<HHI',raw,p)
        assert h>=8 and n>=h and p+n<=len(raw)
        yield t,h,raw[p:p+n]
        p+=n
def len8(b,p):
    x=b[p]; return (((x&127)<<8)|b[p+1],p+2) if x&128 else (x,p+1)
def len16(b,p):
    x=U16(b,p); return (((x&32767)<<16)|U16(b,p+2),p+4) if x&32768 else (x,p+2)
def enc8(n):
    assert n<32768
    return bytes([n]) if n<128 else bytes([128|(n>>8),n&255])
def enc16(n):
    return struct.pack('<H',n) if n<32768 else struct.pack('<HH',32768|(n>>16),n&65535)
class Pool:
    def __init__(self,b):
        self.b=b; self.h=U16(b,2); self.n=U32(b,8); self.ns=U32(b,12)
        self.flags=U32(b,16); start=U32(b,20); ss=U32(b,24)
        self.offsets=[U32(b,self.h+4*i) for i in range(self.n)]
        self.styles_offsets=b[self.h+4*self.n:self.h+4*(self.n+self.ns)]
        self.data=bytearray(b[start:ss or len(b)])
        self.styles=b[ss:] if ss else b''
        self.strings=[]
        for p in self.offsets:
            if self.flags&256:
                _,p=len8(self.data,p); n,p=len8(self.data,p)
                self.strings.append(self.data[p:p+n].decode('utf-8'))
            else:
                n,p=len16(self.data,p)
                self.strings.append(self.data[p:p+2*n].decode('utf-16le'))
    def add(self,s,force=False):
        if not force and s in self.strings: return self.strings.index(s)
        self.offsets.append(len(self.data)); self.strings.append(s)
        u=s.encode('utf-16le'); n=len(u)//2
        if self.flags&256:
            v=s.encode('utf-8'); self.data.extend(enc8(n)+enc8(len(v))+v+b'\0')
        else:
            self.data.extend(enc16(n)+u+b'\0\0')
        return len(self.strings)-1
    def write(self):
        d=bytes(self.data)+b'\0'*((-len(self.data))%4)
        offsets=b''.join(P(v) for v in self.offsets)+self.styles_offsets
        start=self.h+len(offsets); ss=start+len(d) if self.styles else 0
        head=bytearray(self.b[:self.h])
        struct.pack_into('<IIIIII',head,4,start+len(d)+len(self.styles),len(self.strings),self.ns,self.flags&~1,start,ss)
        return bytes(head)+offsets+d+self.styles
def rewrite(raw):
    c=list(chunks(raw))
    assert sum(t==1 for t,h,b in c)==1
    pool=Pool(next(b for t,h,b in c if t==1))
    maps=[b for t,h,b in c if t==0x180]
    assert len(maps)==1
    rm=[U32(maps[0],p) for p in range(8,len(maps[0]),4)]
    def s(i): return None if i==N else pool.strings[i]
    def attr_index(name,rid):
        for i,v in enumerate(pool.strings):
            if v==name and i<len(rm) and rm[i]==rid: return i
        i=pool.add(name,True)
        rm.extend([0]*max(0,i+1-len(rm))); rm[i]=rid
        return i
    ns=pool.add(ANDROID)
    attrs_ids={k:attr_index(k,v) for k,v in {'name':0x01010003,'exported':0x01010010,'authorities':0x01010018}.items()}
    package=None
    def node(t,line,payload):
        return struct.pack('<HHIII',t,16,16+len(payload),line,N)+payload
    def provider(line):
        tag=pool.add('provider')
        vals={'name':(3,pool.add(PROVIDER)),'authorities':(3,pool.add(package+'.offline.seed')),'exported':(0x12,0)}
        a=[]
        for k in sorted(vals,key=lambda k:attrs_ids[k]):
            typ,v=vals[k]
            a.append(P(ns,attrs_ids[k],v if typ==3 else N)+struct.pack('<HBBI',8,0,typ,v))
        return [node(0x102,line,P(N,tag)+struct.pack('<HHHHHH',20,20,len(a),0,0,0)+b''.join(a)),node(0x103,line,P(N,tag))]
    out=[]; skip=0; depth=0; removed=[]; inserted=0
    for t,h,b in c:
        if t==0x102:
            tag=s(U32(b,h+4))
            start,step,count=struct.unpack_from('<HHH',b,h+8)
            attrs={}
            for i in range(count):
                p=h+start+i*step
                an,ak,av=struct.unpack_from('<III',b,p)
                if av==N and b[p+15]==3: av=U32(b,p+16)
                attrs[(s(an),s(ak))]=s(av)
            if tag=='manifest':
                package=attrs.get((None,'package'))
                assert package=='com.teamdefinitive.projecteclipse',package
                assert (ANDROID,'sharedUserId') not in attrs
            perm=attrs.get((ANDROID,'name'))
            assert perm!=PROVIDER, 'provider already exists'
            if skip: skip+=1
            elif tag.startswith('uses-permission') and perm in BLOCK:
                removed.append(perm); skip=1
            depth+=1
            if skip: continue
        elif t==0x103:
            depth-=1
            if skip:
                skip-=1; continue
            if s(U32(b,h+4))=='application':
                assert package
                out.extend((0,0,x) for x in provider(U32(b,8))); inserted+=1
        elif skip: continue
        out.append((t,h,b))
    assert not skip and depth==0 and inserted==1 and 'android.permission.INTERNET' in removed
    mdata=b''.join(P(v) for v in rm)
    rmap=struct.pack('<HHI',0x180,8,8+len(mdata))+mdata
    data=b''.join(pool.write() if t==1 else rmap if t==0x180 else b for t,h,b in out)
    header=bytearray(raw[:U16(raw,2)])
    struct.pack_into('<I',header,4,len(header)+len(data))
    print('Removed:',removed,'; inserted provider:',PROVIDER)
    return bytes(header)+data
def build(original,output,save,dex):
    raw=Path(save).read_bytes()
    w=ET.fromstring(raw).find('./Warriors/Warrior')
    assert all(w.get(k)==v for k,v in {'Money':'999999999','Bonus':'999999999','Level':'52'}.items())
    zipfile.ZIP64_LIMIT=0xffffffff
    with zipfile.ZipFile(original) as src:
        names=src.namelist()
        assert len(set(names))==len(names)
        dexids=sorted(1 if n=='classes.dex' else int(re.fullmatch(r'classes(\d+)\.dex',n)[1]) for n in names if re.fullmatch(r'classes(?:\d+)?\.dex',n))
        assert dexids==list(range(1,max(dexids)+1))
        dexname='classes%d.dex'%(max(dexids)+1)
        manifest=rewrite(src.read('AndroidManifest.xml'))
        asset='assets/eclipse_seed/users.xml'
        assert asset not in names and dexname not in names
        with zipfile.ZipFile(output,'w',allowZip64=False) as dst:
            for old in src.infolist():
                name=old.filename
                if re.fullmatch(r'META-INF/(?:MANIFEST\.MF|[^/]+\.(?:SF|RSA|DSA|EC))',name,re.I): continue
                z=zipfile.ZipInfo(name,old.date_time)
                z.compress_type=old.compress_type; z.external_attr=old.external_attr
                z.internal_attr=old.internal_attr; z.create_system=old.create_system
                if name=='AndroidManifest.xml': dst.writestr(z,manifest)
                else:
                    z.file_size=old.file_size
                    with src.open(old) as i,dst.open(z,'w') as o: shutil.copyfileobj(i,o,8*1024*1024)
            dst.writestr(asset,raw,compress_type=zipfile.ZIP_DEFLATED)
            dst.write(dex,dexname,compress_type=zipfile.ZIP_STORED)
    with zipfile.ZipFile(output) as z:
        assert z.read(asset)==raw and z.read(dexname)==Path(dex).read_bytes()
        assert z.read('AndroidManifest.xml')==manifest
    print('Verified embedded save and DEX:',dexname)
if __name__=='__main__': build(*sys.argv[1:])
