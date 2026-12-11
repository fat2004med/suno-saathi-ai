/**
 * Shared conversation logic for the text chat and the voice assistant screens.
 * Online: backend pipeline (LLM + TTS). Offline / guest: on-phone assistant.
 */
import { useCallback, useRef, useState } from 'react';
import { ApiError, errorMessage } from '../api/client';
import { Conversations, Speech } from '../api/endpoints';
import { navigateToTarget } from '../navigation/navRef';
import { useApp } from '../store/app';
import { useAuth } from '../store/auth';
import type { IntentResult, Message } from '../types';
import { uid } from '../utils/format';
import { isServerReachable } from './connection';
import { respondOffline } from './offlineAssistant';
import { speakReply, speakWithDevice } from './player';

const localMsg = (role: Message['role'], text: string, extra: Partial<Message> = {}): Message => ({
  id: uid('m'), role, text, language: '', emotion: null, safety_flag: null, is_ai_generated: role === 'assistant',
  provider: 'local', created_at: new Date().toISOString(), local: true, ...extra,
});

export function useAssistantConversation(initialId?: string) {
  const [conversationId, setConversationId] = useState<string | undefined>(initialId);
  const [messages, setMessages] = useState<Message[]>([]);
  const [sending, setSending] = useState(false);
  const [pendingReminder, setPendingReminder] = useState<IntentResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const convRef = useRef(initialId);

  const push = useCallback((...m: Message[]) => setMessages(prev => [...prev, ...m]), []);

  const loadHistory = useCallback(async (id: string) => {
    const c = await Conversations.get(id);
    convRef.current = id;
    setConversationId(id);
    setMessages(c.messages || []);
  }, []);

  const handleIntent = (intent: IntentResult | null) => {
    if (!intent) return;
    if (intent.name === 'create_reminder') setPendingReminder(intent);
    if (intent.name === 'navigate') setTimeout(() => navigateToTarget(intent.data.target), 700);
  };

  const sendOffline = async (text: string, reason?: string) => {
    const app = useApp.getState();
    const r = await respondOffline(text, app.language);
    const reply = localMsg('assistant', r.text, { language: r.lang, safety_flag: r.crisis ? 'crisis' : null });
    const notices = reason ? [localMsg('notice', reason)] : [];
    push(localMsg('user', text), ...notices, reply);
    handleIntent(r.intent);
    if (app.autoSpeak) speakWithDevice(r.text, r.lang);
  };

  const send = useCallback(async (raw: string) => {
    const text = raw.trim();
    if (!text || sending) return;
    setError(null);
    setPendingReminder(null);
    setSending(true);
    const app = useApp.getState();
    try {
      if (!useAuth.getState().accessToken) return await sendOffline(text);
      if (!isServerReachable()) return await sendOffline(text, 'Offline — using the on-phone assistant (basic replies).');
      try {
        if (!convRef.current) {
          const c = await Conversations.create('assistant', undefined, app.language);
          convRef.current = c.id;
          setConversationId(c.id);
        }
        // Text first (fast); the voice is generated afterwards so the reply appears immediately.
        const turn = await Conversations.send(convRef.current!, text, false);
        const reply: Message = { ...turn.reply, audio: null, aiLabel: turn.ai_label };
        const notices = turn.notices.map(n => localMsg('notice', n));
        push(turn.user_message, ...notices, reply);
        handleIntent(turn.intent);
        if (app.autoSpeak) {
          if (app.preferDeviceVoice) speakWithDevice(reply.text, reply.language);
          else {
            Speech.speak(reply.text, null, 'assistant', reply.language as any)
              .then(audio => {
                setMessages(prev => prev.map(m => (m.id === reply.id ? { ...m, audio } : m)));
                speakReply(reply.text, audio, reply.language);
              })
              .catch(() => speakWithDevice(reply.text, reply.language));
          }
        }
      } catch (e) {
        if (e instanceof ApiError && (e.code === 'offline' || e.code === 'timeout')) {
          await sendOffline(text, 'The server could not be reached — answered offline instead.');
        } else {
          setError(errorMessage(e));
        }
      }
    } finally {
      setSending(false);
    }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sending]);

  const clear = useCallback(async () => {
    if (convRef.current && isServerReachable()) await Conversations.clear(convRef.current).catch(() => undefined);
    setMessages([]);
    setPendingReminder(null);
  }, []);

  const newConversation = useCallback(() => {
    convRef.current = undefined;
    setConversationId(undefined);
    setMessages([]);
    setPendingReminder(null);
  }, []);

  return { conversationId, messages, push, send, sending, error, setError, pendingReminder, setPendingReminder, clear, newConversation, loadHistory, localMsg };
}

export { localMsg };
