"""A frozen LightGBM text model checked out with CRLF line endings makes lgb.Booster(model_file=...) abort the whole Python process (exit code 3,
no pytest summary; found 25 Dec 2026). LightGBM jumps between trees by the byte lengths in the header line tree_sizes=, and those only hold for LF.
Git for Windows writes CRLF when core.autocrlf=true unless .gitattributes says otherwise, so check the bytes first and end the session with a message."""
import json
import re

import pytest

from eval import s2_freeze as FZ
from washeej import config


def _offsets_hold(raw: bytes) -> bool:
    """True if every tree_sizes= offset lands on its own 'Tree=i' line, the way LightGBM's loader reads the file."""
    m = re.search(rb"^tree_sizes=([0-9 ]+)\r?$", raw, re.M)
    pos = raw.find(b"Tree=0")
    if not m or pos < 0:
        return False
    for i, n in enumerate(int(x) for x in m.group(1).split()):
        if not raw.startswith(b"Tree=%d" % i, pos):
            return False
        pos += n
    return True


def test_frozen_lightgbm_models_keep_their_tree_offsets():
    spec = json.loads(FZ.SPEC.read_text(encoding="utf-8"))["banks"]
    files = sorted({s["model_file"] for vs in spec.values() for s in vs.values()})
    bad = [f for f in files if not _offsets_hold((config.ROOT / f).read_bytes())]
    if bad:
        pytest.exit(f"{len(bad)} of {len(files)} frozen LightGBM models have CRLF line endings (first: {bad[0]}). LightGBM aborts the process on them: "
                    "re-checkout with LF (see .gitattributes). Stopping before it does.")
