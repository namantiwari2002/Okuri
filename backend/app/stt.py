"""Speech-to-text on this machine, with Whisper large-v3-turbo (multilingual, good on Japanese).

Two engines, chosen with STT_ENGINE:
- "mlx" (default on Apple Silicon): mlx-whisper on the Mac's GPU. About 0.4 s for a
  7 s Japanese clip, fast enough to transcribe phrase by phrase while someone talks.
- "faster-whisper" (default elsewhere): CPU, int8. About 5 s for the same clip.

Used two ways: the streaming WebSocket (app/routers/speech.py) sends 16 kHz PCM and
gets one transcript per spoken phrase; the upload endpoint takes a whole recording
(mp4/aac from Safari, webm/opus from Chrome). Models download once to ~/.cache/huggingface.
"""
import asyncio
import io
import logging
import os
import platform
import threading

import av
import numpy as np

logger = logging.getLogger("okuri.stt")

SAMPLE_RATE = 16000


def _default_engine() -> str:
    if platform.system() == "Darwin" and platform.machine() == "arm64":
        try:
            import mlx_whisper  # noqa: F401
            return "mlx"
        except ImportError:
            pass
    return "faster-whisper"


ENGINE = os.environ.get("STT_ENGINE") or _default_engine()
MLX_MODEL = os.environ.get("MLX_WHISPER_MODEL", "mlx-community/whisper-large-v3-turbo")
WHISPER_MODEL = os.environ.get("WHISPER_MODEL", "large-v3-turbo")
MODEL_NAME = MLX_MODEL if ENGINE == "mlx" else WHISPER_MODEL

# Care vocabulary as a hint, so specialist words and numbers come out in the
# form care records use. Kept short: Whisper only reads the first ~200 tokens.
PROMPTS = {
    "ja": "介護記録。昼食は主食半分、副食は全部。お茶でむせた。体温37.4度、血圧128/76、脈拍。排尿、排便、入浴、服薬、移乗、車椅子、トイレ誘導、転倒。",
    "en": "Care record. Ate half of lunch, all side dishes. Choked on tea. Temperature 37.4, blood pressure 128/76, pulse. Toileting, bowel movement, bathing, medication, transfer, wheelchair, fall.",
}
# Phrases Whisper is known to invent on noise or silence (it learned them from video subtitles).
HALLUCINATIONS = {"ご視聴ありがとうございました", "ご視聴ありがとうございました。", "ありがとうございました。", "おやすみなさい。",
                  "Thank you.", "Thanks for watching!", "Thank you for watching."}

_fw_model = None
# One transcription at a time: the GPU/CPU is the bottleneck anyway, and the lock
# also keeps the first requests from loading a model twice.
_run_lock = threading.Lock()


def _faster_whisper_model():
    global _fw_model
    if _fw_model is None:
        from faster_whisper import WhisperModel

        logger.info("Loading faster-whisper model %r (first use downloads it)...", WHISPER_MODEL)
        _fw_model = WhisperModel(WHISPER_MODEL, device="cpu", compute_type="int8")
    return _fw_model


def has_speech(audio: np.ndarray) -> bool:
    """Silero VAD check, so noise-only segments never reach Whisper."""
    from faster_whisper.vad import VadOptions, get_speech_timestamps

    return bool(get_speech_timestamps(audio, VadOptions(min_speech_duration_ms=200)))


def _clean(text: str) -> str:
    text = text.strip()
    if text in HALLUCINATIONS or text in PROMPTS.values():
        return ""
    return text


def transcribe_array(audio: np.ndarray, lang: str, vad: bool = True) -> str:
    """Transcribe 16 kHz mono float32 audio. Blocking; call through a thread."""
    if audio.size < SAMPLE_RATE * 0.3:
        return ""
    if vad and not has_speech(audio):
        return ""
    with _run_lock:
        if ENGINE == "mlx":
            import mlx_whisper

            result = mlx_whisper.transcribe(audio, path_or_hf_repo=MLX_MODEL, language=lang,
                                            initial_prompt=PROMPTS.get(lang), condition_on_previous_text=False)
            return _clean(str(result.get("text", "")))
        segments, _info = _faster_whisper_model().transcribe(
            audio, language=lang, initial_prompt=PROMPTS.get(lang), beam_size=5,
            vad_filter=vad, condition_on_previous_text=False)
        joiner = "" if lang == "ja" else " "
        return _clean(joiner.join(segment.text.strip() for segment in segments))


def decode_to_16k_mono(audio_bytes: bytes) -> np.ndarray:
    container = av.open(io.BytesIO(audio_bytes))
    try:
        resampler = av.AudioResampler(format="flt", layout="mono", rate=SAMPLE_RATE)
        frames = []
        for frame in container.decode(container.streams.audio[0]):
            for out in resampler.resample(frame):
                frames.append(out.to_ndarray())
        for out in resampler.resample(None):  # flush buffered samples
            frames.append(out.to_ndarray())
    finally:
        container.close()
    if not frames:
        return np.zeros(0, dtype=np.float32)
    return np.concatenate(frames, axis=1).flatten().astype(np.float32)


async def transcribe(audio_bytes: bytes, lang: str) -> str:
    """Transcribe one whole recording (any container/codec PyAV can read)."""
    return await asyncio.to_thread(lambda: transcribe_array(decode_to_16k_mono(audio_bytes), lang))


def warm_up() -> None:
    """Load (and on first run download) the model in the background at startup."""
    def run():
        try:
            tone = (0.1 * np.sin(2 * np.pi * 220 * np.arange(SAMPLE_RATE) / SAMPLE_RATE)).astype(np.float32)
            transcribe_array(tone, "ja", vad=False)
            logger.info("Speech-to-text ready: %s (%s)", ENGINE, MODEL_NAME)
        except Exception:
            logger.exception("Speech-to-text warm-up failed; it will retry on the first voice request")

    threading.Thread(target=run, name="stt-warmup", daemon=True).start()
