/** App-wide preferences and connection state (persisted locally). */
import AsyncStorage from '@react-native-async-storage/async-storage';
import { create } from 'zustand';
import serverConfig from '../generated/serverConfig.json';
import type { Connection, Lang, SystemStatus } from '../types';

const KEY = 'suno.app.prefs.v1';

interface Prefs {
  serverUrl: string;
  theme: 'system' | 'light' | 'dark';
  language: Lang;
  assistantVoice: 'female' | 'male';
  speechRate: number;
  onboarded: boolean;
  guest: boolean;
  autoSpeak: boolean;
  preferDeviceVoice: boolean;
  handsFree: boolean;
  wakePhrase: string;
}

interface AppState extends Prefs {
  hydrated: boolean;
  connection: Connection;
  status: SystemStatus | null;
  lastError: string | null;
  hydrate: () => Promise<void>;
  set: (p: Partial<Prefs>) => void;
  setConnection: (c: Connection, status?: SystemStatus | null, err?: string | null) => void;
}

const defaults: Prefs = {
  serverUrl: (serverConfig as { serverUrl: string }).serverUrl || 'http://localhost:8000',
  theme: 'system',
  language: 'ur',
  assistantVoice: 'female',
  speechRate: 1.0,
  onboarded: false,
  guest: false,
  autoSpeak: true,
  preferDeviceVoice: false,
  handsFree: false,
  wakePhrase: 'suno saathi',
};

export const useApp = create<AppState>((set, get) => ({
  ...defaults,
  hydrated: false,
  connection: 'connecting',
  status: null,
  lastError: null,
  hydrate: async () => {
    try {
      const raw = await AsyncStorage.getItem(KEY);
      if (raw) set({ ...defaults, ...JSON.parse(raw) });
    } catch {
      /* corrupt prefs -> defaults */
    }
    set({ hydrated: true, handsFree: false });
  },
  set: p => {
    set(p);
    const s = get();
    const prefs: Prefs = {
      serverUrl: s.serverUrl, theme: s.theme, language: s.language, assistantVoice: s.assistantVoice,
      speechRate: s.speechRate, onboarded: s.onboarded, guest: s.guest, autoSpeak: s.autoSpeak,
      preferDeviceVoice: s.preferDeviceVoice, handsFree: false, wakePhrase: s.wakePhrase,
    };
    AsyncStorage.setItem(KEY, JSON.stringify(prefs)).catch(() => undefined);
  },
  setConnection: (c, status, err) =>
    set(s => ({ connection: c, status: status === undefined ? s.status : status, lastError: err ?? null })),
}));
