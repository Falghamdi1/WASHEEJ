"""Generator v3 is FROZEN (deliverables/data_intelligence/05_Generator_Freeze.md). Any change to these files voids the
sealed test, so it needs a new decision, a new freeze note and new validation and test data. SYNTHETIC DATA ONLY."""
import hashlib

import pytest

from washeej import config

FROZEN = {
    "washeej/sim/team_generator_v3.py": "54c9b34e967404e13aec9613958f4ed888fd4e0113722d7e371045007fb4ee2b",
    "washeej/sim/team_generator_v2.py": "449b7c033bc72a1e9934791bb648672360f2ee890d3ceb90772f5b661347f21c",
    "washeej/sim/team_generator.py": "0c71897f74f44b791c6cfad129a5eb91dd043538b6135d67d5e9ed64ccb8efbd",
    "washeej/calendar.py": "3fe9fb35889eab18d94a31895175d6e941f9207257b7818bcd01f9487f061791",
    "washeej/team/load.py": "5062d61e2adaa2c61cb6a59fb644147761bf86d7cfb7018583b2739c1c94f220",
    "washeej/team/fieldmap.py": "9307228e2f46b67b6c1c300fbaad864719353a22dcc3a1fad254c4acfbcc9eec",
    "data/team/approved_v1/STC_Bank_Dataset_Template_empty.xlsx": "eaf46ef062d5c4b9ed74aee70469b38d01881a5aee40ab9705bd0f38e6ab48e4",
}


@pytest.mark.parametrize("path", sorted(FROZEN))
def test_frozen_file_is_unchanged(path):
    b = (config.ROOT / path).read_bytes()
    if path.endswith(".py"):
        b = b.replace(b"\r\n", b"\n")                 # line endings differ between checkouts
    assert hashlib.sha256(b).hexdigest() == FROZEN[path], f"{path} changed after the freeze"
