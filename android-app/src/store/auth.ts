/** Authentication state. Tokens are kept in Android Keystore-backed secure storage. */
import * as Keychain from 'react-native-keychain';
import { create } from 'zustand';
import type { Tokens, User } from '../types';

const SERVICE = 'com.sunosaathi.app.auth';

interface AuthState {
  user: User | null;
  accessToken: string | null;
  refreshToken: string | null;
  loaded: boolean;
  load: () => Promise<void>;
  saveTokens: (t: Tokens) => Promise<void>;
  clear: () => Promise<void>;
  setUser: (u: User) => void;
}

export const useAuth = create<AuthState>((set, get) => ({
  user: null,
  accessToken: null,
  refreshToken: null,
  loaded: false,
  load: async () => {
    try {
      const c = await Keychain.getGenericPassword({ service: SERVICE });
      if (c) {
        const data = JSON.parse(c.password);
        set({ accessToken: data.access_token, refreshToken: data.refresh_token, user: data.user });
      }
    } catch {
      /* no stored session */
    }
    set({ loaded: true });
  },
  saveTokens: async t => {
    set({ accessToken: t.access_token, refreshToken: t.refresh_token, user: t.user });
    await Keychain.setGenericPassword(
      'session',
      JSON.stringify({ access_token: t.access_token, refresh_token: t.refresh_token, user: t.user }),
      { service: SERVICE, accessible: Keychain.ACCESSIBLE.WHEN_UNLOCKED_THIS_DEVICE_ONLY },
    );
  },
  clear: async () => {
    set({ user: null, accessToken: null, refreshToken: null });
    try {
      await Keychain.resetGenericPassword({ service: SERVICE });
    } catch {
      /* ignore */
    }
  },
  setUser: u => {
    set({ user: u });
    const { accessToken, refreshToken } = get();
    if (accessToken && refreshToken) {
      Keychain.setGenericPassword('session', JSON.stringify({ access_token: accessToken, refresh_token: refreshToken, user: u }), {
        service: SERVICE,
      }).catch(() => undefined);
    }
  },
}));
