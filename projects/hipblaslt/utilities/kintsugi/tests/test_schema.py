# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

import os

import pytest

from ..schema import SchemaError, atomic_write, decode, edit_id, encode


def test_canonical_bytes():
    data = '{\n  "a": "µs",\n  "b": true\n}\n'.encode("utf-8")
    assert encode({"b": True, "a": "µs"}) == data
    assert decode(data) == {"a": "µs", "b": True}
    with pytest.raises(ValueError):
        encode(float("nan"))


@pytest.mark.parametrize("value", [b'[{"m": 1, "m": 2}]', b"NaN", b"-Infinity", b"1e400"])
def test_ambiguous_json(value):
    with pytest.raises(SchemaError):
        decode(value)


def test_edit_id_matches_tensilelite():
    source = {"logic_sha256": "ab" * 32, "edit_id_scheme": "logic-row-v1"}
    edit = {"exact_index": 3, "solution_index": 1, "param": "GlobalSplitU", "from": 4, "to": 1}
    expected = "f128c247ff848f52ea4f36a0d37294175ccf66db7488b4d62be22b0af586e031"
    assert edit_id(edit, source) == expected
    assert edit_id(dict(edit, kernel_name="not part of the ID"), source) == expected


def test_atomic_write_respects_existing_destination(tmp_path):
    path = tmp_path / "cache"
    atomic_write(path, b"first", overwrite=False)
    with pytest.raises(FileExistsError):
        atomic_write(path, b"second", overwrite=False)
    assert path.read_bytes() == b"first"
    atomic_write(path, b"third", overwrite=True)
    assert path.read_bytes() == b"third"
    assert list(tmp_path.iterdir()) == [path]


@pytest.mark.parametrize("overwrite", [True, False])
def test_atomic_write_cleans_up_on_failure(tmp_path, monkeypatch, overwrite):
    path = tmp_path / "report"

    def fail(_):
        assert not path.exists()
        raise OSError("flush failed")

    monkeypatch.setattr(os, "fsync", fail)
    with pytest.raises(OSError, match="flush failed"):
        atomic_write(path, b"data", overwrite=overwrite)
    assert not list(tmp_path.iterdir())
