"""Missing source v2: seeds and dataset names (docs/program/27_Missing_Source_V2_Protocol.md section 6, approved 21 Dec 2026).
SYNTHETIC DATA ONLY.

Validation seeds 72027-72029 and held-out seeds 72030-72036 are new: free in the read-only sweep of every `meta/*.json` in
the three worktrees on 21 Dec 2026 and in the seed registries. They fall in the team generator's validation split
(`SPLIT_OF_SEEDS[72] == "val"`). Validation data are generated only after the freeze; held-out data only after a
validation go. Development data are dev1-3 and val1-3 (Part M's go / no-go already ran on val1-3).
"""
from __future__ import annotations

VALIDATION_SEEDS = (72027, 72028, 72029)
HELD_OUT_SEEDS = tuple(range(72030, 72037))
ALL = VALIDATION_SEEDS + HELD_OUT_SEEDS

DEVELOPMENT = tuple(f"team_v41_central_dev{i}" for i in (1, 2, 3)) + tuple(f"team_v41_central_val{i}" for i in (1, 2, 3))
VALIDATION = tuple(f"team_msv2_val_{i}" for i in (1, 2, 3))
HELD_OUT = tuple(f"team_msv2_h_{i}" for i in range(1, 8))
SEED_OF = dict(zip(VALIDATION + HELD_OUT, ALL))

# Already used or reserved elsewhere (protocol section 6); none may be reused here.
USED_ELSEWHERE = frozenset({*range(71001, 71004), *range(72001, 72004), *range(72011, 72027), *range(73011, 73015),
                            *range(81001, 81004), *range(82001, 82013), *range(83001, 83013), *range(91001, 91004)})
PROPOSED_TO_AHMAD = range(95001, 96000)
