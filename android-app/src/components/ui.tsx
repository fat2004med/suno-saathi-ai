import React, { useEffect, useState } from 'react';
import {
  ActivityIndicator,
  Image,
  Pressable,
  ScrollView,
  StyleProp,
  StyleSheet,
  Switch,
  Text,
  TextInput,
  TextInputProps,
  TextStyle,
  View,
  ViewStyle,
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { absoluteUrl } from '../api/client';
import { Memories } from '../api/endpoints';
import { useTheme } from '../theme';
import { isRtl } from '../utils/lang';

export function Screen({ children, scroll = true, padded = true, style }: { children: React.ReactNode; scroll?: boolean; padded?: boolean; style?: StyleProp<ViewStyle> }) {
  const t = useTheme();
  const inner = <View style={[padded && { padding: t.space(4) }, { gap: t.space(3) }, style]}>{children}</View>;
  return (
    <SafeAreaView edges={['bottom', 'left', 'right']} style={{ flex: 1, backgroundColor: t.colors.bg }}>
      {scroll ? <ScrollView keyboardShouldPersistTaps="handled" contentContainerStyle={{ paddingBottom: 32 }}>{inner}</ScrollView> : <View style={{ flex: 1 }}>{inner}</View>}
    </SafeAreaView>
  );
}

export function T({ children, size = 'body', muted, bold, center, style, selectable, numberOfLines }: {
  children: React.ReactNode; size?: 'h1' | 'h2' | 'h3' | 'body' | 'small' | 'tiny'; muted?: boolean; bold?: boolean;
  center?: boolean; style?: StyleProp<TextStyle>; selectable?: boolean; numberOfLines?: number;
}) {
  const t = useTheme();
  const text = typeof children === 'string' ? children : '';
  const rtl = text ? isRtl(text) : false;
  return (
    <Text
      selectable={selectable}
      numberOfLines={numberOfLines}
      style={[
        {
          color: muted ? t.colors.textMuted : t.colors.text,
          fontSize: t.font[size],
          fontWeight: bold || size.startsWith('h') ? '700' : '400',
          lineHeight: Math.round(t.font[size] * (rtl ? 1.8 : 1.4)),
        },
        center && { textAlign: 'center' },
        rtl && { writingDirection: 'rtl', textAlign: center ? 'center' : 'right' },
        style,
      ]}>
      {children}
    </Text>
  );
}

export function Card({ children, onPress, style, accessibilityLabel }: { children: React.ReactNode; onPress?: () => void; style?: StyleProp<ViewStyle>; accessibilityLabel?: string }) {
  const t = useTheme();
  const s = [{ backgroundColor: t.colors.surface, borderRadius: t.radius.md, padding: t.space(4), borderWidth: 1, borderColor: t.colors.border, gap: t.space(2) }, style];
  if (!onPress) return <View style={s}>{children}</View>;
  return (
    <Pressable accessibilityRole="button" accessibilityLabel={accessibilityLabel} onPress={onPress} style={({ pressed }) => [s, pressed && { opacity: 0.85 }]}>
      {children}
    </Pressable>
  );
}

export function Button({ title, onPress, variant = 'primary', loading, disabled, icon, style, small }: {
  title: string; onPress: () => void; variant?: 'primary' | 'secondary' | 'danger' | 'ghost'; loading?: boolean;
  disabled?: boolean; icon?: string; style?: StyleProp<ViewStyle>; small?: boolean;
}) {
  const t = useTheme();
  const bg = { primary: t.colors.primary, secondary: t.colors.surfaceAlt, danger: t.colors.danger, ghost: 'transparent' }[variant];
  const fg = variant === 'primary' ? t.colors.primaryText : variant === 'danger' ? (t.dark ? '#3B0B08' : '#fff') : t.colors.primary;
  const off = disabled || loading;
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityState={{ disabled: !!off }}
      disabled={off}
      onPress={onPress}
      style={({ pressed }) => [
        { backgroundColor: bg, borderRadius: t.radius.pill, paddingVertical: small ? 8 : 13, paddingHorizontal: small ? 14 : 20, alignItems: 'center', justifyContent: 'center', flexDirection: 'row', gap: 8, minHeight: small ? 36 : 48 },
        variant === 'ghost' && { borderWidth: 1, borderColor: t.colors.border },
        (pressed || off) && { opacity: off ? 0.5 : 0.85 },
        style,
      ]}>
      {loading ? <ActivityIndicator color={fg} /> : null}
      <Text style={{ color: fg, fontWeight: '700', fontSize: small ? 14 : 16 }}>{icon ? `${icon}  ` : ''}{title}</Text>
    </Pressable>
  );
}

export function Field({ label, hint, error, ...props }: TextInputProps & { label: string; hint?: string; error?: string | null }) {
  const t = useTheme();
  const rtl = typeof props.value === 'string' && isRtl(props.value);
  return (
    <View style={{ gap: 4 }}>
      <T size="small" bold>{label}</T>
      <TextInput
        placeholderTextColor={t.colors.textMuted}
        {...props}
        style={[
          { backgroundColor: t.colors.surface, color: t.colors.text, borderWidth: 1, borderColor: error ? t.colors.danger : t.colors.border, borderRadius: t.radius.sm, paddingHorizontal: 12, paddingVertical: 10, fontSize: 16, minHeight: props.multiline ? 90 : 46, textAlignVertical: props.multiline ? 'top' : 'center' },
          rtl && { writingDirection: 'rtl', textAlign: 'right' },
          props.style,
        ]}
      />
      {error ? <T size="tiny" style={{ color: t.colors.danger }}>{error}</T> : hint ? <T size="tiny" muted>{hint}</T> : null}
    </View>
  );
}

export function Chip({ label, selected, onPress }: { label: string; selected?: boolean; onPress?: () => void }) {
  const t = useTheme();
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityState={{ selected }}
      onPress={onPress}
      style={{ paddingHorizontal: 14, paddingVertical: 8, borderRadius: t.radius.pill, borderWidth: 1, borderColor: selected ? t.colors.primary : t.colors.border, backgroundColor: selected ? t.colors.primary : t.colors.surface }}>
      <Text style={{ color: selected ? t.colors.primaryText : t.colors.text, fontWeight: '600' }}>{label}</Text>
    </Pressable>
  );
}

export function ChipRow<V extends string>({ options, value, onChange }: { options: { label: string; value: V }[]; value: V; onChange: (v: V) => void }) {
  return (
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>
      {options.map(o => <Chip key={o.value} label={o.label} selected={o.value === value} onPress={() => onChange(o.value)} />)}
    </View>
  );
}

export function ToggleRow({ title, desc, value, onChange, disabled }: { title: string; desc?: string; value: boolean; onChange: (v: boolean) => void; disabled?: boolean }) {
  const t = useTheme();
  return (
    <View style={{ flexDirection: 'row', alignItems: 'center', gap: 12, paddingVertical: 6, opacity: disabled ? 0.55 : 1 }}>
      <View style={{ flex: 1 }}>
        <T bold>{title}</T>
        {desc ? <T size="small" muted>{desc}</T> : null}
      </View>
      <Switch value={value} onValueChange={onChange} disabled={disabled} trackColor={{ true: t.colors.primary, false: t.colors.border }} accessibilityLabel={title} />
    </View>
  );
}

export function Badge({ text, tone = 'ai' }: { text: string; tone?: 'ai' | 'original' | 'warn' | 'ok' | 'muted' }) {
  const t = useTheme();
  const map = {
    ai: [t.colors.aiBadge, t.colors.aiBadgeText],
    original: [t.colors.originalBadge, t.colors.primary],
    warn: [t.colors.aiBadge, t.colors.warning],
    ok: [t.colors.originalBadge, t.colors.success],
    muted: [t.colors.surfaceAlt, t.colors.textMuted],
  }[tone];
  return (
    <View style={{ alignSelf: 'flex-start', backgroundColor: map[0], borderRadius: t.radius.pill, paddingHorizontal: 10, paddingVertical: 3 }}>
      <Text style={{ color: map[1], fontSize: 12, fontWeight: '700' }}>{text}</Text>
    </View>
  );
}

export function Banner({ text, tone = 'info', action, onAction }: { text: string; tone?: 'info' | 'error' | 'warn'; action?: string; onAction?: () => void }) {
  const t = useTheme();
  const bg = tone === 'error' ? (t.dark ? '#3B1512' : '#FDECEA') : tone === 'warn' ? t.colors.aiBadge : t.colors.originalBadge;
  const fg = tone === 'error' ? t.colors.danger : tone === 'warn' ? t.colors.aiBadgeText : t.colors.primary;
  return (
    <View accessibilityRole="alert" style={{ backgroundColor: bg, borderRadius: t.radius.sm, padding: 12, flexDirection: 'row', alignItems: 'center', gap: 8 }}>
      <Text style={{ color: fg, flex: 1, fontSize: 14 }}>{text}</Text>
      {action && onAction ? (
        <Pressable onPress={onAction} accessibilityRole="button" hitSlop={8}>
          <Text style={{ color: fg, fontWeight: '800' }}>{action}</Text>
        </Pressable>
      ) : null}
    </View>
  );
}

export function Empty({ title, text, action, onAction }: { title: string; text?: string; action?: string; onAction?: () => void }) {
  return (
    <View style={{ alignItems: 'center', padding: 24, gap: 8 }}>
      <T size="h3" center>{title}</T>
      {text ? <T muted center>{text}</T> : null}
      {action && onAction ? <Button title={action} onPress={onAction} variant="secondary" /> : null}
    </View>
  );
}

export function Loading({ text }: { text?: string }) {
  const t = useTheme();
  return (
    <View style={{ padding: 32, alignItems: 'center', gap: 12 }}>
      <ActivityIndicator color={t.colors.primary} size="large" />
      {text ? <T muted>{text}</T> : null}
    </View>
  );
}

export function Progress({ value }: { value: number }) {
  const t = useTheme();
  return (
    <View accessibilityRole="progressbar" accessibilityValue={{ min: 0, max: 100, now: Math.round(value) }} style={{ height: 10, borderRadius: 5, backgroundColor: t.colors.surfaceAlt, overflow: 'hidden' }}>
      <View style={{ width: `${Math.max(0, Math.min(100, value))}%`, height: '100%', backgroundColor: t.colors.primary }} />
    </View>
  );
}

export function Section({ title, right }: { title: string; right?: React.ReactNode }) {
  return (
    <View style={{ flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', marginTop: 8 }}>
      <T size="h3">{title}</T>
      {right}
    </View>
  );
}

export function Row({ children, style }: { children: React.ReactNode; style?: StyleProp<ViewStyle> }) {
  return <View style={[{ flexDirection: 'row', alignItems: 'center', gap: 10, flexWrap: 'wrap' }, style]}>{children}</View>;
}

/** Profile avatar: private photo via a short-lived signed link, else initials. */
export function Avatar({ profileId, name, hasPhoto, size = 56 }: { profileId?: string; name: string; hasPhoto?: boolean; size?: number }) {
  const t = useTheme();
  const [url, setUrl] = useState<string | null>(null);
  useEffect(() => {
    let alive = true;
    if (hasPhoto && profileId) {
      Memories.link('photo', profileId).then(r => alive && setUrl(absoluteUrl(r.url))).catch(() => undefined);
    }
    return () => {
      alive = false;
    };
  }, [profileId, hasPhoto]);
  const style = { width: size, height: size, borderRadius: size / 2 };
  if (url) return <Image source={{ uri: url }} style={style} accessibilityLabel={`${name} photo`} />;
  return (
    <View style={[style, { backgroundColor: t.colors.originalBadge, alignItems: 'center', justifyContent: 'center' }]}>
      <Text style={{ color: t.colors.primary, fontWeight: '800', fontSize: size * 0.38 }}>{name.slice(0, 1).toUpperCase()}</Text>
    </View>
  );
}

export const styles = StyleSheet.create({ flex1: { flex: 1 } });
