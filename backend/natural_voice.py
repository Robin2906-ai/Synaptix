"""Read briefings aloud with a natural voice that runs on this computer. No AI calls, no cost.

The voice is Kokoro-82M (Apache 2.0). If it is not installed, the browser's own voice is used.
"""
import io
import os
import re
import threading
import wave
from collections import OrderedDict

REPOSITORY = "onnx-community/Kokoro-82M-v1.0-ONNX"
REVISION = "1939ad2a8e416c0acfeecc08a694d14ef25f2231"
MODEL_FILE = "onnx/model.onnx"
VOICE = "af_heart"
RATE = 24_000
MAX_CHARS = 600
MAX_PHONEMES = 500
# Silence after a part, so sentences and paragraphs do not run into each other.
SENTENCE_PAUSE = 0.32
PARAGRAPH_PAUSE = 0.7

# From espeak's phonemes to those the voice was trained on (the mapping of the misaki project, Apache 2.0).
PHONEMES = sorted({
    "ʔˌn\u0329": "tn", "ʔn\u0329": "tn", "ʔn": "tn", "ʔ": "t", "a^ɪ": "I", "a^ʊ": "W", "d^ʒ": "ʤ", "e^ɪ": "A",
    "e": "A", "t^ʃ": "ʧ", "ɔ^ɪ": "Y", "ə^l": "ᵊl", "ʲo": "jo", "ʲə": "jə", "ʲ": "", "ɚ": "əɹ", "r": "ɹ", "x": "k",
    "ç": "k", "ɐ": "ə", "ɬ": "l", "\u0303": "", "o^ʊ": "O",
}.items(), key=lambda pair: -len(pair[0]))

UNITS = {"GHz": "gigahertz", "MHz": "megahertz", "kHz": "kilohertz", "Hz": "hertz", "TB/s": "terabytes per second",
         "GB/s": "gigabytes per second", "MB/s": "megabytes per second", "Gbps": "gigabits per second",
         "Mbps": "megabits per second", "TB": "terabytes", "GB": "gigabytes", "MB": "megabytes", "KB": "kilobytes",
         "kWh": "kilowatt hours", "MWh": "megawatt hours", "GWh": "gigawatt hours", "kW": "kilowatts", "MW": "megawatts",
         "GW": "gigawatts", "km/h": "kilometers per hour", "mph": "miles per hour", "km": "kilometers", "kg": "kilograms",
         "mm": "millimeters", "cm": "centimeters", "nm": "nanometers", "mAh": "milliamp hours", "ms": "milliseconds"}
SCALES = {"k": "thousand", "K": "thousand", "m": "million", "M": "million", "mn": "million", "B": "billion", "b": "billion",
          "bn": "billion", "T": "trillion", "tn": "trillion"}
MONEY = {"$": "dollars", "€": "euros", "£": "pounds", "₹": "rupees", "¥": "yen"}
# Said as a word although written in capitals, or the other way round.
SAID = {"NASA": "Nasa", "NATO": "Nato", "CUDA": "Cooda", "RAG": "rag", "SaaS": "sass", "iOS": "eye O S", "macOS": "mac O S",
        "iPadOS": "eye pad O S", "GitHub": "Git Hub", "OpenAI": "Open A I", "xAI": "X A I", "DeepSeek": "Deep Seek",
        "NVIDIA": "Nvidia", "SpaceXAI": "Space X A I", "AWS": "A W S", "vs": "versus", "vs.": "versus", "e.g.": "for example",
        "i.e.": "that is", "etc.": "and so on", "CEO": "C E O", "Calif.": "California", "Inc.": "Inc"}


def spoken_text(text):
    """Write out what a reader would say: prices, units, versions and names."""
    text = re.sub(r"https?://\S+", "", text).replace("’", "'").replace("“", '"').replace("”", '"')
    text = re.sub(r"\[[^\]]*\]\([^)]*\)|\*\*|`|\[Article \d+\]", "", text)
    text = re.sub(r"[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F]", " ", text).replace("|", ", ")
    text = text.replace("&", " and ").replace("\u2011", "-").replace("\u00a0", " ")
    text = re.sub(r"\s+[–—-]\s+|—", ", ", text)

    def money(match):
        sign, amount, scale = match[1], match[2].replace(",", ""), match[3]
        if scale:
            # "a 5 billion dollar deal", but "raised 5 billion dollars".
            one = re.search(r"\b(?:an?|the|its|this)\s+$", match.string[:match.start()], re.I) and sign in "$€£₹"
            return f"{amount} {SCALES.get(scale, scale)} {MONEY[sign][:-1] if one else MONEY[sign]}"
        whole, _, cents = amount.partition(".")
        if sign == "$" and len(cents) == 2 and cents != "00":
            return f"{whole} dollars and {int(cents)} cents"
        return f"{whole if not cents or cents == '00' else amount} {MONEY[sign][:-1] if whole == '1' and not cents and sign in '$€£₹' else MONEY[sign]}"
    text = re.sub(r"(?:US|A|C)?([$€£₹¥])\s?(\d[\d,]*(?:\.\d+)?)(?:\s?(bn|tn|mn|[kKmMbBT]|thousand|million|billion|trillion))?\b(?!-)", money, text)
    text = re.sub(r"(?<=\d)\s?(" + "|".join(sorted(map(re.escape, UNITS), key=len, reverse=True)) + r")\b", lambda m: " " + UNITS[m[1]], text)
    text = re.sub(r"\b(\d+(?:\.\d+)?)(bn|tn|mn|[kKMBT])\b", lambda m: f"{m[1]} {SCALES[m[2]]}", text)
    text = re.sub(r"(?<=\d)\s?[–-]\s?(?=\d)", " to ", text)
    text = re.sub(r"(?<=\d)x\b", " times", text)
    text = text.replace("%", " percent").replace("24/7", "twenty four seven")
    text = re.sub(r"(?<=[A-Za-z])-(?=\d)", " ", text)
    text = re.sub(r"(?<![\w.])(" + "|".join(sorted(map(re.escape, SAID), key=len, reverse=True)) + r")(?![\w])", lambda m: SAID[m[1]], text)
    return re.sub(r"\s+([,.;:!?])", r"\1", " ".join(text.split()))


class Voice:
    """Loads once. One sentence is spoken at a time, so the computer stays responsive."""

    def __init__(self):
        import json

        import espeakng_loader
        import numpy
        import onnxruntime
        from huggingface_hub import hf_hub_download
        from phonemizer.backend import EspeakBackend
        from phonemizer.backend.espeak.wrapper import EspeakWrapper

        def file(name):
            try:
                return hf_hub_download(REPOSITORY, name, revision=REVISION, local_files_only=True)
            except Exception:
                return hf_hub_download(REPOSITORY, name, revision=REVISION)
        EspeakWrapper.set_library(espeakng_loader.get_library_path())
        EspeakWrapper.set_data_path(espeakng_loader.get_data_path())
        self.words = EspeakBackend("en-us", preserve_punctuation=True, with_stress=True, tie="^")
        with open(file("tokenizer.json"), encoding="utf-8") as source:
            self.vocabulary = json.load(source)["model"]["vocab"]
        self.style = numpy.fromfile(file(f"voices/{VOICE}.bin"), dtype=numpy.float32).reshape(-1, 1, 256)
        options = onnxruntime.SessionOptions()
        options.intra_op_num_threads = max(1, min(4, (os.cpu_count() or 2) // 2))
        self.session = onnxruntime.InferenceSession(file(MODEL_FILE), options, providers=["CPUExecutionProvider"])
        self.numpy = numpy

    def phonemes(self, text):
        sounds = self.words.phonemize([text])[0].strip()
        for old, new in PHONEMES:
            sounds = sounds.replace(old, new)
        sounds = re.sub(r"(\S)\u0329", r"ᵊ\1", sounds).replace("\u0329", "")
        sounds = sounds.replace("ɜːɹ", "ɜɹ").replace("ɜː", "ɜɹ").replace("ɪə", "iə").replace("ː", "").replace("^", "").replace("o", "ɔ")
        return "".join(sound for sound in sounds if sound in self.vocabulary)

    def samples(self, text, speed=1.0):
        tokens = [self.vocabulary[sound] for sound in self.phonemes(text)][:MAX_PHONEMES]
        if not tokens:
            return self.numpy.zeros(0, dtype=self.numpy.float32)
        inputs = {"input_ids": self.numpy.array([[0, *tokens, 0]], dtype=self.numpy.int64),
                  "style": self.style[min(len(tokens), len(self.style) - 1)],
                  "speed": self.numpy.array([speed], dtype=self.numpy.float32)}
        audio = self.session.run(None, inputs)[0].reshape(-1)
        # Uneven silence at the ends is replaced by one steady pause.
        loud = self.numpy.flatnonzero(self.numpy.abs(audio) > 0.01)
        if not len(loud):
            return audio[:0]
        margin = int(0.04 * RATE)
        return audio[max(0, loud[0] - margin):loud[-1] + margin]


def enabled():
    """On the reader's own computer. A shared server must turn it on, because speaking uses its processor."""
    choice = os.getenv("SYNAPTIX_NATURAL_VOICE")
    return choice == "1" if choice else os.getenv("SYNAPTIX_DEPLOYMENT_MODE", "local").strip().lower() == "local"


_voice, _failed = None, False
_loading, _speaking = threading.Lock(), threading.Lock()
_recent = OrderedDict()
KEPT = 60


def get_voice():
    """The loaded voice, or None. A failed load is not tried again until the server restarts."""
    global _voice, _failed
    with _loading:
        if _voice is None and not _failed and enabled():
            try:
                _voice = Voice()
            except Exception as error:
                _failed = True
                print(f"Natural voice unavailable, using the browser's: {type(error).__name__}", flush=True)
        return _voice


def speak(text, *, paragraph=False):
    """One short part as a WAV file, ending in the right pause."""
    text = text[:MAX_CHARS]
    voice = get_voice()
    if voice is None:
        return None
    key = (text, paragraph)
    with _speaking:
        if key in _recent:
            _recent.move_to_end(key)
            return _recent[key]
        numpy = voice.numpy
        audio = voice.samples(spoken_text(text))
        peak = float(numpy.abs(audio).max()) if len(audio) else 0
        if peak:
            audio = audio * min(0.89 / peak, 3.0)
        pause = numpy.zeros(int((PARAGRAPH_PAUSE if paragraph else SENTENCE_PAUSE) * RATE), dtype=numpy.float32)
        pcm = (numpy.concatenate([audio, pause]) * 32767).astype("<i2").tobytes()
        output = io.BytesIO()
        with wave.open(output, "wb") as target:
            target.setnchannels(1)
            target.setsampwidth(2)
            target.setframerate(RATE)
            target.writeframes(pcm)
        _recent[key] = output.getvalue()
        while len(_recent) > KEPT:
            _recent.popitem(last=False)
        return _recent[key]
