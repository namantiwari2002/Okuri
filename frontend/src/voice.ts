import { useCallback, useEffect, useRef, useState } from 'react';
import { API_BASE_URL } from './api';
import type { TranslationKey } from './i18n';

type Translate = (key: TranslationKey, params?: Record<string, string | number>) => string;

// Live dictation: the browser captures microphone audio, converts it to 16 kHz mono
// 16-bit PCM and streams it over a WebSocket to /speech/stream. The server cuts it
// into phrases at pauses and sends back each phrase's text (Whisper on the Mac), so
// the note fills in while the person is still talking. Works the same in every
// browser, including iPhone Safari. Microphone access needs HTTPS or localhost.

const TARGET_RATE = 16000;
const SEND_SAMPLES = 1600; // send every 100 ms
const MAX_RECORDING_MS = 5 * 60 * 1000;
const FINISH_TIMEOUT_MS = 20000;

// Copies each 128-sample block of microphone audio to the main thread.
const TAP_WORKLET = `class OkuriTap extends AudioWorkletProcessor {
  process(inputs) { const ch = inputs[0] && inputs[0][0]; if (ch) this.port.postMessage(ch.slice(0)); return true; }
}
registerProcessor('okuri-tap', OkuriTap);`;

// Streaming downsampler: box-filter (to keep high frequencies from folding into the
// speech band) then pick every ratio-th sample, carrying state across blocks.
class Downsampler {
  private ratio: number; private width: number; private history: number[] = []; private position = 0;
  constructor(inputRate: number) { this.ratio = inputRate / TARGET_RATE; this.width = Math.max(1, Math.round(this.ratio)); }
  process(input: Float32Array): number[] {
    const samples = this.history.concat(Array.from(input)); const offset = this.history.length; const out: number[] = [];
    while (this.position < input.length) {
      const end = offset + Math.floor(this.position); let sum = 0; let count = 0;
      for (let i = Math.max(0, end - this.width + 1); i <= end; i++) { sum += samples[i]; count++; }
      out.push(sum / count); this.position += this.ratio;
    }
    this.position -= input.length; this.history = this.width > 1 ? samples.slice(-(this.width - 1)) : [];
    return out;
  }
}

function toInt16(samples: number[]): ArrayBuffer {
  const pcm = new Int16Array(samples.length);
  for (let i = 0; i < samples.length; i++) { const s = Math.max(-1, Math.min(1, samples[i])); pcm[i] = s < 0 ? s * 0x8000 : s * 0x7fff; }
  return pcm.buffer;
}

function streamUrl(lang: string): string {
  const url = new URL(`${API_BASE_URL}/speech/stream`, window.location.href);
  url.protocol = url.protocol === 'https:' ? 'wss:' : 'ws:'; url.searchParams.set('lang', lang);
  return url.toString();
}

type Session = { ws: WebSocket; context: AudioContext; stream?: MediaStream; node?: AudioWorkletNode; gotText: boolean; finished: boolean };

export function useVoice(lang: string, text: string, setText: (value: string) => void, t: Translate) {
  const [recording, setRecording] = useState(false); const [busy, setBusy] = useState(false); const [transcribing, setTranscribing] = useState(false);
  const [hearing, setHearing] = useState(false); const [error, setError] = useState('');
  const session = useRef<Session | null>(null); const latest = useRef(text); const stopTimer = useRef<number | undefined>(undefined); const finishTimer = useRef<number | undefined>(undefined);
  latest.current = text;
  const speechLang = lang.startsWith('en') ? 'en' : 'ja';
  const supported = typeof window !== 'undefined' && !!navigator.mediaDevices?.getUserMedia && typeof AudioWorkletNode !== 'undefined' && typeof WebSocket !== 'undefined';

  const releaseAudio = useCallback((current: Session) => {
    current.node?.port.close(); current.node?.disconnect();
    current.stream?.getTracks().forEach((track) => track.stop());
    if (current.context.state !== 'closed') void current.context.close();
  }, []);
  const finish = useCallback((current: Session, message?: string) => {
    if (current.finished) return;
    current.finished = true; window.clearTimeout(stopTimer.current); window.clearTimeout(finishTimer.current);
    releaseAudio(current);
    if (current.ws.readyState === WebSocket.OPEN || current.ws.readyState === WebSocket.CONNECTING) current.ws.close();
    if (session.current === current) session.current = null;
    setRecording(false); setTranscribing(false); setHearing(false); setBusy(false);
    if (message) setError(message); else if (!current.gotText) setError(t('speech.error.noSpeech'));
  }, [releaseAudio, t]);

  const stop = useCallback(() => {
    const current = session.current; if (!current || current.finished) return;
    window.clearTimeout(stopTimer.current); releaseAudio(current);
    setRecording(false); setHearing(false);
    if (current.ws.readyState !== WebSocket.OPEN) { finish(current); return; }
    setTranscribing(true); current.ws.send(JSON.stringify({ type: 'end' }));
    finishTimer.current = window.setTimeout(() => finish(current), FINISH_TIMEOUT_MS);
  }, [releaseAudio, finish]);

  const start = useCallback(async () => {
    setError(''); setBusy(true);
    // Created synchronously inside the tap so iPhone Safari lets the audio start.
    const AudioCtx = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
    const current: Session = { ws: new WebSocket(streamUrl(speechLang)), context: new AudioCtx(), gotText: false, finished: false };
    current.ws.binaryType = 'arraybuffer'; session.current = current;
    const opened = new Promise<void>((resolve, reject) => {
      current.ws.addEventListener('open', () => resolve(), { once: true });
      current.ws.addEventListener('error', () => reject(new Error('connection failed')), { once: true });
      window.setTimeout(() => reject(new Error('connection timed out')), 10000);
    });
    opened.catch(() => undefined); // awaited below; avoid an unhandled-rejection warning meanwhile
    current.ws.onmessage = (event) => {
      const message = JSON.parse(String(event.data)) as { type: string; text?: string; error?: string };
      if (message.type === 'speech') setHearing(true);
      else if (message.type === 'text' && message.text) {
        current.gotText = true; setHearing(false);
        const base = latest.current.trimEnd(); const next = `${base}${base ? (speechLang === 'ja' ? '' : ' ') : ''}${message.text}`;
        latest.current = next; setText(next);
      } else if (message.type === 'error') setError(t('speech.error.other', { error: message.error || 'unknown' }));
      else if (message.type === 'done') finish(current);
    };
    current.ws.onclose = () => { if (!current.finished) finish(current, current.gotText ? undefined : t('speech.error.other', { error: 'connection closed' })); };
    try {
      // Browser noise suppression and auto gain can make speech much quieter, which hurts Whisper.
      current.stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: false, autoGainControl: false } });
      await current.context.resume();
      const moduleUrl = URL.createObjectURL(new Blob([TAP_WORKLET], { type: 'application/javascript' }));
      try { await current.context.audioWorklet.addModule(moduleUrl); } finally { URL.revokeObjectURL(moduleUrl); }
      await opened;
    } catch (err) {
      const name = err instanceof DOMException ? err.name : '';
      finish(current, name === 'NotAllowedError' || name === 'SecurityError' ? t('speech.error.notAllowed') : name === 'NotFoundError' ? t('speech.error.audioCapture') : t('speech.error.other', { error: err instanceof Error ? err.message : String(err) }));
      return;
    }
    if (current.finished) return;
    const source = current.context.createMediaStreamSource(current.stream);
    const node = new AudioWorkletNode(current.context, 'okuri-tap'); current.node = node;
    const mute = current.context.createGain(); mute.gain.value = 0; // keeps the graph running in Safari without playing the mic back
    source.connect(node); node.connect(mute); mute.connect(current.context.destination);
    const downsampler = new Downsampler(current.context.sampleRate); let outgoing: number[] = [];
    node.port.onmessage = (event: MessageEvent<Float32Array>) => {
      outgoing = outgoing.concat(downsampler.process(event.data));
      if (outgoing.length >= SEND_SAMPLES && current.ws.readyState === WebSocket.OPEN) { current.ws.send(toInt16(outgoing)); outgoing = []; }
    };
    setRecording(true); setBusy(false);
    stopTimer.current = window.setTimeout(stop, MAX_RECORDING_MS);
  }, [speechLang, setText, t, finish, stop]);

  useEffect(() => () => { const current = session.current; if (current) { current.finished = true; releaseAudio(current); current.ws.close(); } }, [releaseAudio]);
  const toggle = useCallback(() => { if (busy || transcribing) return; if (recording) stop(); else void start(); }, [busy, transcribing, recording, start, stop]);
  return { supported, recording, transcribing, hearing, busy: busy || transcribing, error, toggle };
}
