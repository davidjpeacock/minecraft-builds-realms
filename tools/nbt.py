"""Minimal, typed NBT reader and writer.

The structure format needs more than the original byte/int/string/list/compound
subset: entity and item data use shorts, longs, floats, doubles and the three
array tags. This module keeps the tag type explicit so a Python ``int`` is not
silently written as a byte and a Python ``float`` is not silently written as a
double in a field that requires a float.

Bare Python values use predictable defaults:

* ``bool``      -> TAG_Byte
* ``int``       -> TAG_Int
* ``float``     -> TAG_Double
* ``str``       -> TAG_String
* ``dict``      -> TAG_Compound
* ``list/tuple`` -> TAG_List (one element type, TAG_Compound when empty)

Use :class:`Byte`, :class:`Short`, :class:`Float`, :class:`Double` and the
array wrappers when a field needs a different tag. Use :class:`NBTList` when an
empty list needs an explicit element type.

No third-party packages are used.
"""

from __future__ import annotations

import gzip
import struct
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

TAG_END = 0
TAG_BYTE = 1
TAG_SHORT = 2
TAG_INT = 3
TAG_LONG = 4
TAG_FLOAT = 5
TAG_DOUBLE = 6
TAG_BYTE_ARRAY = 7
TAG_STRING = 8
TAG_LIST = 9
TAG_COMPOUND = 10
TAG_INT_ARRAY = 11
TAG_LONG_ARRAY = 12

TAG_NAMES = {
    TAG_END: "end",
    TAG_BYTE: "byte",
    TAG_SHORT: "short",
    TAG_INT: "int",
    TAG_LONG: "long",
    TAG_FLOAT: "float",
    TAG_DOUBLE: "double",
    TAG_BYTE_ARRAY: "byte_array",
    TAG_STRING: "string",
    TAG_LIST: "list",
    TAG_COMPOUND: "compound",
    TAG_INT_ARRAY: "int_array",
    TAG_LONG_ARRAY: "long_array",
}

_INT_RANGES = {
    TAG_BYTE: (-(2**7), 2**7 - 1),
    TAG_SHORT: (-(2**15), 2**15 - 1),
    TAG_INT: (-(2**31), 2**31 - 1),
    TAG_LONG: (-(2**63), 2**63 - 1),
}


class NBTError(ValueError):
    """A value cannot be represented as NBT."""


def _where(where: str | None) -> str:
    return f"{where}: " if where else ""


def _is_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _check_int(value: object, tag: int, where: str | None = None) -> int:
    name = TAG_NAMES[tag]
    if not _is_int(value):
        raise NBTError(
            f"{_where(where)}{name} value must be an integer, "
            f"not {type(value).__name__}"
        )
    lowest, highest = _INT_RANGES[tag]
    if not lowest <= value <= highest:
        raise NBTError(
            f"{_where(where)}{name} value {value} is outside "
            f"{lowest}..{highest}"
        )
    return int(value)


def _check_float(value: object, tag: int, where: str | None = None) -> float:
    name = TAG_NAMES[tag]
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise NBTError(
            f"{_where(where)}{name} value must be a number, "
            f"not {type(value).__name__}"
        )
    return float(value)


@dataclass(frozen=True)
class Byte:
    value: int

    def __post_init__(self) -> None:
        object.__setattr__(self, "value", _check_int(self.value, TAG_BYTE))


@dataclass(frozen=True)
class Short:
    value: int

    def __post_init__(self) -> None:
        object.__setattr__(self, "value", _check_int(self.value, TAG_SHORT))


@dataclass(frozen=True)
class Int:
    value: int

    def __post_init__(self) -> None:
        object.__setattr__(self, "value", _check_int(self.value, TAG_INT))


@dataclass(frozen=True)
class Long:
    value: int

    def __post_init__(self) -> None:
        object.__setattr__(self, "value", _check_int(self.value, TAG_LONG))


@dataclass(frozen=True)
class Float:
    value: float

    def __post_init__(self) -> None:
        object.__setattr__(self, "value", _check_float(self.value, TAG_FLOAT))


@dataclass(frozen=True)
class Double:
    value: float

    def __post_init__(self) -> None:
        object.__setattr__(self, "value", _check_float(self.value, TAG_DOUBLE))


@dataclass(frozen=True)
class ByteArray:
    value: tuple[int, ...]

    def __init__(self, value: Iterable[int]):
        items = tuple(
            _check_int(item, TAG_BYTE, "byte array element") for item in value
        )
        object.__setattr__(self, "value", items)


@dataclass(frozen=True)
class IntArray:
    value: tuple[int, ...]

    def __init__(self, value: Iterable[int]):
        items = tuple(
            _check_int(item, TAG_INT, "int array element") for item in value
        )
        object.__setattr__(self, "value", items)


@dataclass(frozen=True)
class LongArray:
    value: tuple[int, ...]

    def __init__(self, value: Iterable[int]):
        items = tuple(
            _check_int(item, TAG_LONG, "long array element") for item in value
        )
        object.__setattr__(self, "value", items)


class NBTList:
    """An NBT list whose element type is known even when the list is empty."""

    def __init__(self, element_type: int, items: Iterable = ()):
        if not _is_int(element_type) or not TAG_END <= element_type <= TAG_LONG_ARRAY:
            raise NBTError(f"invalid NBT list element type {element_type!r}")
        self.element_type = int(element_type)
        self.items = list(items)
        if self.element_type == TAG_END and self.items:
            raise NBTError("an end-tag list cannot contain values")
        for item in self.items:
            actual = _tag_id(item)
            if actual != self.element_type:
                raise NBTError(
                    "NBT list element type "
                    f"{TAG_NAMES.get(self.element_type, self.element_type)} does "
                    f"not match {TAG_NAMES.get(actual, actual)}"
                )

    def __len__(self) -> int:
        return len(self.items)

    def __iter__(self):
        return iter(self.items)

    def __eq__(self, other: object) -> bool:
        return (
            isinstance(other, NBTList)
            and self.element_type == other.element_type
            and self.items == other.items
        )

    def __repr__(self) -> str:
        name = TAG_NAMES.get(self.element_type, str(self.element_type))
        return f"NBTList({name!r}, {self.items!r})"


def _tag_id(value) -> int:
    if isinstance(value, bool):
        return TAG_BYTE
    if isinstance(value, Byte):
        return TAG_BYTE
    if isinstance(value, Short):
        return TAG_SHORT
    if isinstance(value, Int):
        return TAG_INT
    if isinstance(value, Long):
        return TAG_LONG
    if isinstance(value, Float):
        return TAG_FLOAT
    if isinstance(value, Double):
        return TAG_DOUBLE
    if isinstance(value, ByteArray):
        return TAG_BYTE_ARRAY
    if isinstance(value, IntArray):
        return TAG_INT_ARRAY
    if isinstance(value, LongArray):
        return TAG_LONG_ARRAY
    if isinstance(value, int):
        return TAG_INT
    if isinstance(value, float):
        return TAG_DOUBLE
    if isinstance(value, str):
        return TAG_STRING
    if isinstance(value, dict):
        return TAG_COMPOUND
    if isinstance(value, (NBTList, list, tuple)):
        return TAG_LIST
    raise NBTError(f"cannot serialize {type(value).__name__} as NBT")


def _list_type(items) -> int:
    if not items:
        return TAG_COMPOUND
    types = {_tag_id(item) for item in items}
    if len(types) != 1:
        names = ", ".join(TAG_NAMES.get(tag, str(tag)) for tag in sorted(types))
        raise NBTError(f"NBT lists must contain one element type, got {names}")
    return types.pop()


def _unwrap(value, tag: int):
    if tag == TAG_BYTE:
        return int(value.value) if isinstance(value, Byte) else int(value)
    if tag == TAG_SHORT:
        return int(value.value) if isinstance(value, Short) else int(value)
    if tag == TAG_INT:
        return int(value.value) if isinstance(value, Int) else int(value)
    if tag == TAG_LONG:
        return int(value.value) if isinstance(value, Long) else int(value)
    if tag == TAG_FLOAT:
        return float(value.value) if isinstance(value, Float) else float(value)
    if tag == TAG_DOUBLE:
        return float(value.value) if isinstance(value, Double) else float(value)
    return value


def _write_string(out: bytearray, value: str) -> None:
    data = value.encode("utf-8")
    if len(data) > 65535:
        raise NBTError(f"NBT string too long: {value[:40]!r}...")
    out += struct.pack(">H", len(data))
    out += data


def _write_payload(out: bytearray, tag: int, value) -> None:
    if tag == TAG_BYTE:
        out += struct.pack(">b", _unwrap(value, tag))
    elif tag == TAG_SHORT:
        out += struct.pack(">h", _unwrap(value, tag))
    elif tag == TAG_INT:
        out += struct.pack(">i", _unwrap(value, tag))
    elif tag == TAG_LONG:
        out += struct.pack(">q", _unwrap(value, tag))
    elif tag == TAG_FLOAT:
        out += struct.pack(">f", _unwrap(value, tag))
    elif tag == TAG_DOUBLE:
        out += struct.pack(">d", _unwrap(value, tag))
    elif tag == TAG_BYTE_ARRAY:
        items = value.value if isinstance(value, ByteArray) else tuple(value)
        out += struct.pack(">i", len(items))
        if items:
            out += struct.pack(f">{len(items)}b", *items)
    elif tag == TAG_STRING:
        _write_string(out, value)
    elif tag == TAG_LIST:
        if isinstance(value, NBTList):
            element_type, items = value.element_type, value.items
        else:
            items = list(value)
            element_type = _list_type(items)
        out.append(element_type)
        out += struct.pack(">i", len(items))
        for item in items:
            _write_payload(out, element_type, item)
    elif tag == TAG_COMPOUND:
        _write_compound_payload(out, value)
    elif tag == TAG_INT_ARRAY:
        items = value.value if isinstance(value, IntArray) else tuple(value)
        out += struct.pack(">i", len(items))
        if items:
            out += struct.pack(f">{len(items)}i", *items)
    elif tag == TAG_LONG_ARRAY:
        items = value.value if isinstance(value, LongArray) else tuple(value)
        out += struct.pack(">i", len(items))
        if items:
            out += struct.pack(f">{len(items)}q", *items)
    else:
        raise NBTError(f"unsupported NBT tag {tag}")


def _write_compound_payload(out: bytearray, value: dict) -> None:
    for key, item in value.items():
        if not isinstance(key, str):
            raise NBTError("NBT compound keys must be strings")
        tag = _tag_id(item)
        out.append(tag)
        _write_string(out, key)
        _write_payload(out, tag, item)
    out.append(TAG_END)


def validate_nbt(value, *, where: str | None = None) -> None:
    """Validate that ``value`` can be serialized, including integer ranges."""

    tag = _tag_id(value)
    if tag == TAG_COMPOUND:
        for key, item in value.items():
            if not isinstance(key, str):
                raise NBTError(f"{_where(where)}NBT compound keys must be strings")
            if not key:
                raise NBTError(f"{_where(where)}NBT compound keys may not be empty")
            validate_nbt(item, where=f"{where}.{key}" if where else key)
        return
    if tag == TAG_LIST:
        if isinstance(value, NBTList):
            element_type, items = value.element_type, value.items
        else:
            items = list(value)
            element_type = _list_type(items)
        if element_type == TAG_END and items:
            raise NBTError(f"{_where(where)}an end-tag list cannot contain values")
        for index, item in enumerate(items):
            actual = _tag_id(item)
            if actual != element_type:
                raise NBTError(
                    f"{_where(where)}list element {index} is "
                    f"{TAG_NAMES.get(actual, actual)}, expected "
                    f"{TAG_NAMES.get(element_type, element_type)}"
                )
            validate_nbt(item, where=f"{where}[{index}]" if where else f"[{index}]")
        return
    if tag == TAG_STRING:
        _write_string(bytearray(), value)
        return
    if tag in _INT_RANGES:
        _check_int(_unwrap(value, tag), tag, where)
        return
    if tag in (TAG_FLOAT, TAG_DOUBLE):
        _check_float(_unwrap(value, tag), tag, where)
        return
    if tag == TAG_BYTE_ARRAY:
        items = value.value if isinstance(value, ByteArray) else tuple(value)
        for item in items:
            _check_int(item, TAG_BYTE, where)
        return
    if tag == TAG_INT_ARRAY:
        items = value.value if isinstance(value, IntArray) else tuple(value)
        for item in items:
            _check_int(item, TAG_INT, where)
        return
    if tag == TAG_LONG_ARRAY:
        items = value.value if isinstance(value, LongArray) else tuple(value)
        for item in items:
            _check_int(item, TAG_LONG, where)
        return
    raise NBTError(f"{_where(where)}unsupported NBT value {value!r}")


def serialize(root: dict) -> bytes:
    if not isinstance(root, dict):
        raise NBTError("the NBT root must be a compound (dict)")
    validate_nbt(root)
    out = bytearray()
    out.append(TAG_COMPOUND)
    _write_string(out, "")
    _write_compound_payload(out, root)
    return bytes(out)


def _read_payload(handle, tag: int):
    def read(fmt: str):
        size = struct.calcsize(">" + fmt)
        data = handle.read(size)
        if len(data) != size:
            raise NBTError("truncated NBT data")
        return struct.unpack(">" + fmt, data)[0]

    if tag == TAG_BYTE:
        return Byte(read("b"))
    if tag == TAG_SHORT:
        return Short(read("h"))
    if tag == TAG_INT:
        return Int(read("i"))
    if tag == TAG_LONG:
        return Long(read("q"))
    if tag == TAG_FLOAT:
        return Float(read("f"))
    if tag == TAG_DOUBLE:
        return Double(read("d"))
    if tag == TAG_BYTE_ARRAY:
        length = read("i")
        data = handle.read(length)
        if len(data) != length:
            raise NBTError("truncated byte array")
        return ByteArray(struct.unpack(f">{length}b", data) if length else ())
    if tag == TAG_STRING:
        length = read("H")
        data = handle.read(length)
        if len(data) != length:
            raise NBTError("truncated string")
        return data.decode("utf-8")
    if tag == TAG_LIST:
        element_type = read("b")
        length = read("i")
        if length < 0:
            raise NBTError(f"negative NBT list length {length}")
        items = [_read_payload(handle, element_type) for _ in range(length)]
        return NBTList(element_type, items)
    if tag == TAG_COMPOUND:
        result: dict = {}
        while True:
            child_tag = read("b")
            if child_tag == TAG_END:
                return result
            name_length = read("H")
            name = handle.read(name_length).decode("utf-8")
            result[name] = _read_payload(handle, child_tag)
    if tag == TAG_INT_ARRAY:
        length = read("i")
        values = [read("i") for _ in range(length)]
        return IntArray(values)
    if tag == TAG_LONG_ARRAY:
        length = read("i")
        values = [read("q") for _ in range(length)]
        return LongArray(values)
    raise NBTError(f"unsupported NBT tag {tag}")


def loads(data: bytes) -> dict:
    """Parse an uncompressed or gzip-compressed NBT document."""

    if not isinstance(data, (bytes, bytearray)):
        raise TypeError("NBT data must be bytes")
    payload = bytes(data)
    if payload[:2] == b"\x1f\x8b":
        payload = gzip.decompress(payload)
    handle = memoryview(payload)
    stream = _Reader(handle)
    tag = stream.read_byte()
    if tag != TAG_COMPOUND:
        raise NBTError(f"NBT root must be a compound, got tag {tag}")
    name_length = stream.read_short()
    if name_length:
        stream.read(name_length)
    return _read_payload(stream, TAG_COMPOUND)


def load(path: str | Path) -> dict:
    return loads(Path(path).read_bytes())


class _Reader:
    def __init__(self, data: memoryview):
        self.data = data
        self.offset = 0

    def read(self, count: int) -> bytes:
        if count < 0 or self.offset + count > len(self.data):
            raise NBTError("truncated NBT data")
        value = bytes(self.data[self.offset : self.offset + count])
        self.offset += count
        return value

    def read_byte(self) -> int:
        if self.offset >= len(self.data):
            raise NBTError("truncated NBT data")
        value = self.data[self.offset]
        self.offset += 1
        return int(value)

    def read_short(self) -> int:
        size = struct.calcsize(">H")
        return struct.unpack(">H", self.read(size))[0]
