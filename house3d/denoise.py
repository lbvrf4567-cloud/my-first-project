"""OIDN denoise of Cycles passes:  python3 denoise.py color.exr albedo.exr normal.exr out.exr"""
import sys, numpy as np, OpenEXR, oidn


def read(p):
    with OpenEXR.File(p) as f:
        ch = f.channels()
        if 'RGB' in ch:
            a = ch['RGB'].pixels
        elif 'RGBA' in ch:
            a = ch['RGBA'].pixels[..., :3]
        else:
            names = sorted(ch.keys())
            a = np.stack([ch[n].pixels for n in ('R', 'G', 'B') if n in ch], -1)
        return np.ascontiguousarray(a[..., :3].astype(np.float32))


c, a, n = (np.ascontiguousarray(np.nan_to_num(read(p), nan=0.0, posinf=50.0, neginf=0.0)) for p in sys.argv[1:4])
c = np.ascontiguousarray(np.clip(c, 0, 60.0))
h, w, _ = c.shape
out = np.zeros_like(c)
d = oidn.NewDevice(); oidn.CommitDevice(d)
f = oidn.NewFilter(d, 'RT')
for nm, arr in (('color', c), ('albedo', a), ('normal', n), ('output', out)):
    oidn.SetSharedFilterImage(f, nm, arr, oidn.FORMAT_FLOAT3, w, h)
# hdr = true (raw C call, not wrapped by the python package)
import ctypes, glob, os
lib = ctypes.CDLL(glob.glob(os.path.join(os.path.dirname(oidn.__file__), 'lib.linux.x64', 'libOpenImageDenoise.so*'))[0])
lib.oidnSetFilter1b.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_bool]
lib.oidnSetFilter1b(f, b'hdr', True)
oidn.CommitFilter(f); oidn.ExecuteFilter(f)
print('oidn err', oidn.GetDeviceError(d))
with OpenEXR.File({"compression": OpenEXR.ZIP_COMPRESSION, "type": OpenEXR.scanlineimage}, {"RGB": out}) as o:
    o.write(sys.argv[4])
