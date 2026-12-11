import React, { useEffect, useRef } from 'react';
import { Animated, Pressable, Text, View } from 'react-native';
import { useApp } from '../store/app';
import { useTheme } from '../theme';
import type { AudioOut, Message } from '../types';
import { Badge, T } from './ui';

/** Simple animated level bars (RN Animated; no heavy animation library). */
export function Waveform({ level, active, bars = 24, height = 48 }: { level: number; active: boolean; bars?: number; height?: number }) {
  const t = useTheme();
  const anims = useRef(Array.from({ length: bars }, () => new Animated.Value(0.15))).current;
  useEffect(() => {
    anims.forEach((a, i) => {
      const shape = 0.35 + 0.65 * Math.abs(Math.sin((i / bars) * Math.PI));
      const v = active ? Math.max(0.12, Math.min(1, (level * 1.6 + 0.1 * Math.random()) * shape)) : 0.12;
      Animated.timing(a, { toValue: v, duration: 110, useNativeDriver: true }).start();
    });
  }, [level, active, anims, bars]);
  return (
    <View accessibilityLabel={active ? 'Listening' : 'Idle'} style={{ flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 3, height }}>
      {anims.map((a, i) => (
        <Animated.View key={i} style={{ width: 4, height, borderRadius: 2, backgroundColor: active ? t.colors.primary : t.colors.border, transform: [{ scaleY: a }] }} />
      ))}
    </View>
  );
}

/** Tap-to-talk and hold-to-talk microphone button. */
export function MicButton({ state, onStart, onStop, size = 76 }: { state: 'idle' | 'listening' | 'processing'; onStart: () => void; onStop: () => void; size?: number }) {
  const t = useTheme();
  const holding = useRef(false);
  const listening = state === 'listening';
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={listening ? 'Stop listening' : 'Tap or hold to talk'}
      onPress={() => (listening ? onStop() : state === 'idle' ? onStart() : undefined)}
      onLongPress={() => {
        if (state === 'idle') {
          holding.current = true;
          onStart();
        }
      }}
      onPressOut={() => {
        if (holding.current) {
          holding.current = false;
          onStop();
        }
      }}
      delayLongPress={350}
      style={({ pressed }) => ({
        width: size, height: size, borderRadius: size / 2, alignItems: 'center', justifyContent: 'center',
        backgroundColor: listening ? t.colors.danger : t.colors.primary, opacity: pressed ? 0.85 : state === 'processing' ? 0.6 : 1,
        elevation: 4,
      })}>
      <Text style={{ fontSize: size * 0.38, color: '#fff' }}>{listening ? '■' : state === 'processing' ? '…' : '🎙'}</Text>
    </Pressable>
  );
}

export function ConnectionBadge() {
  const c = useApp(s => s.connection);
  const map = {
    online: { text: '● Online', tone: 'ok' as const },
    offline: { text: '● Offline', tone: 'warn' as const },
    connecting: { text: '● Connecting…', tone: 'muted' as const },
    ai_unavailable: { text: '● AI service unavailable', tone: 'warn' as const },
  }[c];
  return <Badge text={map.text} tone={map.tone} />;
}

export function AISimulationBanner({ name }: { name: string }) {
  const t = useTheme();
  return (
    <View accessibilityRole="text" style={{ backgroundColor: t.colors.aiBadge, borderRadius: t.radius.sm, padding: 10 }}>
      <Text style={{ color: t.colors.aiBadgeText, fontWeight: '800' }}>AI SIMULATION</Text>
      <Text style={{ color: t.colors.aiBadgeText, fontSize: 13 }}>
        You are talking with an AI that uses an authorized voice profile for {name}. It is not {name}, and it only knows what you have shared.
      </Text>
    </View>
  );
}

export function MessageBubble({ m, onPlay, profileName }: { m: Message; onPlay?: (a: AudioOut | null, text: string) => void; profileName?: string }) {
  const t = useTheme();
  const mine = m.role === 'user';
  if (m.role === 'notice') {
    return <T size="small" muted center style={{ marginVertical: 4 }}>{m.text}</T>;
  }
  return (
    <View style={{ alignItems: mine ? 'flex-end' : 'flex-start', marginVertical: 4 }}>
      <View
        style={{
          maxWidth: '86%', backgroundColor: mine ? t.colors.bubbleUser : t.colors.bubbleAi, borderRadius: 18,
          borderBottomRightRadius: mine ? 4 : 18, borderBottomLeftRadius: mine ? 18 : 4, padding: 12, gap: 6,
          borderWidth: mine ? 0 : 1, borderColor: t.colors.border,
        }}>
        {!mine ? (
          <Badge
            text={m.safety_flag === 'crisis' ? 'AI assistant · safety' : profileName ? `AI-generated · not the real ${profileName}` : m.local ? 'Offline assistant' : 'AI assistant'}
            tone={m.safety_flag === 'crisis' ? 'warn' : 'ai'}
          />
        ) : null}
        <T selectable style={mine ? { color: '#fff' } : undefined}>{m.text}</T>
        {!mine && onPlay ? (
          <Pressable accessibilityRole="button" accessibilityLabel="Play this reply" onPress={() => onPlay(m.audio || null, m.text)} hitSlop={8}>
            <Text style={{ color: t.colors.primary, fontWeight: '700', fontSize: 13 }}>▶ Play{m.audio ? ` · ${m.audio.label}` : ''}</Text>
          </Pressable>
        ) : null}
      </View>
    </View>
  );
}
