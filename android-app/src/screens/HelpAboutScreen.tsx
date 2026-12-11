import React from 'react';
import { Linking } from 'react-native';
import { Button, Card, Screen, Section, T } from '../components/ui';
import { useApp } from '../store/app';
import { HELPLINES } from '../utils/safety';

export function HelpAboutScreen() {
  const status = useApp(s => s.status);
  return (
    <Screen>
      <T size="h2">Suno Saathi AI</T>
      <T muted>Version 1.0.0 · Server {status?.version || 'not connected'}</T>

      <Section title="Getting started" />
      <Card>
        <T size="small">1. On your laptop run scripts\start_backend.ps1.</T>
        <T size="small">2. Connect the phone with USB and run scripts\start_android.ps1 (or install the APK and set the server address to your laptop's Wi-Fi IP).</T>
        <T size="small">3. Create an account, then talk to the assistant.</T>
      </Card>

      <Section title="Add free AI (recommended)" />
      <Card>
        <T size="small">Without a key the server runs in TEST MODE (basic replies). For real conversations and Whisper speech recognition, create a free Groq key at console.groq.com and put it in backend\.env as LLM_API_KEY, set LLM_PROVIDER=openai_compatible and STT_PROVIDER=openai_compatible, then restart the backend. Free tiers have daily limits.</T>
      </Card>

      <Section title="Voice cloning setup" />
      <Card>
        <T size="small">Default is TEST MODE: the whole Voice Studio workflow works, but speech uses a standard voice labelled "not a clone". For real cloning set CLONE_PROVIDER in backend\.env to http_endpoint (your own GPU server, e.g. free Colab — see scripts\voice_server), gradio_space (experimental public demo) or elevenlabs (paid). Open-source cloning engines have limited Urdu quality today.</T>
      </Card>

      <Section title="Honesty & safety" />
      <Card>
        <T size="small">• AI-simulated conversations are not the real person and never claim to be.</T>
        <T size="small">• The AI only uses information you provide; it does not invent memories.</T>
        <T size="small">• Voices are created only with consent, and you can revoke consent at any time.</T>
        <T size="small">• This app is not a counsellor or emergency service.</T>
      </Card>

      <Section title="If you need help now (Pakistan)" />
      <Card>
        {HELPLINES.map(([n, num]) => (
          <Button key={num} small variant="ghost" title={`${n}: ${num}`} onPress={() => Linking.openURL(`tel:${num.replace(/[^\d]/g, '')}`)} />
        ))}
      </Card>

      <Section title="Open-source credits" />
      <Card>
        <T size="tiny" muted>React Native, React Navigation, Zustand, FastAPI, SQLAlchemy, PyAV/FFmpeg, edge-tts, Whisper (via provider), F5-TTS (optional self-hosted). See docs/ARCHITECTURE.md for licences and limitations.</T>
      </Card>
    </Screen>
  );
}
