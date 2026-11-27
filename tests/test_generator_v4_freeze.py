"""Generator v4 is FROZEN (deliverables/data_intelligence/17_Generator_v4_Freeze.md). Any change to these files voids the
validation and sealed-test data, so it needs a new decision, a new freeze note and new data. SYNTHETIC DATA ONLY.
The v3.1 files it imports stay frozen by tests/test_generator_v3_freeze.py."""
import hashlib

import pytest

from washeej import config

FROZEN = {
    "simgen/generator_v4.py": "a2ef04fcd932b0ff8d404eea8e4323c96dbf37a6e12909012d5c50c96714f039",
    "simgen/delivery.py": "ecb1a271f2843eaf67e546310423da22e264e5a8ac409ef2265a0542212e1d10",
    "simgen/run_v4.py": "2b032c7e1d8174e5b70bd183e22b1ff76bb99c8cb0789928777917a11cf26068",
}


@pytest.mark.parametrize("path", sorted(FROZEN))
def test_frozen_file_is_unchanged(path):
    b = (config.ROOT / path).read_bytes().replace(b"\r\n", b"\n")
    assert hashlib.sha256(b).hexdigest() == FROZEN[path], f"{path} changed after the freeze"
