import math,unittest,struct,zlib
import numpy as np
from p6_codec import *

# TEST DICTIONARIES ARE NOT ORIGINAL LRSC DICTIONARIES.
# They exist solely to make parser and codec testing independent of D:\\2111.
def mock_models():
    nodes=np.arange(99,dtype=np.float64)
    base=np.column_stack([np.cos(2*np.pi*k*nodes/99) for k in range(1,42)])
    return {1:base,2:base[:,::-1].copy(),3:np.roll(base,2,axis=1)}

class P6Tests(unittest.TestCase):
    def setUp(self):
        self.models=mock_models()
        self.y=np.sin(np.arange(99)*.71)*.25+np.cos(np.arange(99)*.123)*.75
    def test_01_split_merge_exact(self):
        e,o=split(self.y);self.assertLess(relerr(self.y,merge(e,o)),1e-15)
    def test_02_reflection_even(self):
        e,o=split(self.y);self.assertAlmostEqual(e[3],(self.y[3]+self.y[96])/2)
    def test_03_reflection_odd(self):
        e,o=split(self.y);self.assertAlmostEqual(o[2],(self.y[3]-self.y[96])/2)
    def test_04_channel_model_reflection(self):
        for v in self.models.values():self.assertEqual(basis50(v).shape,(50,41))
    def test_05_non_even_model_rejected(self):
        d=self.models[1].copy();d[1,0]+=1
        with self.assertRaises(CodecError):basis50(d)
    def test_06_dense_roundtrip(self):
        b=encode_dense(self.y);self.assertLess(relerr(self.y,decode(b)),.001)
    def test_07_split_roundtrip(self):
        b=encode_split(self.y);self.assertLess(relerr(self.y,decode(b)),.001)
    def test_08_channel_roundtrip(self):
        for m in (1,2,3):
            for k in (1,4,12,20):
                blob=encode_channels(self.y,self.models[m],m,k)
                self.assertLess(relerr(self.y,decode(blob,self.models)),.001)
    def test_09_raw_bit_exact(self):
        b=encode_raw64(self.y);self.assertEqual(self.y.tobytes(),decode(b).tobytes())
    def test_10_crc_corruption(self):
        b=bytearray(encode_raw64(self.y));b[-1]^=1
        with self.assertRaises(CodecError):decode(b)
    def test_11_extra_trailing(self):
        b=encode_dense(self.y)+b'\x00'
        with self.assertRaises(CodecError):decode(b)
    def test_12_bad_magic(self):
        b=bytearray(encode_raw64(self.y));b[0]=0
        with self.assertRaises(CodecError):decode(b)
    def test_13_reject_missing_model(self):
        b=encode_channels(self.y,self.models[1],1,2)
        with self.assertRaises(CodecError):decode(b)
    def test_14_bad_duplicate_indices_even_re_crc(self):
        b=bytearray(encode_channels(self.y,self.models[1],1,2))
        b[17]=b[16];b[-4:]=struct.pack('<I',zlib.crc32(b[:12]+b[16:])&0xffffffff)
        with self.assertRaises(CodecError):decode(b,self.models)
    def test_15_zero_vector(self):
        y=np.zeros(99);self.assertEqual(relerr(y,decode(winner(y,self.models,1)['data'],self.models)),0)
    def test_16_fp16_overflow_raw_fallback(self):
        y=np.full(99,1e90)
        r=winner(y,self.models,1);self.assertEqual(r['mode'],'raw64')
    def test_17_bad_nan(self):
        y=self.y.copy();y[0]=np.nan
        with self.assertRaises(CodecError):winner(y)
    def test_18_invalid_length(self):
        with self.assertRaises(CodecError):vector(np.zeros(98))
    def test_19_equal_odd_payload_all_models(self):
        frames=[encode_channels(self.y,self.models[i],i,4) for i in (1,2,3)]
        odd=[]
        for b in frames:
            h=HEADER.unpack_from(b);k=h[4];el=h[5];odd.append(b[HEADER.size+k*3+el:])
        self.assertEqual(odd[0],odd[1]);self.assertEqual(odd[1],odd[2])
    def test_20_full_stream_selection(self):
        for m in (1,2,3):
            r=winner(self.y,self.models,m)
            self.assertEqual(r['nbytes'],len(r['data']))
            self.assertLessEqual(relerr(self.y,decode(r['data'],self.models)),.001)
    def test_21_limit_truncated(self):
        with self.assertRaises(CodecError):decode(b'P6E1')
    def test_22_bad_model_index(self):
        with self.assertRaises(CodecError):encode_channels(self.y,self.models[1],4,2)
    def test_23_bad_tolerance_enforced(self):
        r=winner(self.y,self.models,1,tol=0)
        self.assertEqual(r['mode'],'raw64')
    def test_24_missing_component(self):
        with self.assertRaises(CodecError):merge(np.zeros(50),np.zeros(48))
    def test_25_framing_cost(self):
        b=encode_raw64(self.y);self.assertEqual(len(b),16+99*8)
    def test_26_decoding_raw_without_dependency(self):
        self.assertEqual(self.y.tobytes(),decode(encode_raw64(self.y)).tobytes())
    def test_27_reflection_odd_lower_bound(self):
        e,o=split(self.y);odd=np.linalg.norm(o)*np.sqrt(2)/np.linalg.norm(self.y)
        self.assertGreater(odd,.05)
    def test_28_no_network_ever(self):
        import inspect,p6_codec
        self.assertNotIn('urllib',inspect.getsource(p6_codec))
    def test_29_denied_invalid_model_for_split(self):
        b=bytearray(encode_split(self.y));b[6]=1;b[-4:]=struct.pack('<I',zlib.crc32(b[:12]+b[16:])&0xffffffff)
        with self.assertRaises(CodecError):decode(b)

if __name__=='__main__': unittest.main()
