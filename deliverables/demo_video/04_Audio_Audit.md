# WASHEEJ demo videos: audio audit and soundtrack rebuild

Tools: earshot 1.0.0 (`earshot timeline --detail high`, `measure`), real-sound's method and QA ideas, ffmpeg `ebur128` and pyloudnorm as independent loudness meters. Raw earshot output: `audio_review/before/` and `audio_review/after/`. Picture and narration are unchanged (see "Preserved"). Arabic and English were analysed separately; their timings differ (115.1 s and 107.9 s) and every cue time below is per language.

## 1. Diagnosis of the previous versions

### Arabic (115.1 s)
| Time | Finding | Why it matters |
|---|---|---|
| 0:00.00 to 0:00.74 | Silent lead-in, then the first word enters at -2.7 dBFS peak with no music under it (the bed faded in over 3 s). | Abrupt entry. |
| 1:43.95 to 1:50.05 (loudest 1:46.0 to 1:49.0, momentary -9.7 LUFS at 1:46.2) | Earshot: "sub bass drop" +27 dB at 1:46.02, section tagged "trap beat". This is the closing 55 Hz stinger, 6.6 LU above the integrated level. | The loudest moment of the film was a bass thud, louder than any narration. Wrong tone for a fintech close. |
| whole film | Earshot hears the bed as "sine wave", "singing bowl", "chirp tone", "pink noise". Bed sat 13.5 dB under the voice during speech and 8.7 dB in pauses; bells were random scale notes. | A drone with stray bells: barely musical, occasionally clashing, easy to hear as a "weird sound". |
| whole film | 513 events (4.5 per second); about 40 click, tick, hit effects, two of them at 0 dBFS peak. In the product scene they fired on sentence starts, not on the callouts. | Sounds with no visual cause. |
| picture cuts | 0 of 5 cuts land on an accent within a frame (chance 6%). | Audio and picture not connected. |
| voice level | Speech RMS -21.5 dBFS (English: -19.2 dBFS); clips not level-matched. | Different loudness per language and per sentence. |

### English (107.9 s)
| Time | Finding | Why it matters |
|---|---|---|
| 0:00.00 to 0:00.75 | Same abrupt entry as Arabic. | |
| 1:32.4 to 1:41.5 (momentary -10.9 LUFS at 1:32.4; loudest 1:38.5 to 1:41.5, -14.0 LUFS) | Closing hit 0.4 s into the end scene, then a 55 Hz tail. | Same loud, heavy close. |
| 1:14.75 to 1:19.90 | 5.2 s with no narration at -21 LUFS (end of the product scene and start of the agent scene). | Longest dead stretch; the film sags. |
| 0:12.5, 0:43.0 to 0:43.5, 1:15.5 to 1:16.5, 1:37.0 to 1:37.5 | Short-term loudness dips to -21 to -23.5 LUFS against about -14 to -16 in speech (up to 9 LU). | Pumping between sentences. |
| 0:00 to 0:04.3 and 1:42.6 to 1:47.9 | Sections tagged "tech house music?" and "lo-fi hip hop beat?" (bass-heavy bed, closing tail). | Wrong genre for the product. |
| whole film | 536 events (5.0 per second), 42 tagged UI. 0 of 4 cuts on an accent. | Same as Arabic. |

## 2. What changed (soundtrack only; built by `tools/build_mix.py`)
- **Narration:** the same clips, each matched to the same speech level (-20 dBFS RMS, limited to -6 to +9 dB of gain), so both languages and every sentence sit at one level.
- **Music:** a new bed in the key of F, C, G, Am that resolves on Am as the wordmark closes: felt-piano notes (earshot, learned from public-domain recordings) on chord tones only, over a quiet filtered pad. No random notes, no drums, no drone.
- **Dynamic level:** the bed sits 17 dB under the voice during speech and lifts to 7 dB under it in pauses longer than 0.35 s, with a 0.25 s attack and 0.6 s release. It fades in over 1.2 s (so the first word has a bed under it) and out over the last 3.5 s.
- **Effects, each with a purpose and placed on its visual moment (+0.1 s):**
  - soft sub drop when the four signals open into a pattern (scene 1);
  - a quiet glass tap as each of the four figures lands (scene 2);
  - a short air whoosh into the reveal, then a sub drop as the wordmark arrives (scene 3);
  - harp notes as DETECT, INVESTIGATE, ACT appear, a softer piano note for Human review (scene 3);
  - a glass tap when each highlight appears over the real screens (7 per video, scene 4);
  - six ascending harp notes as the "today" stages appear, two lower piano notes for the roadmap items, which stay softer to read as planned (scene 5).
- **Removed:** every click and tick tied to sentence starts, all random bells, the 55 Hz closing tone.
- **Ending:** the last chord is a rolled Am on felt piano, the bed fades out over 3.5 s into silence. No stinger.
- **Master:** two-pass loudnorm to -16 LUFS integrated, true peak -1.5 dB, muxed onto the original picture.

## 3. Measurements (before then after)
| | Arabic before | Arabic after | English before | English after |
|---|---|---|---|---|
| Integrated (ffmpeg ebur128) | -16.3 LUFS | -16.5 LUFS | -16.5 LUFS | -16.6 LUFS |
| Integrated (pyloudnorm, Arabic) | -16.35 | -16.51 | | |
| True peak | -1.5 dBTP | -1.4 dBTP | -1.5 | -1.5 |
| Loudness range | 3.2 LU | 3.6 LU | 4.9 LU | 3.9 LU |
| Speech RMS | -21.5 dBFS | -20 (matched) | -19.2 dBFS | -20 (matched) |
| Music under speech | 13.5 dB | 17 dB | 15.7 dB | 17 dB |
| Loudest short-term | -13.2 LUFS at 1:46 (the stinger) | -11.8 LUFS at 1:01, speech | -14.0 at 1:38.5 (the stinger) | -11.8 at 0:19, speech |
| Short-term dips below -21 LUFS (outside lead and tail) | none | 2 readings (1:25.0 to 1:25.5, -21.5 and -21.8, a scene gap) | 8 readings (-21.2 to -23.5) | 1 reading (0:12.5, -21.3) |
| Effects | about 40 | 26 | about 40 | 26 |
| Effect cues within 100 ms of the planned time (earshot) | n/a | 26 of 26 | n/a | 25 of 26 |

Earshot `sync` on the effect cue list: Arabic 69% within 40 ms, English 77% within 40 ms (chance about 38%). The planned cue times are sample-exact by construction; earshot's offsets of 50 to 140 ms on a few cues come from effects sitting under speech, which it cannot always resolve.

## 4. Remaining issues and limits
- **I cannot hear the result.** Earshot's measurements cannot establish that the mix sounds natural or premium. Please listen once; send me timestamps for anything off.
- **Meter disagreement:** earshot reports the new mixes at about -13.5 LUFS integrated, while ffmpeg ebur128 and pyloudnorm both read -16.5. The previous versions agreed across all three. I treated the two standard meters as correct and do not know why earshot differs.
- **Speech peaks:** the loudest momentary reading is now about 8 LU above integrated (-8.5 LUFS at 1:01.7 Arabic, 0:14.3 English). That is narration, no longer an effect. I did not compress the voice, to keep the narration as it was.
- **Pauses:** earshot still flags 0.3 to 0.9 s dips between scenes (for example Arabic 0:52.5 to 0:53.4). They are the gaps between sentences; the picture timing was not changed.
- **Music is still code-assembled:** the notes come from earshot's recordings-based catalogue, but the arrangement and pad are generated, not a composed, licensed track. Earshot's classifiers label it "funk" or "electric piano"; these tags are hints, not truth. real-sound's route (real licensed music and effects) would need downloads from Freesound, Mixkit or similar; I did not do that without your approval per file.
- **One cue not detected:** the soft roadmap piano at 1:33.0 (English) is masked by speech; it is placed but earshot cannot confirm it.

## 5. Preserved
- Picture: the video stream of each final is copied bit for bit from the previous version (MD5 of the video streams identical, Arabic 611b7975..., English 4f7725e0...). Same duration (115.1 s and 107.9 s).
- Narration: the same clips and wording, same start times, same subtitles. Only their level was matched.

## 6. Files
`WASHEEJ_Arabic_Final.mp4`, `WASHEEJ_English_Final.mp4`, `tools/build_mix.py` (rebuild: `python tools/build_mix.py ar|en` with the earshot venv), `audio_review/parts/` (earshot-rendered notes and effects), `audio_review/after/cues_*.json` (effect times), `audio_review/before/` (previous videos and analyses).
