"""Tests for the typed NBT reader and writer."""

from __future__ import annotations

import gzip
import unittest

from tools.nbt import (
    Byte,
    ByteArray,
    Double,
    Float,
    Int,
    IntArray,
    Long,
    LongArray,
    NBTError,
    NBTList,
    Short,
    TAG_BYTE,
    TAG_COMPOUND,
    TAG_DOUBLE,
    TAG_FLOAT,
    TAG_INT,
    TAG_STRING,
    load,
    loads,
    serialize,
)


class NBTRoundTripTests(unittest.TestCase):
    def test_every_tag_round_trips(self) -> None:
        root = {
            "byte": Byte(-5),
            "short": Short(300),
            "int": Int(70_000),
            "long": Long(2**40),
            "float": Float(1.25),
            "double": Double(2.5),
            "byte_array": ByteArray([-1, 2, 127, -128]),
            "string": "hello",
            "list": NBTList(TAG_INT, [Int(1), Int(2), Int(-3)]),
            "empty_compound_list": NBTList(TAG_COMPOUND, []),
            "empty_end_list": NBTList(0, []),
            "compound": {"nested": Byte(1), "text": "value"},
            "int_array": IntArray([1, -2, 3]),
            "long_array": LongArray([1, 2**40]),
        }
        parsed = loads(serialize(root))
        self.assertEqual(parsed, root)

    def test_bare_python_defaults(self) -> None:
        parsed = loads(
            serialize(
                {
                    "bool": True,
                    "int": 7,
                    "float": 1.5,
                    "string": "x",
                    "list": [1, 2],
                    "empty": [],
                }
            )
        )
        self.assertEqual(parsed["bool"], Byte(1))
        self.assertEqual(parsed["int"], Int(7))
        self.assertEqual(parsed["float"], Double(1.5))
        self.assertEqual(parsed["string"], "x")
        self.assertEqual(parsed["list"].element_type, TAG_INT)
        self.assertEqual(parsed["empty"].element_type, TAG_COMPOUND)

    def test_gzip_load_and_file_load(self) -> None:
        import tempfile
        from pathlib import Path

        data = gzip.compress(serialize({"value": Int(9)}), mtime=0)
        self.assertEqual(loads(data)["value"], Int(9))
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "value.nbt"
            path.write_bytes(data)
            self.assertEqual(load(path)["value"], Int(9))

    def test_list_element_type_mismatch(self) -> None:
        with self.assertRaises(NBTError):
            NBTList(TAG_FLOAT, [1.0])
        with self.assertRaises(NBTError):
            serialize({"list": [Byte(1), "two"]})

    def test_empty_list_needs_explicit_type_for_non_compound(self) -> None:
        parsed = loads(serialize({"list": NBTList(TAG_STRING, [])}))
        self.assertEqual(parsed["list"].element_type, TAG_STRING)
        self.assertEqual(parsed["list"].items, [])

    def test_scalar_ranges(self) -> None:
        for value in (128, -129, True, 1.5):
            with self.subTest(value=value):
                with self.assertRaises(NBTError):
                    Byte(value)
        with self.assertRaises(NBTError):
            Short(2**15)
        with self.assertRaises(NBTError):
            Int(2**31)
        with self.assertRaises(NBTError):
            Long(2**63)
        with self.assertRaises(NBTError):
            ByteArray([128])
        with self.assertRaises(NBTError):
            IntArray([2**31])
        with self.assertRaises(NBTError):
            LongArray([2**63])

    def test_unsupported_python_values(self) -> None:
        with self.assertRaises(NBTError):
            serialize({"set": {1, 2}})
        with self.assertRaises(NBTError):
            serialize({"none": None})
        with self.assertRaises(NBTError):
            serialize({1: "non-string key"})

    def test_string_length(self) -> None:
        with self.assertRaises(NBTError):
            serialize({"text": "x" * 65_536})

    def test_truncated_data(self) -> None:
        data = serialize({"value": Int(1)})
        with self.assertRaises(NBTError):
            loads(data[:-2])

    def test_root_must_be_compound(self) -> None:
        with self.assertRaises(TypeError):
            loads("not bytes")
        with self.assertRaises(NBTError):
            loads(b"\x03\x00\x00")


class NBTTypeTagTests(unittest.TestCase):
    def test_tag_ids(self) -> None:
        self.assertEqual(loads(serialize({"x": Byte(1)}))["x"], Byte(1))
        self.assertEqual(loads(serialize({"x": 1}))["x"], Int(1))
        self.assertEqual(loads(serialize({"x": 1.0}))["x"], Double(1.0))
        self.assertEqual(loads(serialize({"x": "s"}))["x"], "s")


if __name__ == "__main__":
    unittest.main()
