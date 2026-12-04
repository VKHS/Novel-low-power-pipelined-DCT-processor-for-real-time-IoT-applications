"""The ONNX file format (onnx.proto3, IR version 8) as protobuf messages, built at run time.

The ``onnx`` Python package is not needed to write or read the model files: this module
declares the messages of ``onnx.proto3`` that the files use, with their field numbers, and
lets the installed ``protobuf`` runtime encode and decode them.  ONNX Runtime, Netron and the
``onnx`` package read the result like any other ONNX file.
"""
from __future__ import annotations

import numpy as np
from google.protobuf import descriptor_pb2, descriptor_pool, message_factory

# TensorProto.DataType
FLOAT, UINT8, INT8, UINT16, INT16, INT32, INT64, STRING, BOOL, FLOAT16, DOUBLE = 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11
NP_OF = {FLOAT: np.float32, DOUBLE: np.float64, INT8: np.int8, INT16: np.int16, INT32: np.int32, INT64: np.int64,
         UINT8: np.uint8, UINT16: np.uint16, BOOL: np.bool_}
TYPE_OF = {np.dtype(v): k for k, v in NP_OF.items()}
# AttributeProto.AttributeType
A_FLOAT, A_INT, A_STRING, A_TENSOR, A_GRAPH, A_FLOATS, A_INTS, A_STRINGS = 1, 2, 3, 4, 5, 6, 7, 8

_F = descriptor_pb2.FieldDescriptorProto
_SCALAR = {"int64": _F.TYPE_INT64, "int32": _F.TYPE_INT32, "float": _F.TYPE_FLOAT, "double": _F.TYPE_DOUBLE,
           "string": _F.TYPE_STRING, "bytes": _F.TYPE_BYTES, "uint64": _F.TYPE_UINT64}

# message -> [(field, number, type, repeated)]; type is a scalar name or a message name
SCHEMA = {
    "TensorProto": [("dims", 1, "int64", True), ("data_type", 2, "int32", False), ("float_data", 4, "float", True),
                    ("int32_data", 5, "int32", True), ("string_data", 6, "bytes", True), ("int64_data", 7, "int64", True),
                    ("name", 8, "string", False), ("raw_data", 9, "bytes", False), ("double_data", 10, "double", True),
                    ("uint64_data", 11, "uint64", True), ("doc_string", 12, "string", False)],
    "Dimension": [("dim_value", 1, "int64", False), ("dim_param", 2, "string", False), ("denotation", 3, "string", False)],
    "TensorShapeProto": [("dim", 1, "Dimension", True)],
    "TensorTypeProto": [("elem_type", 1, "int32", False), ("shape", 2, "TensorShapeProto", False)],
    "TypeProto": [("tensor_type", 1, "TensorTypeProto", False), ("denotation", 6, "string", False)],
    "ValueInfoProto": [("name", 1, "string", False), ("type", 2, "TypeProto", False), ("doc_string", 3, "string", False)],
    "AttributeProto": [("name", 1, "string", False), ("f", 2, "float", False), ("i", 3, "int64", False),
                       ("s", 4, "bytes", False), ("t", 5, "TensorProto", False), ("floats", 7, "float", True),
                       ("ints", 8, "int64", True), ("strings", 9, "bytes", True), ("doc_string", 13, "string", False),
                       ("type", 20, "int32", False), ("ref_attr_name", 21, "string", False)],
    "NodeProto": [("input", 1, "string", True), ("output", 2, "string", True), ("name", 3, "string", False),
                  ("op_type", 4, "string", False), ("attribute", 5, "AttributeProto", True),
                  ("doc_string", 6, "string", False), ("domain", 7, "string", False)],
    "GraphProto": [("node", 1, "NodeProto", True), ("name", 2, "string", False), ("initializer", 5, "TensorProto", True),
                   ("doc_string", 10, "string", False), ("input", 11, "ValueInfoProto", True),
                   ("output", 12, "ValueInfoProto", True), ("value_info", 13, "ValueInfoProto", True)],
    "OperatorSetIdProto": [("domain", 1, "string", False), ("version", 2, "int64", False)],
    "StringStringEntryProto": [("key", 1, "string", False), ("value", 2, "string", False)],
    "FunctionProto": [("name", 1, "string", False), ("input", 4, "string", True), ("output", 5, "string", True),
                      ("attribute", 6, "string", True), ("node", 7, "NodeProto", True), ("doc_string", 8, "string", False),
                      ("opset_import", 9, "OperatorSetIdProto", True), ("domain", 10, "string", False)],
    "ModelProto": [("ir_version", 1, "int64", False), ("producer_name", 2, "string", False),
                   ("producer_version", 3, "string", False), ("domain", 4, "string", False),
                   ("model_version", 5, "int64", False), ("doc_string", 6, "string", False),
                   ("graph", 7, "GraphProto", False), ("opset_import", 8, "OperatorSetIdProto", True),
                   ("metadata_props", 14, "StringStringEntryProto", True), ("functions", 25, "FunctionProto", True)],
}


def _build():
    fdp = descriptor_pb2.FileDescriptorProto(name="pdct_onnx_subset.proto", package="onnx", syntax="proto2")
    for msg, fields in SCHEMA.items():
        m = fdp.message_type.add(name=msg)
        for name, num, typ, rep in fields:
            f = m.field.add(name=name, number=num,
                            label=_F.LABEL_REPEATED if rep else _F.LABEL_OPTIONAL)
            if typ in _SCALAR:
                f.type = _SCALAR[typ]                      # repeated scalars unpacked, as in onnx.proto (proto2)
            else:
                f.type = _F.TYPE_MESSAGE
                f.type_name = f".onnx.{typ}"
    pool = descriptor_pool.DescriptorPool()
    pool.Add(fdp)
    get = getattr(message_factory, "GetMessageClass", None)          # protobuf >= 4.21
    if get is None:                                                   # protobuf 3.20
        get = message_factory.MessageFactory(pool).GetPrototype
    return {msg: get(pool.FindMessageTypeByName(f"onnx.{msg}")) for msg in SCHEMA}


MSG = _build()
ModelProto = MSG["ModelProto"]


# ---------------------------------------------------------------------------- helpers
def tensor(name: str, array) -> "MSG['TensorProto']":
    a = np.asarray(array)
    if not a.flags.c_contiguous:
        a = a.copy(order="C")
    t = MSG["TensorProto"](data_type=TYPE_OF[a.dtype])
    if name:
        t.name = name
    t.dims.extend(a.shape)
    t.raw_data = a.astype(a.dtype.newbyteorder("<"), copy=False).tobytes()
    return t


def tensor_value(t) -> np.ndarray:
    dt = np.dtype(NP_OF[t.data_type]).newbyteorder("<")
    if t.raw_data:
        a = np.frombuffer(t.raw_data, dtype=dt)
    elif t.int64_data:
        a = np.array(t.int64_data, dtype=dt)
    elif t.double_data:
        a = np.array(t.double_data, dtype=dt)
    elif t.float_data:
        a = np.array(t.float_data, dtype=dt)
    elif t.int32_data:
        a = np.array(t.int32_data, dtype=dt)
    else:
        a = np.zeros(0, dtype=dt)
    return a.reshape(tuple(t.dims))


def attr(name: str, value):
    a = MSG["AttributeProto"](name=name)
    if isinstance(value, bool) or isinstance(value, (int, np.integer)):
        a.type, a.i = A_INT, int(value)
    elif isinstance(value, float):
        a.type, a.f = A_FLOAT, value
    elif isinstance(value, str):
        a.type, a.s = A_STRING, value.encode()
    elif isinstance(value, np.ndarray):
        a.type = A_TENSOR
        a.t.CopyFrom(tensor("", value))
    elif isinstance(value, (list, tuple)) and all(isinstance(v, (int, np.integer)) for v in value):
        a.type = A_INTS
        a.ints.extend(int(v) for v in value)
    else:
        raise TypeError(f"attribute {name}: {type(value)}")
    return a


def node(op: str, inputs, outputs, name: str = "", domain: str = "", doc: str = "", **attrs):
    n = MSG["NodeProto"](op_type=op)
    if name:
        n.name = name
    if domain:
        n.domain = domain
    if doc:
        n.doc_string = doc
    n.input.extend(inputs)
    n.output.extend(outputs)
    for k, v in attrs.items():
        n.attribute.append(attr(k, v))
    return n


def value_info(name: str, elem_type: int, shape, doc: str = ""):
    v = MSG["ValueInfoProto"](name=name)
    if doc:
        v.doc_string = doc
    tt = v.type.tensor_type
    tt.elem_type = elem_type
    shp = tt.shape
    shp.SetInParent()                  # present even with no dimensions: a scalar has the shape []
    for d in shape:
        dim = shp.dim.add()
        if isinstance(d, str):
            dim.dim_param = d
        else:
            dim.dim_value = int(d)
    return v


def opset(domain: str, version: int):
    return MSG["OperatorSetIdProto"](domain=domain, version=version)


def load(path) -> "ModelProto":
    m = ModelProto()
    with open(path, "rb") as f:
        m.ParseFromString(f.read())
    return m


def dumps(model) -> bytes:
    return model.SerializeToString(deterministic=True)
