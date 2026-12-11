/**
 * Voice input with two engines:
 *  - "server": records AAC on the phone and transcribes with the backend's
 *    Whisper provider (best for Urdu) — used when the server has STT configured.
 *  - "device": Android SpeechRecognizer (works offline if the phone has the
 *    language pack) — used otherwise.
 */
import { useCallback, useEffect, useRef, useState } from 'react';
import { errorMessage } from '../api/client';
import { Speech } from '../api/endpoints';
import { useApp } from '../store/app';
import { ensureMicPermission, NativeAudio, NativeSpeech } from './native';
import { isServerReachable } from './connection';
import { stopSpeaking } from './player';

export type VoiceState = 'idle' | 'listening' | 'processing';

const DEVICE_ERRORS: Record<string, string> = {
  no_speech: "I didn't catch that. Please try again.",
  network: 'Speech recognition needs internet on this phone. Type instead, or install the offline language pack in Google settings.',
  permission: 'Microphone permission is needed.',
  busy: 'Speech recognizer is busy. Try again in a moment.',
  language: "This language isn't available in the phone's recognizer. Try English or type your message.",
};

export function useVoiceInput(opts: { lang: string; onFinal: (text: string) => void }) {
  const [state, setState] = useState<VoiceState>('idle');
  const [partial, setPartial] = useState('');
  const [level, setLevel] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const modeRef = useRef<'server' | 'device'>('device');
  const activeRef = useRef(false); // only react to recognizer events we started
  const ampTimer = useRef<ReturnType<typeof setInterval> | null>(null);
  const onFinalRef = useRef(opts.onFinal);
  onFinalRef.current = opts.onFinal;

  useEffect(() => {
    const sub = NativeSpeech.onEvent(e => {
      if (modeRef.current !== 'device' || !activeRef.current) return;
      if (e.type === 'level') setLevel(parseFloat(e.value || '0'));
      else if (e.type === 'partial') setPartial(e.value || '');
      else if (e.type === 'result') {
        activeRef.current = false;
        setState('idle');
        setLevel(0);
        setPartial('');
        if (e.value) onFinalRef.current(e.value);
        else setError(DEVICE_ERRORS.no_speech);
      } else if (e.type === 'error') {
        activeRef.current = false;
        setState('idle');
        setLevel(0);
        setError(DEVICE_ERRORS[e.value || ''] || 'Speech recognition failed. Please type instead.');
      }
    });
    return () => {
      sub.remove();
      if (ampTimer.current) clearInterval(ampTimer.current);
    };
  }, []);

  const start = useCallback(async () => {
    setError(null);
    setPartial('');
    if (!(await ensureMicPermission())) {
      setError('Microphone permission was denied. You can still type your message.');
      return;
    }
    await stopSpeaking();
    const status = useApp.getState().status;
    const useServer = !!status?.stt.configured && isServerReachable();
    modeRef.current = useServer ? 'server' : 'device';
    try {
      if (useServer) {
        await NativeAudio.startRecording(`turn_${Date.now()}.m4a`);
        setState('listening');
        ampTimer.current = setInterval(async () => setLevel(await NativeAudio.getAmplitude()), 120);
      } else {
        activeRef.current = true;
        await NativeSpeech.startListening(opts.lang, useApp.getState().connection === 'offline');
        setState('listening');
      }
    } catch (e) {
      activeRef.current = false;
      setState('idle');
      setError(errorMessage(e));
    }
  }, [opts.lang]);

  const stop = useCallback(async () => {
    if (state !== 'listening') return;
    if (modeRef.current === 'device') {
      setState('processing');
      await NativeSpeech.stopListening();
      return;
    }
    if (ampTimer.current) clearInterval(ampTimer.current);
    setLevel(0);
    setState('processing');
    try {
      const rec = await NativeAudio.stopRecording();
      if (rec.durationMs < 500) throw new Error('Hold the button a little longer while speaking.');
      const r = await Speech.transcribe(rec.uri, opts.lang);
      NativeAudio.deleteFile(rec.path).catch(() => undefined);
      if (!r.text) throw new Error(DEVICE_ERRORS.no_speech);
      onFinalRef.current(r.text);
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setState('idle');
    }
  }, [state, opts.lang]);

  const cancel = useCallback(async () => {
    if (ampTimer.current) clearInterval(ampTimer.current);
    setLevel(0);
    setState('idle');
    setPartial('');
    const wasDevice = activeRef.current && modeRef.current === 'device';
    activeRef.current = false;
    if (wasDevice) await NativeSpeech.cancelListening().catch(() => undefined);
    else await NativeAudio.cancelRecording().catch(() => undefined);
  }, []);

  return { state, partial, level, error, setError, start, stop, cancel, mode: modeRef.current };
}
