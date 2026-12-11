/**
 * Reminders live on the phone first (scheduled with AlarmManager so they fire
 * without internet) and are synced to the backend when signed in and online.
 */
import AsyncStorage from '@react-native-async-storage/async-storage';
import { create } from 'zustand';
import { RemindersApi } from '../api/endpoints';
import { useAuth } from '../store/auth';
import type { Recurrence, Reminder } from '../types';
import { parseLocalIso } from '../utils/intent';
import { uid } from '../utils/format';
import { isServerReachable } from './connection';
import { ensureNotificationPermission, NativeReminders } from './native';

const key = () => `suno.reminders.${useAuth.getState().user?.id || 'guest'}`;

interface RemState {
  items: Reminder[];
  loaded: boolean;
  load: () => Promise<void>;
  add: (r: { title: string; notes?: string; due_at: string; recurrence: Recurrence; voice_profile_id?: string | null }) => Promise<{ reminder: Reminder; exact: boolean }>;
  update: (id: string, patch: Partial<Reminder>) => Promise<void>;
  complete: (id: string, done: boolean) => Promise<void>;
  remove: (id: string) => Promise<void>;
  sync: () => Promise<void>;
}

async function persist(items: Reminder[]) {
  await AsyncStorage.setItem(key(), JSON.stringify(items));
}

async function scheduleNative(r: Reminder): Promise<boolean> {
  const when = parseLocalIso(r.due_at).getTime();
  if (r.completed || r.deleted) {
    await NativeReminders.cancel(r.client_id).catch(() => undefined);
    return true;
  }
  if (when < Date.now() && r.recurrence === 'none') return true;
  const res = await NativeReminders.schedule(r.client_id, r.title, r.notes || 'Suno Saathi reminder', when, r.recurrence);
  return res.exact;
}

export const useReminders = create<RemState>((set, get) => ({
  items: [],
  loaded: false,
  load: async () => {
    try {
      const raw = await AsyncStorage.getItem(key());
      set({ items: raw ? JSON.parse(raw) : [], loaded: true });
    } catch {
      set({ items: [], loaded: true });
    }
    get().sync().catch(() => undefined);
  },
  add: async input => {
    await ensureNotificationPermission();
    const client_id = uid('rem');
    const r: Reminder = {
      id: client_id, client_id, server_id: null, title: input.title.trim() || 'Reminder', notes: input.notes || '',
      due_at: input.due_at, recurrence: input.recurrence, completed: false,
      voice_profile_id: input.voice_profile_id || null, synced: false,
    };
    const exact = await scheduleNative(r); // throws if scheduling fails -> caller shows error, nothing claimed
    const items = [...get().items, r];
    set({ items });
    await persist(items);
    get().sync().catch(() => undefined);
    return { reminder: r, exact };
  },
  update: async (id, patch) => {
    const items = get().items.map(x => (x.id === id ? { ...x, ...patch, synced: false } : x));
    const r = items.find(x => x.id === id);
    if (r) await scheduleNative(r);
    set({ items });
    await persist(items);
    get().sync().catch(() => undefined);
  },
  complete: async (id, done) => get().update(id, { completed: done }),
  remove: async id => {
    const r = get().items.find(x => x.id === id);
    if (!r) return;
    await NativeReminders.cancel(r.client_id).catch(() => undefined);
    const items = r.server_id
      ? get().items.map(x => (x.id === id ? { ...x, deleted: true, synced: false } : x))
      : get().items.filter(x => x.id !== id);
    set({ items });
    await persist(items);
    get().sync().catch(() => undefined);
  },
  sync: async () => {
    if (!useAuth.getState().accessToken || !isServerReachable()) return;
    let items = [...get().items];
    for (const r of items.filter(x => !x.synced)) {
      try {
        const body = { title: r.title, notes: r.notes, due_at: r.due_at, recurrence: r.recurrence, completed: r.completed, voice_profile_id: r.voice_profile_id };
        if (r.deleted) {
          if (r.server_id) await RemindersApi.remove(r.server_id).catch(e => (e?.status === 404 ? null : Promise.reject(e)));
          items = items.filter(x => x.id !== r.id);
          continue;
        }
        if (!r.server_id) {
          const { completed, ...createBody } = body;
          const s = await RemindersApi.create({ ...createBody, client_id: r.client_id });
          if (completed) await RemindersApi.update(s.id, { completed: true });
          items = items.map(x => (x.id === r.id ? { ...x, server_id: s.id, synced: true } : x));
        } else {
          await RemindersApi.update(r.server_id, body);
          items = items.map(x => (x.id === r.id ? { ...x, synced: true } : x));
        }
      } catch {
        /* keep unsynced, retry later */
      }
    }
    // pull reminders created on another device
    try {
      const remote = await RemindersApi.list();
      for (const s of remote) {
        if (!items.some(x => x.server_id === s.id || x.client_id === s.client_id)) {
          const r: Reminder = {
            id: s.client_id || s.id, client_id: s.client_id || s.id, server_id: s.id, title: s.title, notes: s.notes,
            due_at: String(s.due_at).slice(0, 16), recurrence: s.recurrence, completed: s.completed,
            voice_profile_id: s.voice_profile_id, synced: true,
          };
          items.push(r);
          await scheduleNative(r).catch(() => undefined);
        }
      }
    } catch {
      /* offline */
    }
    set({ items });
    await persist(items);
  },
}));
