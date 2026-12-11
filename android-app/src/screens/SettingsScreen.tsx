import React, { useEffect, useState } from 'react';
import { Alert } from 'react-native';
import { errorMessage } from '../api/client';
import { Auth } from '../api/endpoints';
import { Banner, Button, Card, ChipRow, Field, Row, Screen, Section, T, ToggleRow } from '../components/ui';
import { ConnectionBadge } from '../components/voice';
import { clearUserCache } from '../services/cache';
import { checkConnection, isServerReachable } from '../services/connection';
import { useReminders } from '../services/reminders';
import { useApp } from '../store/app';
import { useAuth } from '../store/auth';
import type { Lang, UserSettings } from '../types';

export function SettingsScreen({ navigation }: any) {
  const app = useApp();
  const user = useAuth(s => s.user);
  const [server, setServer] = useState(app.serverUrl);
  const [remote, setRemote] = useState<UserSettings | null>(null);
  const [name, setName] = useState(user?.display_name || '');
  const [err, setErr] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(null);

  useEffect(() => {
    if (user && isServerReachable()) Auth.settings().then(setRemote).catch(() => undefined);
  }, [user, app.connection]);

  const patchRemote = async (p: Partial<UserSettings>) => {
    if (!user) return;
    try {
      setRemote(await Auth.patchSettings(p));
    } catch (e) {
      setErr(errorMessage(e));
    }
  };

  const setLang = (l: Lang) => {
    app.set({ language: l });
    patchRemote({ preferred_language: l });
  };

  const signOut = () =>
    Alert.alert('Sign out?', 'Local reminders stay on this phone.', [
      { text: 'Cancel', style: 'cancel' },
      { text: 'Sign out', onPress: async () => {
        await Auth.logout().catch(() => undefined);
        await useAuth.getState().clear();
        app.set({ guest: false });
        navigation.reset({ index: 0, routes: [{ name: 'Login' }] });
      } },
    ]);

  return (
    <Screen>
      {err ? <Banner tone="error" text={err} action="OK" onAction={() => setErr(null)} /> : null}
      {info ? <Banner text={info} /> : null}

      <Section title="Account" />
      {user ? (
        <Card>
          <T bold>{user.email}</T>
          <Field label="Display name" value={name} onChangeText={setName} />
          <Row>
            <Button small title="Save name" onPress={async () => {
              try {
                useAuth.getState().setUser(await Auth.updateMe(name.trim()));
                setInfo('Name updated.');
              } catch (e) {
                setErr(errorMessage(e));
              }
            }} />
            <Button small variant="ghost" title="Sign out" onPress={signOut} />
          </Row>
        </Card>
      ) : (
        <Card>
          <T>Guest mode (offline basics only).</T>
          <Button small title="Sign in / create account" onPress={() => navigation.navigate('Login')} />
        </Card>
      )}

      <Section title="Language & voice" />
      <Card>
        <T bold>Preferred language</T>
        <ChipRow options={[{ label: 'اردو', value: 'ur' }, { label: 'Roman Urdu', value: 'roman_ur' }, { label: 'English', value: 'en' }, { label: 'Punjabi', value: 'pa' }]} value={app.language} onChange={setLang} />
        <T bold>Assistant voice</T>
        <ChipRow options={[{ label: 'Female (Uzma)', value: 'female' }, { label: 'Male (Asad)', value: 'male' }]} value={app.assistantVoice} onChange={v => { app.set({ assistantVoice: v }); patchRemote({ assistant_voice: v }); }} />
        <T bold>Speaking speed</T>
        <ChipRow options={[{ label: 'Slow', value: '0.8' }, { label: 'Normal', value: '1' }, { label: 'Fast', value: '1.2' }]} value={String(app.speechRate)} onChange={v => { app.set({ speechRate: Number(v) }); patchRemote({ speech_rate: Number(v) }); }} />
        <ToggleRow title="Speak replies automatically" value={app.autoSpeak} onChange={v => app.set({ autoSpeak: v })} />
        <ToggleRow title="Always use the phone's built-in voice" desc="Saves data; works offline. Loved-one voices are never replaced silently." value={app.preferDeviceVoice} onChange={v => app.set({ preferDeviceVoice: v })} />
        <Field label="Wake phrase (hands-free mode)" value={app.wakePhrase} onChangeText={v => app.set({ wakePhrase: v.toLowerCase() })} hint='Default "suno saathi". Hands-free mode is turned on from the Voice Assistant screen.' />
      </Card>

      {user && remote ? (
        <>
          <Section title="Conversation" />
          <Card>
            <T bold>Response style</T>
            <ChipRow options={[{ label: 'Warm', value: 'warm' }, { label: 'Concise', value: 'concise' }, { label: 'Detailed', value: 'detailed' }]} value={remote.response_style} onChange={v => patchRemote({ response_style: v })} />
            <ToggleRow title="Emotional tone adaptation" desc="Adapts tone to signals in your words (never certain; never from voice alone)." value={remote.emotional_analysis_enabled} onChange={v => patchRemote({ emotional_analysis_enabled: v })} />
            <ToggleRow title="Save conversation history" value={remote.save_conversations} onChange={v => patchRemote({ save_conversations: v })} />
            <ToggleRow title="Let the assistant use my notes as memory" value={remote.conversation_memory_enabled} onChange={v => patchRemote({ conversation_memory_enabled: v })} />
            <ToggleRow title="Allow my voice samples to be used for model training" desc="Off by default. Nothing is used for training unless you turn this on." value={remote.training_consent} onChange={v => patchRemote({ training_consent: v })} />
          </Card>
        </>
      ) : null}

      <Section title="Appearance" />
      <Card>
        <ChipRow options={[{ label: 'System', value: 'system' }, { label: 'Light', value: 'light' }, { label: 'Dark', value: 'dark' }]} value={app.theme} onChange={v => { app.set({ theme: v }); patchRemote({ theme: v }); }} />
      </Card>

      <Section title="Server" right={<ConnectionBadge />} />
      <Card>
        <Field label="Server address" value={server} onChangeText={setServer} autoCapitalize="none" keyboardType="url" hint="USB + adb reverse: http://localhost:8000 · Wi-Fi: http://<laptop-ip>:8000 · Internet: https://…" />
        {/^http:\/\//.test(server) && !/localhost|127\.0\.0\.1|192\.168\.|10\.|172\.(1[6-9]|2\d|3[01])\./.test(server) ? (
          <Banner tone="warn" text="This is an unencrypted internet address. Use https:// for servers outside your home network." />
        ) : null}
        <Button small title="Save & test" onPress={async () => { app.set({ serverUrl: server.trim() }); await checkConnection(); }} />
        {app.status ? (
          <T size="tiny" muted>
            AI: {app.status.llm.name}{app.status.llm.is_test_mode ? ' (test mode)' : ''} · Speech-to-text: {app.status.stt.configured ? app.status.stt.name : 'phone'} · Voice: {app.status.tts.name} · Cloning: {app.status.clone.name}
          </T>
        ) : app.lastError ? <T size="tiny" muted>{app.lastError}</T> : null}
      </Card>

      <Section title="More" />
      <Row>
        <Button variant="secondary" title="Privacy center" onPress={() => navigation.navigate('PrivacyCenter')} />
        <Button variant="secondary" title="Notes" onPress={() => navigation.navigate('Notes')} />
        <Button variant="secondary" title="Offline mode" onPress={() => navigation.navigate('OfflineMode')} />
        <Button variant="secondary" title="Help & about" onPress={() => navigation.navigate('HelpAbout')} />
      </Row>
      <Button small variant="ghost" title="Clear offline cache on this phone" onPress={async () => { await clearUserCache(); setInfo('Offline cache cleared.'); }} />
      <Button small variant="ghost" title="Reload reminders" onPress={() => useReminders.getState().load()} />
    </Screen>
  );
}
