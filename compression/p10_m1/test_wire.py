import hashlib,itertools,json,math,struct,unittest,zlib
from pathlib import Path
from wire_encoder import header,raw,sparse,crc
from wire_decoder import decode,WireError,_unrank
from p10_m0_math import reconstruct_green_oracle
P=Path(__file__).parent/'fixtures'
class WireTests(unittest.TestCase):
    def reject(self,b):
        with self.assertRaises(WireError):decode(b)
    def test_fixed_vectors(self):
        for r in json.loads((P/'index.json').read_text()):
            with self.subTest(r['id']):
                b=(P/(r['id']+'.bin')).read_bytes(); x=decode(b)
                self.assertEqual(hashlib.sha256(b).hexdigest(),r['wire_sha256'])
                self.assertEqual(len(b),r['bytes']);self.assertEqual(len(x),r['samples'])
                self.assertEqual(hashlib.sha256(struct.pack('<'+'d'*len(x),*x)).hexdigest(),r['expected_output_sha256'])
    def test_all_rank_small(self):
        for m in range(1,11):
            for k in range(m+1):
                for s in itertools.combinations(range(m),k):
                    r=sum(math.comb(j,i) for i,j in enumerate(s,1));self.assertEqual(_unrank(m,k,r),list(s))
    def test_rank_boundaries(self):
        for m in (126,254):
            for k in (0,1,2,4,8,16,32):
                self.assertEqual(_unrank(m,k,0),list(range(k)))
                self.assertEqual(_unrank(m,k,math.comb(m,k)-1),list(range(m-k,m)))
                with self.assertRaises(WireError):_unrank(m,k,math.comb(m,k))
    def test_all_descriptors(self):
        n=128; valid=0
        for f in range(256):
            mode=f&7;q=(f>>3)&3;a32=bool(f&32)
            allowed=not f&192 and ((mode==7 and q==3 and not a32) or (mode==0 and q==3) or (1<=mode<=6 and q<3))
            if allowed:
                k=(0,1,2,4,8,16,32,0)[mode]; body=raw([0.0]*n) if mode==7 else sparse(n,0,0,list(range(k)),[.125]*k,q,a32,0)
                self.assertEqual(body[0],f); self.assertEqual(len(decode(header(n,128)+body)),n);valid+=1
            else:self.reject(header(n,128)+crc(bytes([f])+bytes(1024)))
        self.assertEqual(valid,39)
    def test_all_tails(self):
        for n in range(1,257):
            b=raw([0.0]*n) if n<3 else sparse(n,0,1,[],[],3,True)
            x=decode(header(n,256)+b);self.assertEqual(len(x),n)
            if n>=3:self.assertEqual(x[-1],1)
    def test_oracle(self):
        for n in (3,17,128,256):
            k=min(n-2,4);k=1 if k==1 else 4
            support=list(range(k)); c=[(-1)**i*.125 for i in range(k)]
            x=decode(header(n,256)+sparse(n,1.25,-2.75,support,c,0));y=reconstruct_green_oracle(n,1.25,-2.75,{j+1:v for j,v in zip(support,c)})
            self.assertLess(max(abs(a-b) for a,b in zip(x,y)),1e-10)
    def test_every_truncation(self):
        b=header(17,128)+sparse(17,1,2,[0,1,3,6],[.125]*4,1,True,2)
        for i in range(len(b)):self.reject(b[:i])
    def test_every_bit_flip(self):
        b=header(17,128)+sparse(17,1,2,[0,1,3,6],[.125]*4,1,True,2)
        for i in range(len(b)):
            for bit in range(8):self.reject(b[:i]+bytes([b[i]^(1<<bit)])+b[i+1:])
    def test_header_fields_with_valid_crc(self):
        h=header(3,128); f=raw([0.0]*3)
        for i,v in [(0,0),(8,3),(9,0),(10,9),(11,1)]:self.reject(crc(h[:i]+bytes([v])+h[i+1:20])+f)
        self.reject(header(10_000_001,128)+f)
        self.reject(crc(h[:12]+bytes(8))+f)
    def test_trailing_data(self):self.reject(header(1,128)+raw([1.0])+b'\x00')
    def test_invalid_rank_valid_crc(self):
        b=sparse(7,0,0,[0],[1.0],0)
        self.reject(header(7,128)+crc(b[:17]+b'\xff'+b[18:-4]))
    def test_invalid_scale_valid_crc(self):
        b=sparse(7,0,0,[0],[1.0],1)
        self.reject(header(7,128)+crc(b[:18]+b'\x7f'+b[19:-4]))
    def test_nonfinite_payloads(self):
        self.reject(header(1,128)+crc(bytes([31])+struct.pack('<d',math.inf)))
        self.reject(header(3,128)+crc(bytes([24])+struct.pack('<dd',math.nan,1)))
        self.reject(header(3,128)+crc(bytes([1])+struct.pack('<dde',0,1,math.inf)))
    def test_nonfinite_arithmetic(self):self.reject(header(3,128)+sparse(3,-1e308,1e308,[],[],3))
    def test_tail_sparse_rejected(self):self.reject(header(2,128)+sparse(3,0,1,[],[],3))
    def test_raw_signed_zero(self):
        x=[-0.0,0.0,1.0];self.assertEqual(struct.pack('<3d',*decode(header(3,128)+raw(x))),struct.pack('<3d',*x))
    def test_wire_sizes(self):
        for k,w in zip((0,1,2,4,8,16,32),(0,1,2,4,7,11,17)):
            for q in ((3,) if k==0 else (0,1,2)):
                for a32 in (False,True):
                    b=sparse(256,0,0,list(range(k)),[.125]*k,q,a32,0)
                    self.assertEqual(len(b),1+(8 if a32 else 16)+w+(1 if q==1 else 0)+k*(4 if q==2 else 2)+4)
if __name__=='__main__':unittest.main()
