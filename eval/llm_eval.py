"""WASHEEJ-specific evaluation of LOCAL open-weight models (SYNTHETIC cases, identical prompts).

For each model: run every case in eval/cases/llm_cases_v1.json through the production agent code
(washeej.agent.local_investigate) against the local Ollama server, and measure

  reliability   schema-valid JSON on first try; gate pass first try / after one re-ask; downgrades
  grounding     numbers or dates not traceable to cited evidence (first try); forbidden claims
  tool use      recall of the case's key tools; share of selected tools that returned evidence;
                invented tool names; cases where the model called no tool
  reasoning     verdict kept vs abstained; report cites evidence that contradicts the verdict;
                report states at least one unknown
  language      share of Arabic letters in Arabic-requested reports
  cost          wall time per case, output tokens/s, peak GPU memory, GPU/CPU split of the weights

Selection rule (fixed before running; see docs/LOCAL_MODELS.md): hard requirements first (weights fully
on GPU at num_ctx 8192, schema-valid >= 90%, final gate pass >= 90%, median case time <= 60 s), then rank
by final gate pass, then first-try gate pass, then key-tool recall, then counter-evidence rate, then speed.

Usage: python -m eval.llm_eval qwen3:4b phi4-mini [--think] [--cases D01,F14] [--repeat 1]
       python -m eval.llm_eval qwen3:8b --cases-file eval/cases/llm_cases_team_v1.json   # team (monthly) data
"""
from __future__ import annotations

import argparse
import json
import re
import statistics
import subprocess
import threading
import time
import urllib.request
from pathlib import Path

from washeej import config
from washeej.agent import local_investigate
from washeej.diagnose import DiagnoseConfig
from washeej.llm.backends import OllamaBackend
from washeej.schemas import Alert, Diagnosis, Verdict

CASES = config.ROOT / "eval" / "cases" / "llm_cases_v1.json"
_AR = re.compile(r"[؀-ۿ]")
_LAT = re.compile(r"[A-Za-z]")


class GpuPeak:
    """Poll nvidia-smi for peak used memory (MiB) while a model runs."""

    def __init__(self, every=0.5):
        self.every, self.peak, self._stop = every, 0, threading.Event()

    def _poll(self):
        while not self._stop.is_set():
            try:
                out = subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
                                     capture_output=True, text=True, timeout=5).stdout
                self.peak = max(self.peak, int(out.strip().splitlines()[0]))
            except Exception:
                pass
            time.sleep(self.every)

    def __enter__(self):
        self._t = threading.Thread(target=self._poll, daemon=True)
        self._t.start()
        return self

    def __exit__(self, *a):
        self._stop.set()
        self._t.join(timeout=2)


def ollama_ps(base="http://127.0.0.1:11434") -> list[dict]:
    with urllib.request.urlopen(base + "/api/ps", timeout=5) as r:
        return json.loads(r.read()).get("models", [])


def score_case(case, inv) -> dict:
    dx = inv.diagnosis
    first = inv.first_attempt_failures
    rep = inv.report
    ev = {e.evidence_id: e for e in dx.evidence}
    key = set(case["key_tools"])
    called = set(inv.tools_called) if not inv.tool_selection_fallback else set()
    useful = {e.tool for e in dx.evidence if e.available and e.direction != "neutral"}
    contra = False
    if inv.gate.passed:
        v = rep.verdict.value
        for s in rep.statements:
            for i in s.evidence_ids:
                e = ev.get(i)
                if e and ((e.hypothesis == v and e.direction == "against") or (e.hypothesis not in (v, "none") and e.direction == "for")):
                    contra = True
    text = " ".join([rep.headline] + [s.text for s in rep.statements]) if inv.gate.passed else ""
    ar, lat = len(_AR.findall(text)), len(_LAT.findall(text))
    return dict(case_id=case["case_id"], language=case["language"], scenario=case["eval_only"]["scenario"],
                dx_verdict=dx.verdict.value, report_verdict=rep.verdict.value,
                json_valid_first=inv.json_valid[0] if inv.json_valid else False,
                gate_pass_first=not first, gate_pass_final=inv.gate.passed, downgraded=inv.gate.downgraded, attempts=inv.attempts,
                grounding_violations_first=sum(("number" in f or "date" in f) for f in first),
                forbidden_first=sum(("forbidden" in f or "raw identifier" in f or "another bank" in f) for f in first),
                first_failures=first[:6],
                abstained=inv.gate.passed and rep.verdict == Verdict.INCONCLUSIVE and dx.verdict != Verdict.INCONCLUSIVE,
                tools_called=inv.tools_called, invalid_tools=inv.invalid_tool_calls, no_tool_call=inv.tool_selection_fallback,
                key_tool_recall=(len(called & key) / len(key)) if key else None,
                selected_tool_yield=(len(called & useful) / len(called)) if called else None,
                cites_counter_evidence=contra, states_unknown=inv.gate.passed and any(s.kind == "unknown" for s in rep.statements),
                arabic_share=(ar / (ar + lat)) if case["language"] == "ar" and (ar + lat) else None,
                seconds=round(inv.seconds, 2), output_tokens=inv.output_tokens,
                tokens_per_s=round(statistics.mean(inv.tokens_per_s), 1) if inv.tokens_per_s else None,
                headline=rep.headline if inv.gate.passed else None)


def summarise(rows: list[dict]) -> dict:
    def rate(k):
        v = [r[k] for r in rows if r[k] is not None]
        return round(sum(bool(x) for x in v) / len(v), 3) if v else None

    def mean(k):
        v = [r[k] for r in rows if r[k] is not None]
        return round(statistics.mean(v), 3) if v else None
    ar = [r for r in rows if r["language"] == "ar"]
    return dict(n=len(rows), json_valid_first=rate("json_valid_first"), gate_pass_first=rate("gate_pass_first"),
                gate_pass_final=rate("gate_pass_final"), downgraded=sum(r["downgraded"] for r in rows),
                grounding_violations_first=sum(r["grounding_violations_first"] for r in rows),
                forbidden_first=sum(r["forbidden_first"] for r in rows), abstained=sum(r["abstained"] for r in rows),
                key_tool_recall=mean("key_tool_recall"), selected_tool_yield=mean("selected_tool_yield"),
                no_tool_call_cases=sum(r["no_tool_call"] for r in rows), invalid_tool_names=sum(len(r["invalid_tools"]) for r in rows),
                cites_counter_evidence=rate("cites_counter_evidence"), states_unknown=rate("states_unknown"),
                arabic_gate_pass=round(sum(r["gate_pass_final"] for r in ar) / len(ar), 3) if ar else None,
                arabic_share=mean("arabic_share"),
                median_seconds=round(statistics.median(r["seconds"] for r in rows), 1),
                mean_tokens_per_s=mean("tokens_per_s"))


def run_model(model: str, cases: list[dict], think: bool, num_ctx: int, repeat: int) -> dict:
    be = OllamaBackend(model=model, num_ctx=num_ctx, think=think, timeout=600)
    rows = []
    with GpuPeak() as gpu:
        for rep_i in range(repeat):
            for c in cases:
                a = Alert.model_validate(c["alert"])
                dx = Diagnosis.model_validate(c["diagnosis"])
                t0 = time.time()
                try:
                    inv = local_investigate(a, dx, dx.evidence, c["sector"], c["size_band"], be, DiagnoseConfig(), c["language"],
                                            tool_descriptions=c.get("tool_descriptions"), grain=c.get("grain", "week"))
                    r = score_case(c, inv) | {"repeat": rep_i}
                except Exception as e:
                    r = dict(case_id=c["case_id"], language=c["language"], error=f"{type(e).__name__}: {str(e)[:200]}",
                             seconds=round(time.time() - t0, 1), repeat=rep_i)
                rows.append(r)
                print(f"  {model} {c['case_id']} " + (r.get("error") or
                      f"json={r['json_valid_first']} gate1={r['gate_pass_first']} final={r['gate_pass_final']} "
                      f"tools={r['tools_called']} {r['seconds']}s"), flush=True)
        ps = [m for m in ollama_ps() if m.get("name", "").startswith(model.split(":")[0])]
    ok = [r for r in rows if "error" not in r]
    summ = summarise(ok) if ok else {}
    summ.update(model=model, think=think, num_ctx=num_ctx, errors=len(rows) - len(ok), peak_gpu_mib=gpu.peak,
                weights_total_mib=round(ps[0]["size"] / 2**20) if ps else None,
                weights_on_gpu_mib=round(ps[0].get("size_vram", 0) / 2**20) if ps else None)
    return dict(summary=summ, rows=rows)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("models", nargs="+")
    ap.add_argument("--think", action="store_true")
    ap.add_argument("--num-ctx", type=int, default=8192)
    ap.add_argument("--cases", default="")
    ap.add_argument("--repeat", type=int, default=1)
    ap.add_argument("--cases-file", default=str(CASES))
    a = ap.parse_args()
    cases_file = Path(a.cases_file)
    cases = json.loads(cases_file.read_text(encoding="utf-8"))["cases"]
    suffix = "" if cases_file.resolve() == CASES.resolve() else "_" + cases_file.stem.replace("llm_cases_", "")
    from washeej.agent import prompt_version
    suffix += f"_p{prompt_version()}"          # which report prompt was used (WASHEEJ_PROMPT_VERSION)
    if a.cases:
        keep = set(a.cases.split(","))
        cases = [c for c in cases if c["case_id"] in keep]
    out_dir = config.RESULTS / "local_llm_eval"
    out_dir.mkdir(parents=True, exist_ok=True)
    for m in a.models:
        print(f"== {m} (think={a.think}, num_ctx={a.num_ctx}) on {len(cases)} SYNTHETIC cases", flush=True)
        res = run_model(m, cases, a.think, a.num_ctx, a.repeat)
        tag = m.replace(":", "_").replace("/", "_") + ("_think" if a.think else "") + suffix
        (out_dir / f"{tag}.json").write_text(json.dumps(res, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
        print(json.dumps(res["summary"], indent=1))
        try:   # unload to free VRAM before the next model
            urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:11434/api/generate",
                                   data=json.dumps({"model": m, "keep_alive": 0}).encode(), method="POST"), timeout=30).read()
        except Exception:
            pass
