/**
 * Speech output: plays server-generated audio (labelled AI-generated) or falls
 * back to the phone's built-in text-to-speech when offline or when the server
 * voice is unavailable. Exposes a tiny store for "speaking" UI state.
 */
import { create } from 'zustand';
import { absoluteUrl } from '../api/client';
import { useApp } from '../store/app';
import type { AudioOut } from '../types';
import { detectLanguage } from '../utils/lang';
import { NativeAudio, NativeSpeech } from './native';

interface PlayerState {
  speaking: boolean;
  source: 'server' | 'device' | null;
  label: string | null;
  last: { text: string; audio: AudioOut | null } | null;
}

export const usePlayer = create<PlayerState>(() => ({ speaking: false, source: null, label: null, last: null }));

let subsAttached = false;
function attach() {
  if (subsAttached) return;
  subsAttached = true;
  NativeAudio.onPlaybackEnded(() => usePlayer.setState({ speaking: false, source: null }));
  NativeSpeech.onTts(e => {
    if (e === 'done' || e === 'error') usePlayer.setState({ speaking: false, source: null });
  });
}

export async function stopSpeaking(): Promise<void> {
  usePlayer.setState({ speaking: false, source: null });
  await Promise.allSettled([NativeAudio.stop(), NativeSpeech.stopSpeaking()]);
}

export async function speakWithDevice(text: string, lang?: string): Promise<void> {
  attach();
  const app = useApp.getState();
  await stopSpeaking();
  usePlayer.setState({ speaking: true, source: 'device', label: 'Phone voice (offline)' });
  try {
    await NativeSpeech.speak(text, lang || detectLanguage(text), app.speechRate, app.assistantVoice === 'male' ? 0.85 : 1.1);
  } catch {
    usePlayer.setState({ speaking: false, source: null });
  }
}

/** Speak a reply. Returns how it was spoken. */
export async function speakReply(text: string, audio: AudioOut | null, lang?: string): Promise<'server' | 'device' | 'none'> {
  attach();
  usePlayer.setState({ last: { text, audio } });
  const app = useApp.getState();
  if (audio && !app.preferDeviceVoice) {
    await stopSpeaking();
    try {
      usePlayer.setState({ speaking: true, source: 'server', label: audio.label });
      await NativeAudio.play(absoluteUrl(audio.url));
      return 'server';
    } catch {
      usePlayer.setState({ speaking: false, source: null });
      // signed link may have expired or server unreachable -> device voice,
      // but never substitute a device voice for a loved one's profile voice silently
      if (audio.label.includes('not the real person')) return 'none';
    }
  }
  await speakWithDevice(text, lang);
  return 'device';
}

export async function repeatLast(): Promise<void> {
  const l = usePlayer.getState().last;
  if (l) await speakReply(l.text, l.audio);
}

export async function playFile(pathOrUrl: string, label: string): Promise<void> {
  attach();
  await stopSpeaking();
  usePlayer.setState({ speaking: true, source: 'server', label });
  try {
    await NativeAudio.play(pathOrUrl.startsWith('/') && !pathOrUrl.startsWith('/api') ? `file://${pathOrUrl}` : absoluteUrl(pathOrUrl));
  } catch (e) {
    usePlayer.setState({ speaking: false, source: null });
    throw e;
  }
}
