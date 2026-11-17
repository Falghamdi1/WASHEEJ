# WASHEEJ_HANDOVER — Inventory and verification

Generated 16 Nov 2026; updated 17 Nov 2026 (added sector series, Berka, UCI Online Retail II and their assessments). Every file in the package is listed below with its size, the first 16 characters of its sha256 and its origin. Full checksums are in `MANIFEST.sha256`.

## Verification results

| Check | Result |
|---|---|
| Real-data test 2 reproduces saved output | PASS |
| Real-data test 1 reproduces saved output | PASS |
| English deck rebuilds from package files | PASS |
| Illustrative series regenerate identically | PASS |
| Real dataset sha256 unchanged | PASS |
| Berka panel and checks reproduce from the original files | PASS |
| Online Retail II panel and checks reproduce | PASS |
| Sector file: dates and Total match the original series; 4 sector sums match the API | PASS |
| All file paths cited in the top-level docs exist | PASS |
| All 13 requested items present | PASS |

- **117 files are byte-identical copies** of the original files from the working sessions (matched by sha256 against the source workspace and your uploads).
- **24 files were created or transcribed for this handover** (documents, the recreated diagram, the reference screenshot, verbatim copies of the Project docs and instructions, the draft agent prompt).
- Not counted: `INVENTORY.md` and `MANIFEST.sha256` themselves.
- Paths that point to folders the roadmap will create (`data/processed/synthetic/`, the ledger) are expected not to exist yet.

## Requested items

| Requested | Present | Notes |
|---|---|---|
| README.md | Yes | Overview and setup |
| PRODUCT_REQUIREMENTS.md | Yes | Includes brand and screens |
| TECHNICAL_ARCHITECTURE.md | Yes | |
| DATA_DICTIONARY.md | Yes | |
| DATA_SOURCES.md | Yes | |
| RESEARCH_AND_REFERENCES.md | Yes | Consolidated source register |
| IMPLEMENTATION_STATUS.md | Yes | |
| ROADMAP.md | Yes | |
| HACKATHON_CRITERIA.md | Yes | Official challenge text re-checked 16 Nov |
| /data | Yes | `original/` (real, read-only) separated from `processed/` |
| /assets | Yes | **No logo exists** (see `assets/logos/NO_LOGO_EXISTS.md`) |
| /prompts | Yes | **No product agent prompt existed**; a clearly marked draft is included |
| /code | Yes | Existing scripts only. **No product code exists yet** |

## §9.3 Missing, not exportable, or deliberately excluded

| Item | Why it is not in the package | Best way to get it |
|---|---|---|
| Any product code (simulator, models, agent, gate, UI) | Never built | Build per `ROADMAP.md` |
| A logo image | Never designed | Text wordmark only; design one if wanted |
| 13 of the 17 sector series (and the "number of transactions" measure) | Only 4 sectors were pulled on 17 Nov (each needs a browser read; the shell cannot reach KAPSARC) | Same API query as `DATA_SOURCES.md` ("Added 17 Nov 2026"); API sums for all sectors are in `docs/data_assessments/SECTOR_DATA_USEFULNESS.md` |
| Full KAPSARC dataset (31,262 records) | Only the national total series was saved | Export from https://datasource.kapsarc.org/explore/dataset/point-of-sale-transactions-by-sector-and-city/ (`/exports/csv`) |
| Exact KAPSARC API filter used for the CSV | Not recorded | Filter Total sector + Total city + value measure; check the sum 2,937,772,769 |
| Script that produced `pos_chart.json` | Ad-hoc session code, not kept | Derivation rule documented and re-verified (`DATA_SOURCES.md`) |
| TTS/ASR models (865 MB) | Size; publicly downloadable | kokoro-en-v0_19, vits-piper-ar_JO-kareem-medium, sherpa-onnx-whisper-base from https://github.com/k2-fsa/sherpa-onnx/releases (URLs verified 16 Nov; full links in `RESEARCH_AND_REFERENCES.md`) |
| Video intermediates (per-scene clips, voice/music/SFX WAV stems, about 400 MB) | Regenerable | Run `code/video/produce.py` after fixing paths |
| QA scratch images (`chk.jpg`, `chk2.jpg`, `frames.jpg`) | Scratch only | Not needed |
| `preview_test.mp3` (61 bytes) | An error body from a blocked download, not audio | Not needed |
| ElevenLabs narration audio | Generation never ran (free tier busy; nothing charged) | Generate in your ElevenLabs workspace from flow `ZggUTdh9vaXUMKFEoKVb` or the scripts in `prompts/narration/` |
| Interactive charts and widgets shown in chat | Rendered in the chat, not files | The pipeline diagram was recreated in `assets/diagrams/`; the chat itself stays in claude.ai |
| The Claude Project chat history | Lives in claude.ai | All decisions are recorded in `docs/project_record/` |
| IBM AMLworld, J.P. Morgan synthetic data, PaySim | Not downloaded (Kaggle unreachable; JPM by request; PaySim weak fit) | Listed with reasons in `docs/data_assessments/FOREIGN_DATA_USEFULNESS.md` |
| Berka and UCI copies are GitHub mirrors, not the official hosts | Official hosts unreachable from the sandbox | Row counts match the official counts; the UCI workbook was not byte-compared with UCI's own file |

## Every file

| Path | Size | sha256 (16) | Origin |
|---|---|---|---|
| `CLAUDE.md` | 3.6 KB | `13b5acd622045d91` | Written 16 Nov |
| `DATA_DICTIONARY.md` | 9.3 KB | `e6161217ac564169` | Original — byte-identical to `WASHEEJ_DATA_PACK/DATA_DICTIONARY.md` |
| `DATA_SOURCES.md` | 10.8 KB | `07a50730f2c1ee25` | Written/split 16 Nov |
| `HACKATHON_CRITERIA.md` | 6.7 KB | `7f8e5a722205f3b3` | Written 16 Nov from the official site |
| `IMPLEMENTATION_STATUS.md` | 4.2 KB | `890c75d7c24bc399` | Split from master handover 16 Nov |
| `PRODUCT_REQUIREMENTS.md` | 16.3 KB | `522812580ea408b2` | Split from master handover 16 Nov |
| `README.md` | 6.7 KB | `68ecc8ff09b3acde` | Written 16 Nov |
| `RESEARCH_AND_REFERENCES.md` | 10.8 KB | `ccd414e316b63a87` | Written/split 16 Nov |
| `ROADMAP.md` | 7.6 KB | `cc95e8a1d929b7a7` | Split from master handover 16 Nov |
| `TECHNICAL_ARCHITECTURE.md` | 9.4 KB | `01750f4241ee3d7f` | Split from master handover 16 Nov |
| `assets/archive_CRI_superseded/CRI_Explainer_AR.pdf` | 197.2 KB | `bbe20944186a5e60` | Original — byte-identical to `cri/out/CRI_Explainer_AR.pdf` |
| `assets/archive_CRI_superseded/CRI_Explainer_AR.pptx` | 106.8 KB | `36c116890344651c` | Original — byte-identical to `cri/out/CRI_Explainer_AR.pptx` |
| `assets/archive_CRI_superseded/CRI_Explainer_EN.pdf` | 199.0 KB | `219ba78857f7af34` | Original — byte-identical to `cri/out/CRI_Explainer_EN.pdf` |
| `assets/archive_CRI_superseded/CRI_Explainer_EN.pptx` | 100.7 KB | `3b8a7f74dcc31d5f` | Original — byte-identical to `cri/out/CRI_Explainer_EN.pptx` |
| `assets/archive_CRI_superseded/CRI_Silent_Animatic_AR.mp4` | 2.2 MB | `81667d7329d52505` | Original — byte-identical to `cri/out/CRI_Silent_Animatic_AR.mp4` |
| `assets/archive_CRI_superseded/CRI_Silent_Animatic_EN.mp4` | 2.6 MB | `e423d5bfd30d251e` | Original — byte-identical to `cri/out/CRI_Silent_Animatic_EN.mp4` |
| `assets/archive_CRI_superseded/CRI_Video_Scene_Assets_AR.zip` | 1.9 MB | `b802d9311e5afbe6` | Original — byte-identical to `cri/out/CRI_Video_Scene_Assets_AR.zip` |
| `assets/archive_CRI_superseded/CRI_Video_Scene_Assets_EN.zip` | 2.0 MB | `a83e4a6c1fa5c707` | Original — byte-identical to `cri/out/CRI_Video_Scene_Assets_EN.zip` |
| `assets/archive_CRI_superseded/CRI_Video_Storyboard_EN_AR.md` | 13.2 KB | `027c1e7ef6bb6fe0` | Original — byte-identical to `cri/out/CRI_Video_Storyboard_EN_AR.md` |
| `assets/archive_CRI_superseded/build.bak.js` | 23.6 KB | `7922dbdb9072acdd` | Original — byte-identical to `cri/build/build.bak.js` |
| `assets/archive_CRI_superseded/strings.bak.js` | 35.8 KB | `9cf0241d0c20dca6` | Original — byte-identical to `cri/build/strings.bak.js` |
| `assets/audio/narration_AR/meta.json` | 504 B | `b5541d066242c110` | Original — byte-identical to `wsj/audio/ar/meta.json` |
| `assets/audio/narration_AR/scene_01.wav` | 947.5 KB | `304d43aa25c19ba5` | Original — byte-identical to `wsj/audio/ar/scene_01.wav` |
| `assets/audio/narration_AR/scene_02.wav` | 1.3 MB | `c783b14ba0caa85b` | Original — byte-identical to `wsj/audio/ar/scene_02.wav` |
| `assets/audio/narration_AR/scene_03.wav` | 1.5 MB | `58c46751393a743a` | Original — byte-identical to `wsj/audio/ar/scene_03.wav` |
| `assets/audio/narration_AR/scene_04.wav` | 990.5 KB | `cf5f3d3c1a5af105` | Original — byte-identical to `wsj/audio/ar/scene_04.wav` |
| `assets/audio/narration_AR/scene_05.wav` | 463.5 KB | `1f0a581c5326d7c0` | Original — byte-identical to `wsj/audio/ar/scene_05.wav` |
| `assets/audio/narration_AR/scene_06.wav` | 994.0 KB | `ca01e02cc46182fd` | Original — byte-identical to `wsj/audio/ar/scene_06.wav` |
| `assets/audio/narration_AR/scene_07.wav` | 986.5 KB | `9a5418fefdce9880` | Original — byte-identical to `wsj/audio/ar/scene_07.wav` |
| `assets/audio/narration_AR/scene_08.wav` | 643.5 KB | `2f8839eab115b25e` | Original — byte-identical to `wsj/audio/ar/scene_08.wav` |
| `assets/audio/narration_AR/scene_09.wav` | 606.5 KB | `b24d4f43006a9efe` | Original — byte-identical to `wsj/audio/ar/scene_09.wav` |
| `assets/audio/narration_AR/scene_10.wav` | 868.0 KB | `d01983675d02e6f4` | Original — byte-identical to `wsj/audio/ar/scene_10.wav` |
| `assets/audio/narration_AR/scene_11.wav` | 459.5 KB | `a3b50089efb3a456` | Original — byte-identical to `wsj/audio/ar/scene_11.wav` |
| `assets/audio/narration_AR/scene_12.wav` | 574.5 KB | `79fb5917fd7297b2` | Original — byte-identical to `wsj/audio/ar/scene_12.wav` |
| `assets/audio/narration_EN/meta.json` | 458 B | `55aa9b3df11333b4` | Original — byte-identical to `wsj/audio/en/meta.json` |
| `assets/audio/narration_EN/scene_01.wav` | 744.0 KB | `2b0d2f8a6046b81a` | Original — byte-identical to `wsj/audio/en/scene_01.wav` |
| `assets/audio/narration_EN/scene_02.wav` | 1.0 MB | `0fe77c77a770770f` | Original — byte-identical to `wsj/audio/en/scene_02.wav` |
| `assets/audio/narration_EN/scene_03.wav` | 1.1 MB | `8d332606b38a27d9` | Original — byte-identical to `wsj/audio/en/scene_03.wav` |
| `assets/audio/narration_EN/scene_04.wav` | 977.7 KB | `8d6612d158fad38c` | Original — byte-identical to `wsj/audio/en/scene_04.wav` |
| `assets/audio/narration_EN/scene_05.wav` | 366.2 KB | `419c228e75b6a38d` | Original — byte-identical to `wsj/audio/en/scene_05.wav` |
| `assets/audio/narration_EN/scene_06.wav` | 713.9 KB | `0b99d6f22b69f4d2` | Original — byte-identical to `wsj/audio/en/scene_06.wav` |
| `assets/audio/narration_EN/scene_07.wav` | 779.8 KB | `dc03cc2cd0867eca` | Original — byte-identical to `wsj/audio/en/scene_07.wav` |
| `assets/audio/narration_EN/scene_08.wav` | 516.1 KB | `51cc6a1ff8d6d0da` | Original — byte-identical to `wsj/audio/en/scene_08.wav` |
| `assets/audio/narration_EN/scene_09.wav` | 543.9 KB | `4324fafdd3ba2bd8` | Original — byte-identical to `wsj/audio/en/scene_09.wav` |
| `assets/audio/narration_EN/scene_10.wav` | 661.3 KB | `766b861adb53b70e` | Original — byte-identical to `wsj/audio/en/scene_10.wav` |
| `assets/audio/narration_EN/scene_11.wav` | 306.9 KB | `993e88a0da642e1d` | Original — byte-identical to `wsj/audio/en/scene_11.wav` |
| `assets/audio/narration_EN/scene_12.wav` | 329.6 KB | `a2d8f8dee51fb5ad` | Original — byte-identical to `wsj/audio/en/scene_12.wav` |
| `assets/diagrams/washeej_pipeline.png` | 140.6 KB | `9c47fe4561da80d6` | Recreated 16 Nov from the chat diagram |
| `assets/diagrams/washeej_pipeline.svg` | 5.1 KB | `8c6a050d56aaa067` | Recreated 16 Nov from the chat diagram |
| `assets/logos/NO_LOGO_EXISTS.md` | 728 B | `45a87cc1e1f41ffb` | Note: no logo exists |
| `assets/presentations/WASHEEJ_Explainer_AR.pdf` | 202.4 KB | `9c0e4a7a455a4043` | Original — byte-identical to `wsj/out/WASHEEJ_Explainer_AR.pdf` |
| `assets/presentations/WASHEEJ_Explainer_AR.pptx` | 107.7 KB | `dcd3280027bcdd21` | Original — byte-identical to `wsj/out/WASHEEJ_Explainer_AR.pptx` |
| `assets/presentations/WASHEEJ_Explainer_AR_slide_text.md` | 24.7 KB | `f9d57fad254085b0` | Text extracted from the deck 16 Nov |
| `assets/presentations/WASHEEJ_Explainer_EN.pdf` | 207.0 KB | `d4cb2bdc83b8813e` | Original — byte-identical to `wsj/out/WASHEEJ_Explainer_EN.pdf` |
| `assets/presentations/WASHEEJ_Explainer_EN.pptx` | 101.7 KB | `72728f9f581fb8c4` | Original — byte-identical to `wsj/out/WASHEEJ_Explainer_EN.pptx` |
| `assets/presentations/WASHEEJ_Explainer_EN_slide_text.md` | 17.3 KB | `c5ffa3d65a5d8955` | Text extracted from the deck 16 Nov |
| `assets/reference_screenshots/agentx_stc_bank_challenge_panel_2026-11-16.png` | 420.8 KB | `53b2c95f24c78110` | Captured 16 Nov from agentx.sa |
| `assets/slide_renders/AR/scene-01.png` | 134.3 KB | `a77181f0988e0890` | Original — byte-identical to `wsj/out/scenes_AR/scene-01.png` |
| `assets/slide_renders/AR/scene-02.png` | 240.0 KB | `b351ff553b516904` | Original — byte-identical to `wsj/out/scenes_AR/scene-02.png` |
| `assets/slide_renders/AR/scene-03.png` | 228.6 KB | `a7da454b37d0f5b9` | Original — byte-identical to `wsj/out/scenes_AR/scene-03.png` |
| `assets/slide_renders/AR/scene-04.png` | 145.8 KB | `c286761afa66dfd0` | Original — byte-identical to `wsj/out/scenes_AR/scene-04.png` |
| `assets/slide_renders/AR/scene-05.png` | 167.3 KB | `611d386b75b92810` | Original — byte-identical to `wsj/out/scenes_AR/scene-05.png` |
| `assets/slide_renders/AR/scene-06.png` | 209.4 KB | `a357ea34bc6bd76d` | Original — byte-identical to `wsj/out/scenes_AR/scene-06.png` |
| `assets/slide_renders/AR/scene-07.png` | 188.2 KB | `4709e16f1bcb4aef` | Original — byte-identical to `wsj/out/scenes_AR/scene-07.png` |
| `assets/slide_renders/AR/scene-08.png` | 156.6 KB | `24b929508ea5ae12` | Original — byte-identical to `wsj/out/scenes_AR/scene-08.png` |
| `assets/slide_renders/AR/scene-09.png` | 155.0 KB | `2ab8e2547a91a030` | Original — byte-identical to `wsj/out/scenes_AR/scene-09.png` |
| `assets/slide_renders/AR/scene-10.png` | 192.2 KB | `2ca8fbf62d748697` | Original — byte-identical to `wsj/out/scenes_AR/scene-10.png` |
| `assets/slide_renders/AR/scene-11.png` | 136.5 KB | `0beacc65c63165a0` | Original — byte-identical to `wsj/out/scenes_AR/scene-11.png` |
| `assets/slide_renders/AR/scene-12.png` | 137.8 KB | `a041f68be6263eac` | Original — byte-identical to `wsj/out/scenes_AR/scene-12.png` |
| `assets/slide_renders/EN/scene-01.png` | 144.4 KB | `494eddfa6fff5c52` | Original — byte-identical to `wsj/out/scenes_EN/scene-01.png` |
| `assets/slide_renders/EN/scene-02.png` | 266.8 KB | `06060e2189803e21` | Original — byte-identical to `wsj/out/scenes_EN/scene-02.png` |
| `assets/slide_renders/EN/scene-03.png` | 243.7 KB | `316cc93e065afa75` | Original — byte-identical to `wsj/out/scenes_EN/scene-03.png` |
| `assets/slide_renders/EN/scene-04.png` | 169.4 KB | `8f39169d8dbb4642` | Original — byte-identical to `wsj/out/scenes_EN/scene-04.png` |
| `assets/slide_renders/EN/scene-05.png` | 180.5 KB | `a6b2c3bfaf2b54d8` | Original — byte-identical to `wsj/out/scenes_EN/scene-05.png` |
| `assets/slide_renders/EN/scene-06.png` | 230.0 KB | `87def716279a928f` | Original — byte-identical to `wsj/out/scenes_EN/scene-06.png` |
| `assets/slide_renders/EN/scene-07.png` | 210.4 KB | `e816d57f78eb0487` | Original — byte-identical to `wsj/out/scenes_EN/scene-07.png` |
| `assets/slide_renders/EN/scene-08.png` | 177.5 KB | `04c0a093f310338f` | Original — byte-identical to `wsj/out/scenes_EN/scene-08.png` |
| `assets/slide_renders/EN/scene-09.png` | 178.8 KB | `83872cf2fe6090fa` | Original — byte-identical to `wsj/out/scenes_EN/scene-09.png` |
| `assets/slide_renders/EN/scene-10.png` | 203.9 KB | `6dac4f206d08a169` | Original — byte-identical to `wsj/out/scenes_EN/scene-10.png` |
| `assets/slide_renders/EN/scene-11.png` | 151.8 KB | `ed028ce8428f198e` | Original — byte-identical to `wsj/out/scenes_EN/scene-11.png` |
| `assets/slide_renders/EN/scene-12.png` | 138.6 KB | `bbca1e67cccc77fd` | Original — byte-identical to `wsj/out/scenes_EN/scene-12.png` |
| `assets/subtitles/subtitles_AR.srt` | 5.3 KB | `b1975ddf2a48d3a3` | Original — byte-identical to `wsj/work_ar/subs.srt` |
| `assets/subtitles/subtitles_EN.srt` | 3.9 KB | `744b0f37d54bb8a5` | Original — byte-identical to `wsj/work_en/subs.srt` |
| `assets/videos/WASHEEJ_Explainer_Video_AR.mp4` | 36.3 MB | `5134934252c6523e` | Original — byte-identical to `wsj/out/WASHEEJ_Explainer_Video_AR.mp4` |
| `assets/videos/WASHEEJ_Explainer_Video_EN.mp4` | 37.6 MB | `c9a71514aee3681c` | Original — byte-identical to `wsj/out/WASHEEJ_Explainer_Video_EN.mp4` |
| `code/analysis/hijri_test.py` | 4.5 KB | `b1d9f920c079556a` | Original — byte-identical to `audit/scripts/hijri_test.py` |
| `code/analysis/hijri_test2.py` | 2.8 KB | `67f9b4583073b51b` | Original — byte-identical to `audit/scripts/hijri_test2.py` |
| `code/analysis/run_sector_hijri.py` | 808 B | `4914b8f7ec5ef06a` | Written 17 Nov |
| `code/external/berka_panel.py` | 6.0 KB | `f370b58eb78b353e` | Written 17 Nov |
| `code/external/retail_panel.py` | 3.9 KB | `0f3ec05622563c70` | Written 17 Nov |
| `code/presentation/build.js` | 24.3 KB | `44e8be9bff577364` | Original — byte-identical to `cri/build/build.js` |
| `code/presentation/post_ar.py` | 1.2 KB | `8ab7a99f2a17ab45` | Original — byte-identical to `cri/build/post_ar.py` |
| `code/presentation/storyboard.js` | 6.9 KB | `180ef730599661aa` | Original — byte-identical to `cri/build/storyboard.js` |
| `code/presentation/strings.js` | 37.6 KB | `47e795c24dc3059f` | Original — byte-identical to `cri/build/strings.js` |
| `code/presentation/timings_ar.json` | 180 B | `cbad6b8c524ac848` | Original — byte-identical to `cri/build/timings_ar.json` |
| `code/presentation/timings_en.json` | 180 B | `c6a5779beacb7307` | Original — byte-identical to `cri/build/timings_en.json` |
| `code/presentation_fonts/conv.py` | 872 B | `663321862462c569` | Original — byte-identical to `cri/fonts_pkg/conv.py` |
| `code/presentation_fonts/package-lock.json` | 719 B | `5fc5ec47f1a9087b` | Original — byte-identical to `cri/fonts_pkg/package-lock.json` |
| `code/presentation_fonts/package.json` | 297 B | `565c6f716980e652` | Original — byte-identical to `cri/fonts_pkg/package.json` |
| `code/synthetic_series/export_illustrative_series.js` | 1.3 KB | `01827c418bd1cd5d` | Original — byte-identical to `WASHEEJ_DATA_PACK/code/synthetic_series/export_illustrative_series.js` |
| `code/video/audio_beds.py` | 3.9 KB | `bbb45ce6ae8c9f90` | Original — byte-identical to `wsj/scripts/audio_beds.py` |
| `code/video/produce.py` | 4.0 KB | `2629d00855b401d1` | Original — byte-identical to `wsj/scripts/produce.py` |
| `code/video/tts_all.py` | 3.0 KB | `0cbc7a4bb56b1d3b` | Original — byte-identical to `wsj/scripts/tts_all.py` |
| `code/video/tts_test.py` | 2.0 KB | `6716d5d5e1a82986` | Original — byte-identical to `wsj/scripts/tts_test.py` |
| `data/external/berka_pkdd99/original/account.asc` | 147.3 KB | `215f4bfcb2520ab8` | Mirror copy (byte-identical to the GitHub mirror named in `DATA_SOURCES.md`; row counts match the official source) |
| `data/external/berka_pkdd99/original/card.asc` | 30.0 KB | `a4531f8d48f21ed5` | Mirror copy (byte-identical to the GitHub mirror named in `DATA_SOURCES.md`; row counts match the official source) |
| `data/external/berka_pkdd99/original/client.asc` | 87.4 KB | `2b2f5253f21418c4` | Mirror copy (byte-identical to the GitHub mirror named in `DATA_SOURCES.md`; row counts match the official source) |
| `data/external/berka_pkdd99/original/disp.asc` | 121.4 KB | `77e08c0988473998` | Mirror copy (byte-identical to the GitHub mirror named in `DATA_SOURCES.md`; row counts match the official source) |
| `data/external/berka_pkdd99/original/district.asc` | 6.3 KB | `d5422aa7326fde86` | Mirror copy (byte-identical to the GitHub mirror named in `DATA_SOURCES.md`; row counts match the official source) |
| `data/external/berka_pkdd99/original/loan.asc` | 25.7 KB | `0cf9fbe7ec2ebb7a` | Mirror copy (byte-identical to the GitHub mirror named in `DATA_SOURCES.md`; row counts match the official source) |
| `data/external/berka_pkdd99/original/order.asc` | 261.1 KB | `c1d909d5d8a56ce6` | Mirror copy (byte-identical to the GitHub mirror named in `DATA_SOURCES.md`; row counts match the official source) |
| `data/external/berka_pkdd99/original/trans.asc` | 65.2 MB | `111c70dc6626411d` | Mirror copy (byte-identical to the GitHub mirror named in `DATA_SOURCES.md`; row counts match the official source) |
| `data/external/berka_pkdd99/processed/berka_account_month_panel.csv` | 12.4 MB | `ee67ff1784d022dd` | Derived 17 Nov from the Berka originals by `code/external/berka_panel.py` |
| `data/external/berka_pkdd99/processed/berka_account_profile.csv` | 252.9 KB | `a130a526c65561c9` | Derived 17 Nov from the Berka originals by `code/external/berka_panel.py` |
| `data/external/uci_online_retail_ii/original/online_retail_II_raw_data.xlsx` | 43.5 MB | `498a352eb575bf81` | Mirror copy (byte-identical to the GitHub mirror named in `DATA_SOURCES.md`; row counts match the official source) |
| `data/external/uci_online_retail_ii/processed/retail_customer_month_panel.csv` | 1.3 MB | `2d750645c49868df` | Derived 17 Nov from the UCI workbook by `code/external/retail_panel.py` |
| `data/original/pos_selected_sectors_weekly.csv` | 12.9 KB | `4cce24c6d085e228` | Pulled 17 Nov from the KAPSARC API in a browser and transcribed; each sector sum verified against the API |
| `data/original/pos_total_value_weekly.csv` | 5.2 KB | `adf621ea16320762` | Original — byte-identical to `audit/data_kapsarc/pos_total_value_weekly.csv` |
| `data/processed/analysis_results/berka_checks_output.txt` | 1.1 KB | `a75589d67338cf73` | Output 17 Nov |
| `data/processed/analysis_results/hijri_test2_output.txt` | 1.3 KB | `28e4c32583502669` | Original — byte-identical to `WASHEEJ_DATA_PACK/data/processed/analysis_results/hijri_test2_output.txt` |
| `data/processed/analysis_results/hijri_test_output.txt` | 1.8 KB | `4b9f01c589a04ba0` | Original — byte-identical to `WASHEEJ_DATA_PACK/data/processed/analysis_results/hijri_test_output.txt` |
| `data/processed/analysis_results/retail_checks_output.txt` | 1000 B | `755e5f675a58f7d6` | Output 17 Nov |
| `data/processed/analysis_results/sector_hijri_test_output.txt` | 7.5 KB | `c8cec55e48f70490` | Output 17 Nov of `run_sector_hijri.py` |
| `data/processed/derived_from_real/pos_chart.json` | 3.1 KB | `4c09666be8e510ef` | Original — byte-identical to `cri/build/pos_chart.json` |
| `data/processed/synthetic_illustrative/illustrative_client_scenarios.json` | 1.7 KB | `54225e3050a6a1be` | Original — byte-identical to `WASHEEJ_DATA_PACK/data/processed/synthetic_illustrative/illustrative_client_scenarios.json` |
| `docs/data_assessments/FOREIGN_DATA_USEFULNESS.md` | 6.9 KB | `ce95c34ba6847ffa` | Written 17 Nov |
| `docs/data_assessments/SECTOR_DATA_USEFULNESS.md` | 4.1 KB | `fd13979c86b86a74` | Written 17 Nov |
| `docs/project_record/00_Decision_Log.md` | 5.0 KB | `12f90957b6b0d890` | Verbatim copy of the claude.ai Project doc (transcribed 16 Nov) |
| `docs/project_record/01_Competition_Intelligence_Stage0-1.md` | 17.1 KB | `9ad6b68ce0981b62` | Verbatim copy of the claude.ai Project doc (transcribed 16 Nov) |
| `docs/project_record/02_Opportunity_Scoring_and_RedTeam.md` | 8.6 KB | `7d51831411df23fb` | Verbatim copy of the claude.ai Project doc (transcribed 16 Nov) |
| `docs/project_record/03_Finalist_Deep_Dive_and_Risk_to_Requirements.md` | 16.4 KB | `2c8d005ef5dbd87c` | Verbatim copy of the claude.ai Project doc (transcribed 16 Nov) |
| `docs/project_record/04_STC_Bank_Data_Feasibility_Audit.md` | 16.5 KB | `b77ab14071b268a6` | Verbatim copy of the claude.ai Project doc (transcribed 16 Nov) |
| `docs/project_record/05_Handover_to_Claude_Code.md` | 51.8 KB | `c606e3f690b15b24` | Verbatim copy of the claude.ai Project doc (transcribed 16 Nov) |
| `prompts/DRAFT_investigation_agent_system_prompt.md` | 3.0 KB | `e1d6c55a6c0a784f` | **New draft** (not an existing prompt) |
| `prompts/README.md` | 1.3 KB | `8876801d97ac68e2` | Index written 16 Nov |
| `prompts/narration/elevenlabs_tts_prompt_AR.txt` | 4.3 KB | `fe31156597a08621` | Original — byte-identical to `wsj/el/prompt_ar.txt` |
| `prompts/narration/elevenlabs_tts_prompt_EN.txt` | 2.8 KB | `9ddce435d6fff28a` | Original — byte-identical to `wsj/el/prompt_en.txt` |
| `prompts/narration/narration_scripts_EN_AR.json` | 6.8 KB | `a03c1d136aac1a6c` | Original — byte-identical to `wsj/notes.json` |
| `prompts/project_master_instructions.md` | 33.0 KB | `d056aecd30ec1eac` | Verbatim copy of the Project instructions (transcribed 16 Nov) |
| `prompts/user_briefs/brief_presentation_and_video_CRI_era.txt` | 10.3 KB | `e376abfe348ff41a` | Original — byte-identical to `upload:2bf46416-attachment.txt` |
| `prompts/user_briefs/brief_stc_bank_data_feasibility_audit.txt` | 14.3 KB | `106784ce000f106f` | Original — byte-identical to `upload:a625ca23-attachment.txt` |
