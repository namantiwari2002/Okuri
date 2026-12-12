import asyncio
import json
from typing import Literal

import numpy as np
from fastapi import APIRouter, HTTPException, Query, Request, WebSocket, WebSocketDisconnect

from app import stt

router = APIRouter(prefix="/speech", tags=["speech"])

MAX_AUDIO_BYTES = 25 * 1024 * 1024  # a few minutes of compressed speech


@router.post("/transcribe")
async def transcribe(request: Request, lang: Literal["ja", "en"] = Query("ja")):
    """Transcribe one whole recording. The body is the raw audio blob from MediaRecorder."""
    audio = await request.body()
    if not audio:
        raise HTTPException(400, "Empty audio upload")
    if len(audio) > MAX_AUDIO_BYTES:
        raise HTTPException(413, "Recording is too long")
    try:
        text = await stt.transcribe(audio, lang)
    except Exception as exc:
        raise HTTPException(500, f"Transcription failed: {type(exc).__name__}: {exc}") from exc
    return {"text": text, "model": stt.MODEL_NAME}


# Live dictation. The browser streams 16 kHz mono 16-bit PCM as binary messages and
# sends the text message "end" when the user taps Stop. The server cuts the audio
# into phrases at pauses and replies with JSON:
#   {"type": "ready"}              connection accepted, model engine named
#   {"type": "speech"}             someone started talking (UI shows it's listening)
#   {"type": "text", "text": ...}  one transcribed phrase, in order
#   {"type": "done"}               after "end": everything has been transcribed
#   {"type": "error", "error": ...}
FRAME = 320                      # 20 ms at 16 kHz
START_FRAMES = 3                 # 60 ms above the threshold starts a phrase
END_SILENCE_FRAMES = 35          # 700 ms of quiet ends it
PREROLL_FRAMES = 15              # keep 300 ms before the start, so first syllables aren't cut
MAX_PHRASE_FRAMES = 20 * 50      # cut very long phrases at 20 s
MIN_PHRASE_FRAMES = 15           # under 300 ms of speech is a noise blip


class Segmenter:
    """Energy-based endpointing with an adaptive noise floor."""

    def __init__(self):
        self.noise = 0.003
        self.pending = np.zeros(0, dtype=np.float32)
        self.preroll: list[np.ndarray] = []
        self.phrase: list[np.ndarray] = []
        self.loud_run = 0
        self.quiet_run = 0
        self.speech_frames = 0
        self.in_speech = False

    def threshold(self) -> float:
        return max(0.008, self.noise * 3.0)

    def feed(self, samples: np.ndarray) -> tuple[list[np.ndarray], bool]:
        """Returns finished phrases, and whether a new phrase started in this chunk."""
        self.pending = np.concatenate([self.pending, samples])
        done: list[np.ndarray] = []
        started = False
        while self.pending.size >= FRAME:
            frame, self.pending = self.pending[:FRAME], self.pending[FRAME:]
            rms = float(np.sqrt(np.mean(frame * frame)))
            loud = rms > self.threshold()
            if not self.in_speech:
                if not loud:  # track the room's noise level while nobody talks
                    self.noise = 0.95 * self.noise + 0.05 * rms
                self.preroll.append(frame)
                if len(self.preroll) > PREROLL_FRAMES:
                    self.preroll.pop(0)
                self.loud_run = self.loud_run + 1 if loud else 0
                if self.loud_run >= START_FRAMES:
                    self.in_speech, started = True, True
                    self.phrase, self.preroll = list(self.preroll), []
                    self.quiet_run, self.speech_frames = 0, self.loud_run
                continue
            self.phrase.append(frame)
            if loud:
                self.quiet_run = 0
                self.speech_frames += 1
            else:
                self.quiet_run += 1
            if self.quiet_run >= END_SILENCE_FRAMES or len(self.phrase) >= MAX_PHRASE_FRAMES:
                phrase = self.close()
                if phrase is not None:
                    done.append(phrase)
        return done, started

    def close(self) -> np.ndarray | None:
        phrase, enough = self.phrase, self.speech_frames >= MIN_PHRASE_FRAMES
        self.phrase, self.in_speech, self.loud_run, self.quiet_run, self.speech_frames = [], False, 0, 0, 0
        return np.concatenate(phrase) if phrase and enough else None


@router.websocket("/stream")
async def stream(websocket: WebSocket, lang: Literal["ja", "en"] = Query("ja")):
    await websocket.accept()
    await websocket.send_json({"type": "ready", "engine": stt.ENGINE, "model": stt.MODEL_NAME})
    segmenter = Segmenter()
    queue: asyncio.Queue[np.ndarray | None] = asyncio.Queue()

    async def worker():
        # Phrases are transcribed one at a time, so text always arrives in spoken order.
        while (audio := await queue.get()) is not None:
            try:
                text = await asyncio.to_thread(stt.transcribe_array, audio, lang)
                if text:
                    await websocket.send_json({"type": "text", "text": text})
            except Exception as exc:
                await websocket.send_json({"type": "error", "error": f"{type(exc).__name__}: {exc}"})

    task = asyncio.create_task(worker())
    try:
        while True:
            message = await websocket.receive()
            if message["type"] == "websocket.disconnect":
                break
            if message.get("bytes"):
                pcm = np.frombuffer(message["bytes"], dtype=np.int16).astype(np.float32) / 32768.0
                phrases, started = segmenter.feed(pcm)
                if started:
                    await websocket.send_json({"type": "speech"})
                for phrase in phrases:
                    queue.put_nowait(phrase)
            elif message.get("text"):
                if json.loads(message["text"]).get("type") == "end":
                    last = segmenter.close()
                    if last is not None:
                        queue.put_nowait(last)
                    queue.put_nowait(None)
                    await task
                    await websocket.send_json({"type": "done"})
                    await websocket.close()
                    return
    except WebSocketDisconnect:
        pass
    finally:
        if not task.done():
            queue.put_nowait(None)
            task.cancel()
