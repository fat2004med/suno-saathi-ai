/**
 * Suno Saathi AI — Urdu-first personal voice assistant.
 */
import React, { useEffect } from 'react';
import { StatusBar } from 'react-native';
import { SafeAreaProvider } from 'react-native-safe-area-context';
import { RootNavigator } from './src/navigation/RootNavigator';
import { startConnectionMonitor } from './src/services/connection';
import { NativeAudio } from './src/services/native';
import { useApp } from './src/store/app';
import { useAuth } from './src/store/auth';
import { useTheme } from './src/theme';

export default function App() {
  const t = useTheme();
  const hydrated = useApp(s => s.hydrated);

  useEffect(() => {
    useApp.getState().hydrate();
    useAuth.getState().load();
    NativeAudio.clearTemp().catch(() => undefined); // remove stale temporary recordings
  }, []);

  useEffect(() => {
    if (!hydrated) return;
    return startConnectionMonitor();
  }, [hydrated]);

  return (
    <SafeAreaProvider>
      <StatusBar barStyle={t.dark ? 'light-content' : 'dark-content'} />
      <RootNavigator />
    </SafeAreaProvider>
  );
}
