"""Voice samples for the narration decision (option A: edge-tts online neural voices; option B: Piper offline).
Text is the public script only (no customer data). Output: deliverables/demo_video/samples/*.
usage: python make_voice_samples.py a|b"""
import asyncio
import sys
import wave
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "samples"
OUT.mkdir(exist_ok=True)

AR1 = "العلاقة البنكية لا تنتهي فجأة. تبدأ بإشارات صغيرة: رواتب تتراجع، وتحويلات تتغيّر، واستخدام للمنتجات يقل. وإذا لم تُفهم في وقتها، قد تتحول إلى خسارة علاقة كاملة."
AR3 = "وَشِيج. نفهم العلاقة قبل أن تتراجع. يرصد التغيّر، ويحقق في أسبابه، ويقترح الخطوة المناسبة، والقرار لمدير العلاقة."
EN1 = "Corporate banking relationships rarely vanish overnight. They weaken through small signals: payroll slipping, money moving, products used less. Left unexplored, they become a lost relationship."
EN3 = "Meet WASHEEJ. Understand the relationship before it weakens. It detects the change, investigates why, and recommends the next step. The relationship manager decides."

# Piper's Arabic voice needs vowel marks to read well, so the Piper text is diacritised by hand.
AR1_D = "الْعَلَاقَةُ الْبَنْكِيَّةُ لَا تَنْتَهِي فَجْأَةً. تَبْدَأُ بِإِشَارَاتٍ صَغِيرَةٍ: رَوَاتِبُ تَتَرَاجَعُ، وَتَحْوِيلَاتٌ تَتَغَيَّرُ، وَاسْتِخْدَامٌ لِلْمُنْتَجَاتِ يَقِلُّ. وَإِذَا لَمْ تُفْهَمْ فِي وَقْتِهَا، قَدْ تَتَحَوَّلُ إِلَى خَسَارَةِ عَلَاقَةٍ كَامِلَةٍ."
AR3_D = "وَشِيج. نَفْهَمُ الْعَلَاقَةَ قَبْلَ أَنْ تَتَرَاجَعَ. يَرْصُدُ التَّغَيُّرَ، وَيُحَقِّقُ فِي أَسْبَابِهِ، وَيَقْتَرِحُ الْخُطْوَةَ الْمُنَاسِبَةَ، وَالْقَرَارُ لِمُدِيرِ الْعَلَاقَةِ."


async def edge():
    import edge_tts
    jobs = [("A_ar_Hamed_hook", "ar-SA-HamedNeural", AR1), ("A_ar_Hamed_brand", "ar-SA-HamedNeural", AR3),
            ("A_ar_Zariyah_hook", "ar-SA-ZariyahNeural", AR1), ("A_ar_Zariyah_brand", "ar-SA-ZariyahNeural", AR3),
            ("A_en_Andrew_hook", "en-US-AndrewNeural", EN1), ("A_en_Andrew_brand", "en-US-AndrewNeural", EN3),
            ("A_en_Guy_hook", "en-US-GuyNeural", EN1)]
    for name, voice, text in jobs:
        await edge_tts.Communicate(text, voice, rate="-4%").save(str(OUT / f"{name}.mp3"))
        print("saved", name)


def piper():
    from piper import PiperVoice
    models = Path(sys.argv[2]) if len(sys.argv) > 2 else OUT.parent / "tools" / "piper_models"
    jobs = [("B_ar_kareem_hook", "ar_JO-kareem-medium", AR1_D), ("B_ar_kareem_brand", "ar_JO-kareem-medium", AR3_D),
            ("B_en_ryan_hook", "en_US-ryan-high", EN1), ("B_en_ryan_brand", "en_US-ryan-high", EN3)]
    for name, model, text in jobs:
        v = PiperVoice.load(str(models / f"{model}.onnx"), config_path=str(models / f"{model}.onnx.json"))
        with wave.open(str(OUT / f"{name}.wav"), "wb") as w:
            v.synthesize_wav(text, w)
        print("saved", name)


if __name__ == "__main__":
    asyncio.run(edge()) if sys.argv[1] == "a" else piper()
