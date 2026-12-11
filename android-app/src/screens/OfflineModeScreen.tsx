import React from 'react';
import { Button, Card, Screen, Section, T } from '../components/ui';
import { ConnectionBadge } from '../components/voice';
import type { ScreenProps } from '../navigation/types';
import { checkConnection } from '../services/connection';
import { useApp } from '../store/app';

const OFFLINE = [
  'Open the app and navigate',
  'View saved voice profiles and their details',
  'Play original recordings you downloaded',
  'View saved conversations',
  'Create, edit and receive reminders (alarms fire without internet)',
  'Write and read notes',
  'Basic commands: time, date, calculations, reminders, notes, "voice studio kholo"',
  "Voice input with the phone's recognizer (if the offline language pack is installed)",
  "Speech output with the phone's built-in voice",
  'Safety: crisis helplines are always shown',
];
const ONLINE = [
  'Advanced speech recognition (Whisper on your server)',
  'AI conversations (language model)',
  'Neural Urdu voices and cloned voices',
  'Voice profile processing',
  'Personal Talk and advanced emotional responses',
];

export function OfflineModeScreen({ navigation }: ScreenProps<'OfflineMode'>) {
  const connection = useApp(s => s.connection);
  const lastError = useApp(s => s.lastError);
  return (
    <Screen>
      <Card>
        <ConnectionBadge />
        <T size="small" muted>{connection === 'online' ? 'Everything is available.' : lastError || ''}</T>
        <Button small variant="secondary" title="Check again" onPress={checkConnection} />
      </Card>
      <Section title="Works offline" />
      <Card>{OFFLINE.map(x => <T key={x} size="small">✓ {x}</T>)}</Card>
      <Section title="Needs your server / internet" />
      <Card>{ONLINE.map(x => <T key={x} size="small">☁ {x}</T>)}</Card>
      <T size="small" muted>Tip: in Android Settings → Google → Voice/Speech → Offline speech recognition, download Urdu or English for better offline voice input.</T>
      <Button title="Open assistant" onPress={() => navigation.navigate('VoiceAssistant')} />
    </Screen>
  );
}
