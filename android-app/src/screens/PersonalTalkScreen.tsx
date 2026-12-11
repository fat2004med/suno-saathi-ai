import React, { useEffect, useRef, useState } from 'react';
import { Alert, FlatList, KeyboardAvoidingView, TextInput, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { ApiError, errorMessage } from '../api/client';
import { Conversations, Profiles, Speech } from '../api/endpoints';
import { Avatar, Banner, Button, Loading, Row, T } from '../components/ui';
import { AISimulationBanner, MessageBubble, MicButton, Waveform } from '../components/voice';
import type { ScreenProps } from '../navigation/types';
import { localMsg } from '../services/assistant';
import { isServerReachable } from '../services/connection';
import { repeatLast, speakReply, speakWithDevice, stopSpeaking, usePlayer } from '../services/player';
import { useVoiceInput } from '../services/voiceInput';
import { useApp } from '../store/app';
import { useTheme } from '../theme';
import type { Message, VoiceProfile } from '../types';
import { crisisText, isCrisis } from '../utils/safety';

export function PersonalTalkScreen({ navigation, route }: ScreenProps<'PersonalTalk'>) {
  const t = useTheme();
  const { profileId } = route.params;
  const autoSpeak = useApp(s => s.autoSpeak);
  const [profile, setProfile] = useState<VoiceProfile | null>(null);
  const [convId, setConvId] = useState<string | undefined>(route.params.conversationId);
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState('');
  const [sending, setSending] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [ended, setEnded] = useState(false);
  const listRef = useRef<FlatList>(null);
  const speaking = usePlayer(s => s.speaking);

  const send = async (raw: string) => {
    const text = raw.trim();
    if (!text || !convId || sending) return;
    setErr(null);
    // Safety works even offline: never continue a role-play during a crisis.
    if (!isServerReachable()) {
      if (isCrisis(text)) {
        const reply = localMsg('assistant', crisisText(profile?.language || 'roman_ur'), { safety_flag: 'crisis' });
        setMessages(m => [...m, localMsg('user', text), reply]);
        speakWithDevice(reply.text);
        return;
      }
      setErr('Personal Talk needs a connection to your Suno Saathi server. Original recordings you downloaded are still available in Memories.');
      return;
    }
    setSending(true);
    try {
      // Text first, then the voice (so replies appear without waiting for audio).
      const turn = await Conversations.send(convId, text, false);
      const notices = turn.notices.map(n => localMsg('notice', n));
      const reply = { ...turn.reply, audio: null, aiLabel: turn.ai_label };
      setMessages(m => [...m, turn.user_message, ...notices, reply]);
      if (autoSpeak) {
        const crisis = turn.reply.safety_flag === 'crisis'; // safety replies never use the loved one's voice
        Speech.speak(reply.text, crisis ? null : profileId, crisis ? 'assistant' : 'personal_talk', reply.language as any)
          .then(audio => {
            setMessages(m => m.map(x => (x.id === reply.id ? { ...x, audio } : x)));
            speakReply(reply.text, audio, reply.language);
          })
          .catch(e => {
            if (crisis) speakWithDevice(reply.text, reply.language);
            else setMessages(m => [...m, localMsg('notice', `Voice unavailable: ${errorMessage(e)} (showing text only).`)]);
          });
      }
    } catch (e) {
      setErr(e instanceof ApiError && e.code === 'conversation_ended' ? 'This conversation has ended.' : errorMessage(e));
    } finally {
      setSending(false);
    }
  };

  const voice = useVoiceInput({ lang: profile?.language || 'ur', onFinal: send });

  useEffect(() => {
    (async () => {
      try {
        const p = await Profiles.get(profileId);
        setProfile(p);
        navigation.setOptions({ title: p.display_name });
        if (route.params.conversationId) {
          const c = await Conversations.get(route.params.conversationId);
          setMessages(c.messages || []);
          setEnded(!!c.ended_at);
        } else {
          const c = await Conversations.create('personal_talk', profileId);
          setConvId(c.id);
        }
      } catch (e) {
        setErr(errorMessage(e));
      }
    })();
    return () => {
      stopSpeaking();
    };
  }, [profileId, route.params.conversationId, navigation]);

  useEffect(() => {
    setTimeout(() => listRef.current?.scrollToEnd({ animated: true }), 100);
  }, [messages.length]);

  const end = () =>
    Alert.alert('End conversation?', 'You can read it later in Conversation history (if saving is on).', [
      { text: 'Continue talking', style: 'cancel' },
      { text: 'End', onPress: async () => {
        await stopSpeaking();
        if (convId) await Conversations.end(convId).catch(() => undefined);
        setEnded(true);
        navigation.goBack();
      } },
    ]);

  if (!profile && !err) return <Loading text="Opening Personal Talk…" />;
  return (
    <SafeAreaView edges={['bottom']} style={{ flex: 1, backgroundColor: t.colors.bg }}>
      <KeyboardAvoidingView behavior="height" style={{ flex: 1 }}>
        <View style={{ padding: 12, gap: 8 }}>
          {profile ? (
            <Row>
              <Avatar profileId={profile.id} name={profile.display_name} hasPhoto={profile.has_photo} size={48} />
              <View style={{ flex: 1 }}>
                <T bold>{profile.display_name}</T>
                <T size="small" muted>{profile.provider === 'test' ? 'Test voice — not a clone' : 'AI voice from authorized recordings'}</T>
              </View>
              <Button small variant="ghost" title="Change" onPress={() => navigation.replace('LovedOnesList')} />
            </Row>
          ) : null}
          {profile ? <AISimulationBanner name={profile.display_name} /> : null}
          {err ? <Banner tone="error" text={err} action="OK" onAction={() => setErr(null)} /> : null}
          {voice.error ? <Banner tone="warn" text={voice.error} action="OK" onAction={() => voice.setError(null)} /> : null}
        </View>
        <FlatList
          ref={listRef}
          data={messages}
          keyExtractor={m => m.id}
          contentContainerStyle={{ paddingHorizontal: 12, flexGrow: 1 }}
          renderItem={({ item }) => <MessageBubble m={item} profileName={item.safety_flag ? undefined : profile?.display_name} onPlay={(a, text) => (a ? speakReply(text, a) : undefined)} />}
          ListEmptyComponent={<T muted center style={{ marginTop: 24 }}>Say something, for example: "{profile?.relationship_label || 'Mama'}, aaj mera dil bohat udaas hai."</T>}
          ListFooterComponent={sending ? <T muted size="small">…</T> : undefined}
        />
        <View style={{ paddingHorizontal: 12 }}>
          <Waveform level={speaking ? 0.45 : voice.level} active={voice.state === 'listening' || speaking} height={36} />
          {voice.partial ? <T center muted size="small">{voice.partial}</T> : null}
        </View>
        <Row style={{ justifyContent: 'center', paddingHorizontal: 12 }}>
          <Button small variant={speaking ? 'danger' : 'ghost'} title="Stop" onPress={stopSpeaking} />
          <Button small variant="ghost" title="Repeat" onPress={repeatLast} />
          <Button small variant="ghost" title="End conversation" onPress={end} />
        </Row>
        <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8, padding: 12 }}>
          <TextInput
            value={input}
            onChangeText={setInput}
            editable={!ended}
            placeholder={ended ? 'Conversation ended' : 'Type a message…'}
            placeholderTextColor={t.colors.textMuted}
            multiline
            style={{ flex: 1, maxHeight: 110, minHeight: 48, borderRadius: 24, paddingHorizontal: 16, paddingVertical: 10, backgroundColor: t.colors.surface, color: t.colors.text, borderWidth: 1, borderColor: t.colors.border, fontSize: 16 }}
          />
          {input.trim() ? (
            <Button title="Send" loading={sending} onPress={() => { send(input); setInput(''); }} />
          ) : (
            <MicButton size={52} state={sending ? 'processing' : voice.state} onStart={voice.start} onStop={voice.stop} />
          )}
        </View>
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
}
