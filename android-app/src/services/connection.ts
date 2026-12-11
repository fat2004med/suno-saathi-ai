/** Connection indicator: Online / Offline / Connecting / AI service unavailable. */
import NetInfo from '@react-native-community/netinfo';
import { AppState } from 'react-native';
import { System } from '../api/endpoints';
import { useApp } from '../store/app';

let timer: ReturnType<typeof setInterval> | null = null;
let checking = false;
let failures = 0; // only show Offline after 2 failed checks in a row

export async function checkConnection(): Promise<void> {
  if (checking) return;
  checking = true;
  const app = useApp.getState();
  try {
    const net = await NetInfo.fetch();
    // With "adb reverse" (USB) the laptop is reachable even without Wi-Fi.
    const local = /localhost|127\.0\.0\.1/.test(app.serverUrl);
    if (!net.isConnected && !local) {
      app.setConnection('offline', undefined, 'No network connection.');
      return;
    }
    if (app.connection === 'offline') app.setConnection('connecting');
    const status = await System.status();
    failures = 0;
    const aiOk = status.llm.configured && !status.llm.is_test_mode;
    app.setConnection(aiOk ? 'online' : 'ai_unavailable', status, aiOk ? null : 'AI model not configured (test mode).');
  } catch (e: any) {
    failures += 1;
    if (failures >= 2 || app.connection === 'connecting') app.setConnection('offline', undefined, e?.message || 'Server unreachable.');
  } finally {
    checking = false;
  }
}

export function startConnectionMonitor(): () => void {
  checkConnection();
  const unsubNet = NetInfo.addEventListener(() => checkConnection());
  const sub = AppState.addEventListener('change', s => {
    if (s === 'active') checkConnection();
  });
  timer = setInterval(checkConnection, 30000);
  return () => {
    unsubNet();
    sub.remove();
    if (timer) clearInterval(timer);
  };
}

export function isServerReachable(): boolean {
  const c = useApp.getState().connection;
  return c === 'online' || c === 'ai_unavailable';
}
