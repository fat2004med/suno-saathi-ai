import React, { useState } from 'react';
import { View } from 'react-native';
import { Banner, Button, ChipRow, Field, Screen, T } from '../components/ui';
import type { ScreenProps } from '../navigation/types';
import { checkConnection } from '../services/connection';
import { useApp } from '../store/app';
import { useTheme } from '../theme';
import type { Lang } from '../types';

const PAGES = [
  {
    title: 'Assalam o Alaikum 👋',
    ur: 'سنو ساتھی آپ کی اردو بولنے والی AI معاون ہے۔',
    body: 'Talk naturally in Urdu, Roman Urdu or English. Ask questions, get explanations, set reminders and keep notes — by voice or text.',
  },
  {
    title: 'Apno Se Baat',
    ur: 'اپنوں کی آوازوں کی یادیں محفوظ رکھیں۔',
    body: 'Keep original recordings of your loved ones safe. With proper consent you can also create an AI voice profile and have clearly-labelled AI-simulated conversations.',
  },
  {
    title: 'Honest & private',
    ur: 'AI کبھی اصل شخص ہونے کا دعویٰ نہیں کرتی۔',
    body: 'Every generated voice is labelled as AI. Voices are only created with consent. Your recordings stay private on your own server and you can delete everything at any time.',
  },
];

export function OnboardingScreen({ navigation }: ScreenProps<'Onboarding'>) {
  const t = useTheme();
  const app = useApp();
  const [page, setPage] = useState(0);
  const [server, setServer] = useState(app.serverUrl);
  const [lang, setLang] = useState<Lang>(app.language);
  const [checking, setChecking] = useState(false);

  const finish = async (to: 'Login' | 'Register' | 'Main') => {
    app.set({ serverUrl: server.trim(), language: lang, onboarded: true, guest: to === 'Main' });
    navigation.replace(to);
  };

  if (page < PAGES.length) {
    const p = PAGES[page];
    return (
      <Screen>
        <View style={{ height: 160, borderRadius: t.radius.lg, backgroundColor: t.colors.primary, alignItems: 'center', justifyContent: 'center', marginTop: 24 }}>
          <T size="h1" style={{ color: '#fff' }}>{['🎙', '♡', '🔒'][page]}</T>
        </View>
        <T size="h1">{p.title}</T>
        <T size="h3">{p.ur}</T>
        <T muted>{p.body}</T>
        <View style={{ flexDirection: 'row', gap: 6, justifyContent: 'center', marginVertical: 8 }}>
          {PAGES.concat([PAGES[0]]).map((_, i) => (
            <View key={i} style={{ width: i === page ? 22 : 8, height: 8, borderRadius: 4, backgroundColor: i === page ? t.colors.primary : t.colors.border }} />
          ))}
        </View>
        <Button title="Next" onPress={() => setPage(page + 1)} />
        <Button title="Skip" variant="ghost" onPress={() => setPage(PAGES.length)} />
      </Screen>
    );
  }

  const status = app.connection;
  return (
    <Screen>
      <T size="h2">Get started</T>
      <T bold>Preferred language</T>
      <ChipRow
        options={[{ label: 'اردو', value: 'ur' }, { label: 'Roman Urdu', value: 'roman_ur' }, { label: 'English', value: 'en' }]}
        value={lang}
        onChange={setLang}
      />
      <Field
        label="Server address"
        value={server}
        onChangeText={setServer}
        autoCapitalize="none"
        keyboardType="url"
        hint="USB: keep http://localhost:8000 (start_android.ps1 sets this up). Wi-Fi/APK: use your laptop's address, e.g. http://192.168.1.10:8000"
      />
      <Button
        title="Test connection"
        variant="secondary"
        loading={checking}
        onPress={async () => {
          setChecking(true);
          app.set({ serverUrl: server.trim() });
          await checkConnection();
          setChecking(false);
        }}
      />
      {status === 'online' ? <Banner text="Connected to your Suno Saathi server." /> : null}
      {status === 'ai_unavailable' ? <Banner tone="warn" text="Connected. The server is in TEST MODE (no AI key configured) — replies will be basic until you add a free key." /> : null}
      {status === 'offline' ? <Banner tone="warn" text="Server not reachable. You can still use guest mode offline, or check the address and that the backend is running." /> : null}
      <Button title="Create account" onPress={() => finish('Register')} />
      <Button title="I already have an account" variant="secondary" onPress={() => finish('Login')} />
      <Button title="Continue as guest (offline basics)" variant="ghost" onPress={() => finish('Main')} />
      <T size="small" muted>
        Guest mode works without an account: offline commands, local reminders and notes. Voice Studio, Apno Se Baat and online AI need an account on your server.
      </T>
    </Screen>
  );
}
