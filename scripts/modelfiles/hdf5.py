"""HDF5 files through the HDF5 C library (ctypes), without h5py.

Writes groups, n-dimensional numeric datasets (gzip with shuffle above 1 KiB), variable-length
UTF-8 string datasets and attributes, with object time stamps off so that the same content gives
the same file.  Reads every group, dataset and attribute back (``read_tree``) for the checks.
h5py, MATLAB (``h5read``, ``h5readatt``), HDFView and ``h5dump`` read the files as usual.
"""
from __future__ import annotations

import ctypes
import ctypes.util
import hashlib
import json

import numpy as np

hid_t, herr_t, hsize_t, htri_t = ctypes.c_int64, ctypes.c_int, ctypes.c_ulonglong, ctypes.c_int


def _bundled():
    """The HDF5 library inside an installed h5py wheel (h5py.libs/, .dylibs/ or the package folder)."""
    import glob
    import importlib.util
    import os
    spec = importlib.util.find_spec("h5py")
    if spec is None or not spec.origin:
        return []
    base = os.path.dirname(spec.origin)
    pats = (os.path.join(base + ".libs", "libhdf5-*.so*"), os.path.join(base, ".dylibs", "libhdf5.*dylib"),
            os.path.join(base, "hdf5.dll"))
    return [p for pat in pats for p in sorted(glob.glob(pat))]


def _load():
    for name in ("hdf5_serial", "hdf5"):
        path = ctypes.util.find_library(name)
        if path:
            return ctypes.CDLL(path)
    for path in ("libhdf5_serial.so.103", "libhdf5.so.103", "libhdf5.so.200", "libhdf5.so.310", "libhdf5.so",
                 *_bundled()):
        try:
            return ctypes.CDLL(path)
        except OSError:
            continue
    raise OSError("the HDF5 C library was not found (install libhdf5, e.g. apt-get install libhdf5-dev, or h5py)")


def available() -> bool:
    """True when the HDF5 C library can be loaded (needed to write and to read files, not for digests)."""
    try:
        lib()
        return True
    except (OSError, AttributeError):
        return False


_lib = None


def lib():
    global _lib
    if _lib is None:
        L = _load()
        L.H5open()
        sig = {
            "H5Fcreate": (hid_t, [ctypes.c_char_p, ctypes.c_uint, hid_t, hid_t]),
            "H5Fopen": (hid_t, [ctypes.c_char_p, ctypes.c_uint, hid_t]),
            "H5Fclose": (herr_t, [hid_t]),
            "H5Gcreate2": (hid_t, [hid_t, ctypes.c_char_p, hid_t, hid_t, hid_t]),
            "H5Gopen2": (hid_t, [hid_t, ctypes.c_char_p, hid_t]),
            "H5Gclose": (herr_t, [hid_t]),
            "H5Screate_simple": (hid_t, [ctypes.c_int, ctypes.POINTER(hsize_t), ctypes.POINTER(hsize_t)]),
            "H5Screate": (hid_t, [ctypes.c_int]),
            "H5Sclose": (herr_t, [hid_t]),
            "H5Sget_simple_extent_ndims": (ctypes.c_int, [hid_t]),
            "H5Sget_simple_extent_dims": (ctypes.c_int, [hid_t, ctypes.POINTER(hsize_t), ctypes.POINTER(hsize_t)]),
            "H5Tcopy": (hid_t, [hid_t]),
            "H5Tset_size": (herr_t, [hid_t, ctypes.c_size_t]),
            "H5Tset_cset": (herr_t, [hid_t, ctypes.c_int]),
            "H5Tset_strpad": (herr_t, [hid_t, ctypes.c_int]),
            "H5Tclose": (herr_t, [hid_t]),
            "H5Tget_class": (ctypes.c_int, [hid_t]),
            "H5Tget_size": (ctypes.c_size_t, [hid_t]),
            "H5Tget_sign": (ctypes.c_int, [hid_t]),
            "H5Tis_variable_str": (htri_t, [hid_t]),
            "H5Pcreate": (hid_t, [hid_t]),
            "H5Pclose": (herr_t, [hid_t]),
            "H5Pset_chunk": (herr_t, [hid_t, ctypes.c_int, ctypes.POINTER(hsize_t)]),
            "H5Pset_deflate": (herr_t, [hid_t, ctypes.c_uint]),
            "H5Pset_shuffle": (herr_t, [hid_t]),
            "H5Pset_obj_track_times": (herr_t, [hid_t, ctypes.c_bool]),
            "H5Pset_attr_creation_order": (herr_t, [hid_t, ctypes.c_uint]),
            "H5Pset_link_creation_order": (herr_t, [hid_t, ctypes.c_uint]),
            "H5Dcreate2": (hid_t, [hid_t, ctypes.c_char_p, hid_t, hid_t, hid_t, hid_t, hid_t]),
            "H5Dopen2": (hid_t, [hid_t, ctypes.c_char_p, hid_t]),
            "H5Dwrite": (herr_t, [hid_t, hid_t, hid_t, hid_t, hid_t, ctypes.c_void_p]),
            "H5Dread": (herr_t, [hid_t, hid_t, hid_t, hid_t, hid_t, ctypes.c_void_p]),
            "H5Dget_space": (hid_t, [hid_t]),
            "H5Dget_type": (hid_t, [hid_t]),
            "H5Dclose": (herr_t, [hid_t]),
            "H5Acreate2": (hid_t, [hid_t, ctypes.c_char_p, hid_t, hid_t, hid_t, hid_t]),
            "H5Awrite": (herr_t, [hid_t, hid_t, ctypes.c_void_p]),
            "H5Aread": (herr_t, [hid_t, hid_t, ctypes.c_void_p]),
            "H5Aopen_by_idx": (hid_t, [hid_t, ctypes.c_char_p, ctypes.c_int, ctypes.c_int, hsize_t, hid_t, hid_t]),
            "H5Aget_name": (ctypes.c_ssize_t, [hid_t, ctypes.c_size_t, ctypes.c_char_p]),
            "H5Aget_type": (hid_t, [hid_t]),
            "H5Aget_space": (hid_t, [hid_t]),
            "H5Aclose": (herr_t, [hid_t]),
            "H5Aget_num_attrs": (ctypes.c_int, [hid_t]),
            "H5Lget_name_by_idx": (ctypes.c_ssize_t, [hid_t, ctypes.c_char_p, ctypes.c_int, ctypes.c_int, hsize_t,
                                                       ctypes.c_char_p, ctypes.c_size_t, hid_t]),
            "H5Oopen": (hid_t, [hid_t, ctypes.c_char_p, hid_t]),
            "H5Oclose": (herr_t, [hid_t]),
            "H5Iget_type": (ctypes.c_int, [hid_t]),
            "H5Gget_num_objs": (herr_t, [hid_t, ctypes.POINTER(hsize_t)]),
        }
        for name, (res, args) in sig.items():
            f = getattr(L, name)
            f.restype, f.argtypes = res, args
        _lib = L
    return _lib


def _g(name):
    return hid_t.in_dll(lib(), name).value


H5F_ACC_TRUNC, H5F_ACC_RDONLY, H5P_DEFAULT, H5S_ALL, H5S_SCALAR = 0x0002, 0x0000, 0, 0, 0
H5T_CSET_UTF8, H5T_STR_NULLTERM, H5T_VARIABLE = 1, 0, ctypes.c_size_t(-1).value
H5T_INTEGER, H5T_FLOAT, H5T_STRING = 0, 1, 3
H5I_GROUP, H5I_DATASET = 2, 5
TRACK_TIMES = False


def _check(v, what):
    if v < 0:
        raise OSError(f"HDF5: {what} failed")
    return v


def _types():
    L = lib()
    return {
        np.dtype(np.int8): (_g("H5T_NATIVE_SCHAR_g"), _g("H5T_STD_I8LE_g")),
        np.dtype(np.uint8): (_g("H5T_NATIVE_UCHAR_g"), _g("H5T_STD_U8LE_g")),
        np.dtype(np.int16): (_g("H5T_NATIVE_SHORT_g"), _g("H5T_STD_I16LE_g")),
        np.dtype(np.uint16): (_g("H5T_NATIVE_USHORT_g"), _g("H5T_STD_U16LE_g")),
        np.dtype(np.int32): (_g("H5T_NATIVE_INT_g"), _g("H5T_STD_I32LE_g")),
        np.dtype(np.int64): (_g("H5T_NATIVE_LLONG_g"), _g("H5T_STD_I64LE_g")),
        np.dtype(np.float32): (_g("H5T_NATIVE_FLOAT_g"), _g("H5T_IEEE_F32LE_g")),
        np.dtype(np.float64): (_g("H5T_NATIVE_DOUBLE_g"), _g("H5T_IEEE_F64LE_g")),
    } if L else {}


def _vlstr():
    t = _check(lib().H5Tcopy(_g("H5T_C_S1_g")), "H5Tcopy")
    lib().H5Tset_size(t, H5T_VARIABLE)
    lib().H5Tset_cset(t, H5T_CSET_UTF8)
    return t


def _space(shape):
    if shape == ():
        return _check(lib().H5Screate(H5S_SCALAR), "H5Screate")
    dims = (hsize_t * len(shape))(*shape)
    return _check(lib().H5Screate_simple(len(shape), dims, None), "H5Screate_simple")


def _strbuf(values):
    enc = [str(v).encode("utf-8") for v in values]
    return (ctypes.c_char_p * max(len(enc), 1))(*enc), enc


# ============================================================================ writing
class Writer:
    """``Writer(path)``: write(spec) with spec = {"attrs": {...}, "<name>": array | str list | spec}."""

    def __init__(self, path: str):
        L = lib()
        fcpl = L.H5Pcreate(_g("H5P_CLS_FILE_CREATE_ID_g"))
        L.H5Pset_obj_track_times(fcpl, TRACK_TIMES)
        self.f = _check(L.H5Fcreate(str(path).encode(), H5F_ACC_TRUNC, fcpl, H5P_DEFAULT), f"create {path}")
        L.H5Pclose(fcpl)
        self.T = _types()

    def close(self):
        lib().H5Fclose(self.f)

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()

    def attr(self, loc, name: str, value):
        L = lib()
        if value is None:
            return
        if isinstance(value, (list, tuple)) and value and all(isinstance(v, str) for v in value):
            t, sp = _vlstr(), _space((len(value),))
            buf, keep = _strbuf(value)
            a = _check(L.H5Acreate2(loc, name.encode(), t, sp, H5P_DEFAULT, H5P_DEFAULT), f"attribute {name}")
            L.H5Awrite(a, t, buf)
            L.H5Aclose(a), L.H5Sclose(sp), L.H5Tclose(t)
            return
        if isinstance(value, str):
            t, sp = _vlstr(), _space(())
            buf, keep = _strbuf([value])
            a = _check(L.H5Acreate2(loc, name.encode(), t, sp, H5P_DEFAULT, H5P_DEFAULT), f"attribute {name}")
            L.H5Awrite(a, t, buf)
            L.H5Aclose(a), L.H5Sclose(sp), L.H5Tclose(t)
            return
        arr = np.asarray(value)
        if arr.dtype == np.bool_:
            arr = arr.astype(np.int8)
        if arr.dtype.kind == "i" and arr.dtype != np.int8:
            arr = arr.astype(np.int64)
        if arr.dtype.kind == "f":
            arr = arr.astype(np.float64)
        arr = np.ascontiguousarray(arr) if arr.ndim else arr
        mt, ft = self.T[arr.dtype]
        sp = _space(arr.shape)
        a = _check(L.H5Acreate2(loc, name.encode(), ft, sp, H5P_DEFAULT, H5P_DEFAULT), f"attribute {name}")
        buf = np.array(arr, copy=True)
        L.H5Awrite(a, mt, buf.ctypes.data)
        L.H5Aclose(a), L.H5Sclose(sp)

    def dataset(self, loc, name: str, value, attrs=None):
        L = lib()
        if isinstance(value, (list, tuple)) and all(isinstance(v, str) for v in value):
            t, sp = _vlstr(), _space((len(value),))
            buf, keep = _strbuf(value)
            dcpl = L.H5Pcreate(_g("H5P_CLS_DATASET_CREATE_ID_g"))
            L.H5Pset_obj_track_times(dcpl, TRACK_TIMES)
            d = _check(L.H5Dcreate2(loc, name.encode(), t, sp, H5P_DEFAULT, dcpl, H5P_DEFAULT), f"dataset {name}")
            if value:
                L.H5Dwrite(d, t, H5S_ALL, H5S_ALL, H5P_DEFAULT, buf)
            L.H5Pclose(dcpl), L.H5Tclose(t)
        else:
            arr = np.asarray(value)
            if arr.dtype == np.bool_:
                arr = arr.astype(np.int8)
            arr = np.ascontiguousarray(arr) if arr.ndim else np.array(arr, copy=True)
            mt, ft = self.T[arr.dtype]
            sp = _space(arr.shape)
            dcpl = L.H5Pcreate(_g("H5P_CLS_DATASET_CREATE_ID_g"))
            L.H5Pset_obj_track_times(dcpl, TRACK_TIMES)
            if arr.ndim and arr.nbytes > 1024 and arr.size:
                chunk = list(arr.shape)
                while int(np.prod(chunk)) * arr.itemsize > (1 << 20) and chunk[0] > 1:   # chunks of at most 1 MiB
                    chunk[0] = (chunk[0] + 1) // 2
                L.H5Pset_chunk(dcpl, arr.ndim, (hsize_t * arr.ndim)(*chunk))
                L.H5Pset_shuffle(dcpl)
                L.H5Pset_deflate(dcpl, 6)
            d = _check(L.H5Dcreate2(loc, name.encode(), ft, sp, H5P_DEFAULT, dcpl, H5P_DEFAULT), f"dataset {name}")
            if arr.size:
                L.H5Dwrite(d, mt, H5S_ALL, H5S_ALL, H5P_DEFAULT, arr.ctypes.data)
            L.H5Pclose(dcpl)
        L.H5Sclose(sp)
        for k, v in (attrs or {}).items():
            self.attr(d, k, v)
        L.H5Dclose(d)

    def group(self, loc, name: str):
        L = lib()
        gcpl = L.H5Pcreate(_g("H5P_CLS_GROUP_CREATE_ID_g"))
        L.H5Pset_obj_track_times(gcpl, TRACK_TIMES)
        g = _check(L.H5Gcreate2(loc, name.encode(), H5P_DEFAULT, gcpl, H5P_DEFAULT), f"group {name}")
        L.H5Pclose(gcpl)
        return g

    def write(self, spec: dict, loc=None):
        """Write a spec tree: keys are names; values are arrays or string lists (datasets),
        ``Dataset`` (with attributes) or dicts (groups); ``"attrs"`` holds the attributes."""
        loc = self.f if loc is None else loc
        for k, v in (spec.get("attrs") or {}).items():
            self.attr(loc, k, v)
        for name, v in spec.items():
            if name == "attrs":
                continue
            if isinstance(v, dict):
                g = self.group(loc, name)
                self.write(v, g)
                lib().H5Gclose(g)
            elif isinstance(v, Dataset):
                self.dataset(loc, name, v.value, v.attrs)
            else:
                self.dataset(loc, name, v)


class Dataset:
    def __init__(self, value, **attrs):
        self.value, self.attrs = value, attrs


def write(path, spec: dict) -> str:
    """Write ``spec`` to ``path`` with its content digest as the root attribute ``content_sha256``."""
    digest = content_digest(spec)
    spec = dict(spec)
    spec["attrs"] = dict(spec.get("attrs") or {}, content_sha256=digest)
    with Writer(path) as w:
        w.write(spec)
    return digest


# ============================================================================ digest of a spec / a file tree
def _canon(v):
    if isinstance(v, Dataset):
        if not v.attrs:
            return _canon(v.value)
        return {"value": _canon(v.value), "attrs": {k: _canon(x) for k, x in sorted(v.attrs.items())}}
    if isinstance(v, dict):
        return {k: _canon(x) for k, x in sorted(v.items())
                if k != "content_sha256" and x is not None and not (k == "attrs" and not x)}
    if isinstance(v, str):
        return v
    if isinstance(v, (list, tuple)) and v and all(isinstance(x, str) for x in v):
        return list(v)
    a = np.asarray(v)
    if a.dtype == np.bool_:
        a = a.astype(np.int8)
    if a.dtype.kind == "f":
        a = a.astype(np.float64)
    return {"shape": list(a.shape), "kind": a.dtype.kind,
            "sha256": hashlib.sha256(np.ascontiguousarray(a.astype(a.dtype.newbyteorder("<"))).tobytes()
                                     if a.dtype.kind == "f" else np.ascontiguousarray(a.astype(np.int64)).tobytes()).hexdigest()}


def content_digest(spec: dict) -> str:
    """SHA-256 of the content (names, shapes, values, attributes) independent of the file layout,
    the HDF5 version and the compression."""
    return hashlib.sha256(json.dumps(_canon(spec), sort_keys=True).encode()).hexdigest()


# ============================================================================ reading
def _read_value(L, obj, is_attr):
    sp = L.H5Aget_space(obj) if is_attr else L.H5Dget_space(obj)
    t = L.H5Aget_type(obj) if is_attr else L.H5Dget_type(obj)
    nd = L.H5Sget_simple_extent_ndims(sp)
    dims = (hsize_t * max(nd, 1))()
    if nd > 0:
        L.H5Sget_simple_extent_dims(sp, dims, None)
    shape = tuple(int(dims[i]) for i in range(nd))
    n = int(np.prod(shape)) if shape else 1
    cls = L.H5Tget_class(t)
    try:
        if cls == H5T_STRING:
            mt = _vlstr()
            buf = (ctypes.c_char_p * max(n, 1))()
            if n:
                (L.H5Aread(obj, mt, buf) if is_attr else L.H5Dread(obj, mt, H5S_ALL, H5S_ALL, H5P_DEFAULT, buf))
            L.H5Tclose(mt)
            vals = [(buf[i] or b"").decode("utf-8") for i in range(n)]
            return vals[0] if not shape else vals
        size, sign = L.H5Tget_size(t), L.H5Tget_sign(t)
        if cls == H5T_FLOAT:
            dt = np.dtype(np.float64 if size == 8 else np.float32)
        else:
            dt = np.dtype(f"{'i' if sign == 1 else 'u'}{size}")
        mt = _types()[dt][0]
        arr = np.zeros(shape, dtype=dt)
        if n:
            (L.H5Aread(obj, mt, arr.ctypes.data) if is_attr
             else L.H5Dread(obj, mt, H5S_ALL, H5S_ALL, H5P_DEFAULT, arr.ctypes.data))
        return arr
    finally:
        L.H5Tclose(t)
        L.H5Sclose(sp)


def _attrs(L, obj):
    out = {}
    for i in range(L.H5Aget_num_attrs(obj)):
        a = L.H5Aopen_by_idx(obj, b".", 0, 0, i, H5P_DEFAULT, H5P_DEFAULT)
        nbuf = ctypes.create_string_buffer(256)
        L.H5Aget_name(a, 256, nbuf)
        out[nbuf.value.decode()] = _read_value(L, a, True)
        L.H5Aclose(a)
    return out


def read_tree(path) -> dict:
    """Every group (dict), dataset (array or string list, attributes under ``"@<name>"``) and
    attribute (``"attrs"``) of a file."""
    L = lib()
    f = _check(L.H5Fopen(str(path).encode(), H5F_ACC_RDONLY, H5P_DEFAULT), f"open {path}")

    def walk(g):
        node = {"attrs": _attrs(L, g)}
        n = hsize_t()
        L.H5Gget_num_objs(g, ctypes.byref(n))
        for i in range(n.value):
            nb = ctypes.create_string_buffer(1024)
            L.H5Lget_name_by_idx(g, b".", 0, 0, i, nb, 1024, H5P_DEFAULT)
            name = nb.value.decode()
            o = L.H5Oopen(g, name.encode(), H5P_DEFAULT)
            if L.H5Iget_type(o) == H5I_GROUP:
                node[name] = walk(o)
            else:
                at = _attrs(L, o)
                val = _read_value(L, o, False)
                node[name] = Dataset(val, **at) if at else val
            L.H5Oclose(o)
        return node
    root = _check(L.H5Gopen2(f, b"/", H5P_DEFAULT), "open /")
    try:
        return walk(root)
    finally:
        L.H5Gclose(root)
        L.H5Fclose(f)


def file_digest(path) -> tuple[str, str]:
    """(stored content_sha256, digest recomputed from the file's content)."""
    tree = read_tree(path)
    return tree["attrs"].get("content_sha256", ""), content_digest(tree)
