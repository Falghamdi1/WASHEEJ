# Phase A: what runs locally, and how we show it

**Data:** SYNTHETIC. This note describes the design and the tests. It is not a legal or regulatory assessment.

## Checked automatically: `tests/test_no_egress.py`

A guard blocks every connection to a host that is not this machine, including DNS lookups, and records any attempt. Under that guard, the following run with **zero outside connection attempts**.

| Test | What runs |
|---|---|
| Guard self-check | Connecting to `example.com` is blocked and recorded |
| Detection to concern level | Full `team_v1` detection, then 25 investigations with evidence, diagnosis, gate and concern level |
| Local model, outside endpoint | A model URL pointing at a non-local address is **refused in code before any connection**, and WASHEEJ falls back to the template report |
| Engine and API | The chronological engine runs to Dec 2025 through the API; overview, cases and customers are served |
| Frontend | No script, stylesheet, font, `fetch` or `EventSource` loads from a remote host. The IBM Plex fonts are bundled through `@fontsource` |

## Checked by hand, 20 Nov 2026 (`netstat` snapshot)

- Ollama listens on `127.0.0.1:11434` only.
- The WASHEEJ server listens on `127.0.0.1:8600` only.
- Neither process had a connection to a non-local address.
- `OLLAMA_NO_CLOUD=1` is set for the user.

## What reaches the model

The model receives:
- a pseudonymous customer ID (`CL-xxxxx`);
- the sector and size band;
- the diagnosis scores;
- evidence sentences built from aggregate figures.

Company names, RM notes and raw Arabic interaction text are not sent by default. Arabic notes are classified by the rule-based classifier at runtime.

**Update, Phase E:** if the optional hybrid Arabic reader is switched on (`WASHEEJ_ARABIC_READER=hybrid`), **one note's text at a time is sent to the local model**. It is off by default. With report prompt v2 the pseudonymous customer ID is no longer sent either. See `deliverables/phase_e/01_Results.md`.

## Not covered

- **The operating system and the Ollama binary** are outside the test. Ollama's desktop app can check for updates. For an air-gapped setup, use the headless server with update checks disabled.
- **Installation needs the internet once,** to install packages and pull the model weights. Those steps belong in the bank's software-supply process. Weights can be loaded offline as GGUF files.
- **Aggregated, pseudonymous data is still customer data.**

## How to demonstrate it live

1. Turn off Wi-Fi or unplug the network.
2. Run `python -m pytest tests/test_no_egress.py -q`.
3. Start the platform, run the timeline, open a case, and ask the local model for a report.
4. Run `netstat -ano` and show that the only listeners are on `127.0.0.1`.

## What to say, and what not to claim

**Say:** "WASHEEJ is built to run inside the bank's environment. The AI model runs on the same machine, and the tests show the product makes no outside connections."

**Do not say:** "PDPL-compliant", "certified" or "approved". Compliance is decided by the bank's data-protection and legal teams for a real deployment, not by a prototype.
