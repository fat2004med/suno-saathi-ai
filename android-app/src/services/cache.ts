/** Small JSON cache so saved profiles, conversations, notes and memories can be
 * viewed offline. Keys are namespaced per user. */
import AsyncStorage from '@react-native-async-storage/async-storage';
import { useAuth } from '../store/auth';

function k(key: string): string {
  const uid = useAuth.getState().user?.id || 'guest';
  return `suno.cache.${uid}.${key}`;
}

export async function cacheGet<T>(key: string, fallback: T): Promise<T> {
  try {
    const raw = await AsyncStorage.getItem(k(key));
    return raw ? (JSON.parse(raw) as T) : fallback;
  } catch {
    return fallback;
  }
}

export async function cacheSet<T>(key: string, value: T): Promise<void> {
  try {
    await AsyncStorage.setItem(k(key), JSON.stringify(value));
  } catch {
    /* storage full: ignore, the app still works online */
  }
}

/** Load from network, fall back to cache when offline. Returns [data, fromCache]. */
export async function cached<T>(key: string, loader: () => Promise<T>, fallback: T): Promise<[T, boolean]> {
  try {
    const data = await loader();
    await cacheSet(key, data);
    return [data, false];
  } catch (e) {
    const c = await cacheGet<T | null>(key, null);
    if (c !== null) return [c, true];
    if (fallback !== undefined && (e as any)?.code === 'offline') return [fallback, true];
    throw e;
  }
}

export async function clearUserCache(): Promise<void> {
  const uid = useAuth.getState().user?.id || 'guest';
  const keys = (await AsyncStorage.getAllKeys()).filter(x => x.startsWith(`suno.cache.${uid}.`));
  if (keys.length) await AsyncStorage.removeMany(keys);
}
