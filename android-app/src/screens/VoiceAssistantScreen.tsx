import React, { useCallback, useEffect, useRef, useState } from 'react';
import { ScrollView, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { ReminderConfirm } from '../components/ReminderConfirm';
import { Banner, Button, Card, Row, T, ToggleRow } from '../components/ui';
import { ConnectionBadge, MicButton, Waveform } from '../components/voice';
import type { ScreenProps } from '../navigation/types';
import { useAssistantConversation } from '../services/assistant';
import { ensureMicPermission, NativeSpeech } from '../services/native';
import { repeatLast, stopSpeaking, usePlayer } from '../services/player';
import { useVoiceInput } from '../services/voiceInput';
import { useApp } from '../store/app';
import { useTheme } from '../theme';

/**
 * Full-screen voice mode. Optional hands-free mode listens for the wake phrase
 * using the phone's on-device recognizer while a visible notification is shown.
 */
export function VoiceAssistantScreen({ navigation }: ScreenProps<'VoiceAssistant'>) {
  const t = useTheme();
  const app = useApp();
  const conv = useAssistantConversation();
  const speaking = usePlayer(s => s.speaking);
  const voice = useVoiceInput({ lang: app.language, onFinal: text => conv.send(text) });
  const [handsFree, setHandsFree] = useState(false);
  const [hfInfo, setHfInfo] = useState<string | null>(null);
  const hfRef = useRef(false);

  const last = [...conv.messages].reverse().find(m => m.role === 'assistant');
  const lastUser = [...conv.messages].reverse().find(m => m.role === 'user');

  // ---- hands-free wake phrase loop (on-device recognizer; nothing is uploaded until the phrase is heard)
  const listenForWake = useCallback(async () => {
    if (!hfRef.current) return;
    try {
      await NativeSpeech.startListening(app.language, true);
    } catch (e: any) {
      setHfInfo(e?.message || 'Hands-free listening is not available on this phone. Use tap-to-talk.');
      hfRef.current = false;
      setHandsFree(false);
      NativeSpeech.stopHandsFree().catch(() => undefined);
    }
  }, [app.language]);

  useEffect(() => {
    const sub = NativeSpeech.onEvent(e => {
      if (!hfRef.current || voice.state !== 'idle') return;
      if (e.type === 'result') {
        const text = (e.value || '').toLowerCase();
        const phrase = app.wakePhrase.toLowerCase();
        const idx = text.indexOf(phrase) >= 0 ? text.indexOf(phrase) : text.indexOf('saathi');
        if (idx >= 0) {
          const command = text.slice(idx).replace(phrase, '').replace('saathi', '').trim();
          if (command.length > 2) conv.send(command);
          else setTimeout(() => voice.start(), 300);
        }
        setTimeout(listenForWake, 1200);
      } else if (e.type === 'error') {
        setTimeout(listenForWake, e.value === 'busy' ? 1500 : 600);
      }
    });
    const stopSub = NativeSpeech.onHandsFreeStopped(() => {
      hfRef.current = false;
      setHandsFree(false);
      NativeSpeech.cancelListening().catch(() => undefined);
    });
    return () => {
      sub.remove();
      stopSub.remove();
    };
  }, [app.wakePhrase, conv, listenForWake, voice]);

  useEffect(() => () => {
    if (hfRef.current) {
      hfRef.current = false;
      NativeSpeech.cancelListening().catch(() => undefined);
      NativeSpeech.stopHandsFree().catch(() => undefined);
    }
  }, []);

  const toggleHandsFree = async (on: boolean) => {
    setHfInfo(null);
    if (on) {
      if (!(await ensureMicPermission())) return setHfInfo('Microphone permission is required for hands-free mode.');
      try {
        await NativeSpeech.startHandsFree();
      } catch (e: any) {
        return setHfInfo(e?.message || 'Could not start hands-free mode.');
      }
      hfRef.current = true;
      setHandsFree(true);
      listenForWake();
    } else {
      hfRef.current = false;
      setHandsFree(false);
      await NativeSpeech.cancelListening().catch(() => undefined);
      await NativeSpeech.stopHandsFree().catch(() => undefined);
    }
  };

  return (
    <SafeAreaView edges={['bottom']} style={{ flex: 1, backgroundColor: t.colors.bg }}>
      <ScrollView contentContainerStyle={{ padding: 16, gap: 14, flexGrow: 1 }}>
        <Row style={{ justifyContent: 'space-between' }}>
          <ConnectionBadge />
          <Button small variant="ghost" title="Text chat" onPress={() => navigation.navigate('AssistantChat')} />
        </Row>
        {conv.error ? <Banner tone="error" text={conv.error} /> : null}
        {voice.error ? <Banner tone="warn" text={voice.error} /> : null}
        {hfInfo ? <Banner tone="warn" text={hfInfo} /> : null}

        <View style={{ alignItems: 'center', gap: 16, marginTop: 24 }}>
          <T size="h2" center>
            {voice.state === 'listening' ? 'Sun rahi hoon…' : voice.state === 'processing' || conv.sending ? 'Soch rahi hoon…' : speaking ? 'Bol rahi hoon…' : 'Bolne ke liye mic dabayein'}
          </T>
          <Waveform level={speaking ? 0.5 : voice.level} active={voice.state === 'listening' || speaking} height={64} />
          <MicButton size={96} state={conv.sending ? 'processing' : voice.state} onStart={voice.start} onStop={voice.stop} />
          <T muted size="small" center>Tap to talk · or hold, speak, and release</T>
        </View>

        {voice.partial ? <T center muted>{voice.partial}</T> : null}
        {lastUser ? <Card><T size="small" muted>You said</T><T>{lastUser.text}</T></Card> : null}
        {last ? (
          <Card>
            <T size="small" muted>{last.local ? 'Offline assistant' : 'AI assistant'}</T>
            <T>{last.text}</T>
          </Card>
        ) : null}
        {conv.pendingReminder ? (
          <ReminderConfirm
            data={conv.pendingReminder.data as any}
            onDone={msg => {
              conv.setPendingReminder(null);
              conv.push(conv.localMsg('assistant', msg));
            }}
            onEdit={() => navigation.navigate('ReminderCreate', { ...(conv.pendingReminder!.data as any) })}
          />
        ) : null}

        <Row style={{ justifyContent: 'center' }}>
          <Button small variant={speaking ? 'danger' : 'ghost'} title="Stop" onPress={async () => { await stopSpeaking(); await voice.cancel(); }} />
          <Button small variant="ghost" title="Repeat" onPress={repeatLast} />
          <Button small variant="ghost" title="Clear" onPress={conv.clear} />
        </Row>

        <Card>
          <ToggleRow
            title="Hands-free mode"
            desc={`Say "${app.wakePhrase}" then your request. Shows a notification with a Stop button while the microphone is on. Uses the phone's recognizer; battery use is higher.`}
            value={handsFree}
            onChange={toggleHandsFree}
          />
        </Card>
      </ScrollView>
    </SafeAreaView>
  );
}
