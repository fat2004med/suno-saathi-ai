import React, { useEffect, useRef, useState } from 'react';
import { FlatList, KeyboardAvoidingView, Pressable, Text, TextInput, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { Auth } from '../api/endpoints';
import { ReminderConfirm } from '../components/ReminderConfirm';
import { Banner, Button, Chip, Row, T } from '../components/ui';
import { ConnectionBadge, MessageBubble, MicButton, Waveform } from '../components/voice';
import { useAssistantConversation } from '../services/assistant';
import { isServerReachable } from '../services/connection';
import { repeatLast, speakReply, stopSpeaking, usePlayer } from '../services/player';
import { useVoiceInput } from '../services/voiceInput';
import { useApp } from '../store/app';
import { useAuth } from '../store/auth';
import { useTheme } from '../theme';

export function AssistantChatScreen({ navigation, route }: any) {
  const t = useTheme();
  const app = useApp();
  const user = useAuth(s => s.user);
  const conv = useAssistantConversation(route?.params?.conversationId);
  const [input, setInput] = useState('');
  const listRef = useRef<FlatList>(null);
  const speaking = usePlayer(s => s.speaking);
  const voice = useVoiceInput({ lang: app.language, onFinal: text => conv.send(text) });

  useEffect(() => {
    if (route?.params?.conversationId) conv.loadHistory(route.params.conversationId).catch(e => conv.setError(String(e?.message || e)));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [route?.params?.conversationId]);

  useEffect(() => {
    setTimeout(() => listRef.current?.scrollToEnd({ animated: true }), 100);
  }, [conv.messages.length, conv.pendingReminder]);

  const setVoice = (v: 'female' | 'male') => {
    app.set({ assistantVoice: v });
    if (user && isServerReachable()) Auth.patchSettings({ assistant_voice: v }).catch(() => undefined);
  };

  return (
    <SafeAreaView edges={['bottom']} style={{ flex: 1, backgroundColor: t.colors.bg }}>
      <KeyboardAvoidingView behavior="height" style={{ flex: 1 }}>
        <View style={{ paddingHorizontal: 12, paddingTop: 8, gap: 8 }}>
          <Row style={{ justifyContent: 'space-between' }}>
            <ConnectionBadge />
            <Row>
              <Chip label="♀ Female" selected={app.assistantVoice === 'female'} onPress={() => setVoice('female')} />
              <Chip label="♂ Male" selected={app.assistantVoice === 'male'} onPress={() => setVoice('male')} />
            </Row>
          </Row>
          {conv.error ? <Banner tone="error" text={conv.error} action="Dismiss" onAction={() => conv.setError(null)} /> : null}
          {voice.error ? <Banner tone="warn" text={voice.error} action="OK" onAction={() => voice.setError(null)} /> : null}
        </View>
        <FlatList
          ref={listRef}
          data={conv.messages}
          keyExtractor={m => m.id}
          contentContainerStyle={{ padding: 12, flexGrow: 1 }}
          renderItem={({ item }) => <MessageBubble m={item} onPlay={(a, text) => speakReply(text, a)} />}
          ListEmptyComponent={
            <View style={{ padding: 16, gap: 8 }}>
              <T size="h3">Kuch bhi poochein…</T>
              {['Assalam o Alaikum, mujhe aaj ka schedule batao.', 'Kal subah 8 baje mujhe reminder dena.', 'Main aaj thori pareshan hoon, mujh se baat karo.', 'Explain photosynthesis in simple Urdu.'].map(s => (
                <Pressable key={s} onPress={() => conv.send(s)} style={{ padding: 12, borderRadius: 12, borderWidth: 1, borderColor: t.colors.border, backgroundColor: t.colors.surface }}>
                  <Text style={{ color: t.colors.text }}>{s}</Text>
                </Pressable>
              ))}
            </View>
          }
          ListFooterComponent={
            <View style={{ gap: 8 }}>
              {conv.sending ? <T muted size="small">Saathi soch rahi hai…</T> : null}
              {conv.pendingReminder ? (
                <ReminderConfirm
                  data={conv.pendingReminder.data as any}
                  onDone={msg => {
                    conv.setPendingReminder(null);
                    conv.push(conv.localMsg('notice', msg));
                  }}
                  onEdit={() => {
                    const d = conv.pendingReminder!.data;
                    conv.setPendingReminder(null);
                    navigation.navigate('ReminderCreate', { title: d.title, due_at: d.due_at, recurrence: d.recurrence });
                  }}
                />
              ) : null}
            </View>
          }
        />
        {voice.state !== 'idle' ? (
          <View style={{ paddingHorizontal: 12 }}>
            <Waveform level={voice.level} active={voice.state === 'listening'} height={32} />
            <T center muted size="small">{voice.state === 'processing' ? 'Samajh rahi hoon…' : voice.partial || 'Listening… tap ■ to finish'}</T>
          </View>
        ) : null}
        <Row style={{ paddingHorizontal: 12, justifyContent: 'center' }}>
          {speaking ? <Button small variant="danger" title="Stop speaking" onPress={stopSpeaking} /> : null}
          <Button small variant="ghost" title="Repeat" onPress={repeatLast} />
          <Button small variant="ghost" title="Clear" onPress={conv.clear} />
          <Button small variant="ghost" title="History" onPress={() => navigation.navigate('ConversationHistory', { kind: 'assistant' })} />
        </Row>
        <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8, padding: 12 }}>
          <TextInput
            value={input}
            onChangeText={setInput}
            placeholder="Yahan likhein… / Type here"
            placeholderTextColor={t.colors.textMuted}
            multiline
            style={{ flex: 1, maxHeight: 120, minHeight: 48, borderRadius: 24, paddingHorizontal: 16, paddingVertical: 10, backgroundColor: t.colors.surface, color: t.colors.text, borderWidth: 1, borderColor: t.colors.border, fontSize: 16 }}
            accessibilityLabel="Message"
          />
          {input.trim() ? (
            <Button
              title="Send"
              onPress={() => {
                conv.send(input);
                setInput('');
              }}
              loading={conv.sending}
            />
          ) : (
            <MicButton size={52} state={voice.state} onStart={voice.start} onStop={voice.stop} />
          )}
        </View>
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
}
