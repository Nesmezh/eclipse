"""Apply an explicitly reviewed ARM64 updater-only patch manifest.
Never infer function signatures or patch addresses from names alone.
"""
import argparse
import hashlib
import json
import pathlib
import struct
import unittest

RET = bytes.fromhex("c0035fd6")
FALSE_RET = bytes.fromhex("00008052c0035fd6")

def apply(data, manifest):
    if data[:6] != b"\x7fELF\x02\x01" or struct.unpack_from("<H", data, 18)[0] != 183:
        raise ValueError("Expected little-endian AArch64 ELF")
    if hashlib.sha256(data).hexdigest() != manifest["sha256"]:
        raise ValueError("Original binary hash does not match reviewed manifest")
    entries = manifest["entries"]
    if not entries:
        raise ValueError("No reviewed updater entries")
    output = bytearray(data)
    used = set()
    for entry in entries:
        offset = int(entry["offset"], 0)
        expected = bytes.fromhex(entry["expected"])
        kind = entry["kind"]
        replacement = {"void": RET, "bool_false": FALSE_RET}[kind]
        if not entry.get("name") or not entry.get("reason"):
            raise ValueError("Missing review rationale")
        if offset < 64 or offset % 4 or len(expected) < len(replacement):
            raise ValueError("Invalid reviewed offset or prefix")
        if data[offset:offset+len(expected)] != expected:
            raise ValueError("Original instruction bytes mismatch: " + entry["name"])
        region = set(range(offset, offset+len(expected)))
        if used.intersection(region):
            raise ValueError("Overlapping reviewed entries")
        used.update(region)
        output[offset:offset+len(replacement)] = replacement
    if len(output) != len(data):
        raise AssertionError("ELF size changed")
    return bytes(output)

class Tests(unittest.TestCase):
    def setUp(self):
        self.data = b"\x7fELF\x02\x01" + bytes(12) + struct.pack("<H",183) + bytes(44) + b"\x11" * 24
        self.manifest = {"sha256":hashlib.sha256(self.data).hexdigest(),"entries":[{"offset":"0x40","expected":"1111111111111111","kind":"bool_false","name":"synthetic","reason":"unit test"}]}
    def test_patch(self):
        out = apply(self.data,self.manifest)
        self.assertEqual(out[:64], self.data[:64])
        self.assertEqual(out[64:72], FALSE_RET)
        self.assertEqual(out[72:], self.data[72:])
    def test_bad_prefix(self):
        self.manifest["entries"][0]["expected"]="0000000000000000"
        with self.assertRaises(ValueError): apply(self.data,self.manifest)
    def test_bad_hash(self):
        self.manifest["sha256"]="invalid"
        with self.assertRaises(ValueError): apply(self.data,self.manifest)
    def test_empty_manifest(self):
        self.manifest["entries"]=[]
        with self.assertRaises(ValueError): apply(self.data,self.manifest)

if __name__ == "__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--self-test", action="store_true")
    p.add_argument("--input", type=pathlib.Path)
    p.add_argument("--manifest", type=pathlib.Path)
    p.add_argument("--output", type=pathlib.Path)
    a=p.parse_args()
    if a.self_test:
        unittest.main(argv=["patch_update_entries"])
    else:
        if not all((a.input,a.manifest,a.output)) or a.input.resolve()==a.output.resolve():
            p.error("Provide a reviewed manifest and distinct output path")
        out=apply(a.input.read_bytes(),json.loads(a.manifest.read_text()))
        a.output.write_bytes(out)
