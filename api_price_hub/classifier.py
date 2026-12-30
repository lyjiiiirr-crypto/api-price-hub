from __future__ import annotations

import re
from typing import Optional


# Order matters: more specific categories first.
# Each rule: (category, [keywords/regex patterns])
RULES = [
    ("ASR", [
        r"\bwhisper\b", r"\basr\b", r"speech[-_ ]?to[-_ ]?text", r"\bstt\b",
        r"transcri", r"paraformer", r"sensevoice", r"funasr",
    ]),
    ("TTS", [
        r"\btts\b", r"text[-_ ]?to[-_ ]?speech", r"speech[-_ ]?synth",
        r"\bcosyvoice\b", r"\bchattts\b", r"\bfish[-_ ]?speech\b", r"\bopenvoice\b",
        r"\bedge[-_ ]?tts\b", r"\bvits\b", r"\bxtts\b", r"\bnovel[-_ ]?voice\b",
    ]),
    ("Video", [
        r"\bvideo\b", r"\bsora\b", r"\bkling\b", r"\bklings?\b", r"\brunway\b",
        r"\bluma\b", r"\bpika\b", r"\bhunyuan[-_ ]?video\b", r"\bcogvideo\b",
        r"\bwan[-_ ]?(2|x|video)\b", r"\bmochi\b", r"\bhailuo\b", r"\bminimax[-_ ]?video\b",
        r"video[-_ ]?gen", r"text[-_ ]?to[-_ ]?video", r"img2video", r"image[-_ ]?to[-_ ]?video",
        r"\bdoubao[-_ ]?seaweed\b",
    ]),
    ("Image", [
        r"\bimage\b", r"\bdall[-_ ]?e\b", r"\bmidjourney\b", r"\bmj\b",
        r"stable[-_ ]?diffusion", r"\bsdxl\b", r"\bflux\b", r"\bideogram\b",
        r"\bplayground\b", r"\bkolors\b", r"\bcogview\b", r"\bjanus\b",
        r"text[-_ ]?to[-_ ]?image", r"img2img", r"image[-_ ]?gen",
        r"\brecraft\b", r"\bseedream\b",
    ]),
    ("Rerank", [
        r"\brerank", r"\bre-?rank",
    ]),
    ("Embedding", [
        r"\bembed(ding)?\b", r"\bbge[-_ ]?(m3|large|small|base|en|zh)\b", r"\bbge[-_ ]",
        r"\be5[-_ ]\b", r"\bgte[-_ ]\b",
        r"text[-_ ]?embedding", r"\bm3e\b",
    ]),
    ("VL", [
        r"\bvision\b", r"\bvl\b", r"\bvlm\b", r"multimodal", r"\bgpt[-_ ]?4o\b",
        r"\bgpt[-_ ]?4[-_ ]?vision\b", r"\bgpt[-_ ]?4[-_ ]?turbo\b",
        r"\bclaude[-_ ]?3", r"\bclaude[-_ ]?4", r"\bgemini\b", r"\bglm[-_ ]?4v\b",
        r"\bqwen.*vl\b", r"\bqvq\b", r"\bminicpm[-_ ]?v\b", r"\binternvl\b",
        r"\bllava\b", r"\bcogvlm\b", r"\bdeepseek[-_ ]?vl\b", r"\byi[-_ ]?vision\b",
        r"\bpixtral\b", r"\bmolmo\b", r"\bphi[-_ ]?3[-_ ]?vision\b",
    ]),
    ("LLM", [
        r"\bgpt\b", r"\bchatgpt\b", r"\bclaude\b", r"\bllama\b", r"\bqwen\b",
        r"\bdeepseek\b", r"\bmistral\b", r"\bmixtral\b", r"\bgemma\b", r"\bphi\b",
        r"\byi[-_ ]", r"\bglm\b", r"\bbaichuan\b", r"\binternlm\b", r"\bcommand[-_ ]?[r]?\b",
        r"\bdoubao\b", r"\bmoonshot\b", r"\bkimi\b", r"\bminimax\b", r"\bstep\b",
        r"\bspark\b", r"\bhunyuan\b", r"\berniet\b", r"\bwizard\b", r"\bsolar\b",
        r"\bopenchat\b", r"\bzephyr\b", r"\bnemotron\b", r"\bjamba\b",
        r"\bchat\b", r"\binstruct\b",
    ]),
]


def classify_model(model_id: str, model_name: str = "", modality: Optional[str] = None,
                   tags: Optional[list] = None) -> str:
    """Classify a model into one of: ASR, TTS, LLM, VL, Image, Video, Embedding, Rerank, other."""
    # Use explicit modality hints when available
    if modality:
        m = modality.lower()
        if "audio" in m and ("transcri" in m or "speech-to-text" in m or "asr" in m or "stt" in m):
            return "ASR"
        if "audio" in m and ("tts" in m or "text-to-speech" in m or "speech" in m):
            return "TTS"
        if "video" in m:
            return "Video"
        if "image" in m and "text" in m and ("generation" in m or "output" in m):
            # image generation
            pass
        if "image" in m and ("input" in m or "vision" in m or "multimodal" in m):
            return "VL"
        if "embedding" in m:
            return "Embedding"

    if tags:
        tagset = {t.lower() for t in tags}
        if "tts" in tagset or "text-to-speech" in tagset:
            return "TTS"
        if "asr" in tagset or "speech-to-text" in tagset:
            return "ASR"
        if "text-to-image" in tagset or "image-generation" in tagset:
            return "Image"
        if "text-to-video" in tagset or "video-generation" in tagset:
            return "Video"
        if "vision" in tagset or "multimodal" in tagset:
            return "VL"
        if "embedding" in tagset:
            return "Embedding"
        if "rerank" in tagset:
            return "Rerank"

    haystack = f"{model_id} {model_name}".lower()
    for category, patterns in RULES:
        for pat in patterns:
            if re.search(pat, haystack, re.IGNORECASE):
                # disambiguate: some VL models also match LLM names (gpt-4o) - VL rule is before LLM
                # but avoid classifying "gpt-4o-mini-audio-preview" wrongly
                if category == "LLM" and re.search(r"audio|whisper|tts|speech|video|image|flux|dall|diffusion", haystack):
                    continue
                return category
    return "other"
