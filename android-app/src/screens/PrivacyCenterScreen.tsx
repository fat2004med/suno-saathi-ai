import React, { useState } from 'react';
import { Alert } from 'react-native';
import { errorMessage } from '../api/client';
import { Privacy } from '../api/endpoints';
import { Banner, Button, Card, Field, Loading, Row, Screen, Section, T } from '../components/ui';
import type { ScreenProps } from '../navigation/types';
import { clearUserCache } from '../services/cache';
import { useLoader } from '../services/hooks';
import { useApp } from '../store/app';
import { useAuth } from '../store/auth';
import { fmtBytes, fmtDate, USE_CASE_LABELS } from '../utils/format';

export function PrivacyCenterScreen({ navigation }: ScreenProps<'PrivacyCenter'>) {
  const user = useAuth(s => s.user);
  const { data, loading, error, reload } = useLoader(async () => {
    if (!user) return null;
    const [d, log] = await Promise.all([Privacy.data(), Privacy.auditLog()]);
    return { d, log };
  }, [user?.id]);
  const [pw, setPw] = useState('');
  const [err, setErr] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(null);

  const confirm = (title: string, msg: string, fn: () => Promise<any>) =>
    Alert.alert(title, msg, [
      { text: 'Cancel', style: 'cancel' },
      { text: 'Delete', style: 'destructive', onPress: async () => {
        try {
          await fn();
          setInfo('Deleted.');
          reload();
        } catch (e) {
          setErr(errorMessage(e));
        }
      } },
    ]);

  if (!user) {
    return (
      <Screen>
        <T>In guest mode everything stays on this phone (reminders and notes). Uninstalling the app removes it.</T>
        <Button title="Sign in" onPress={() => navigation.navigate('Login')} />
      </Screen>
    );
  }
  if (loading && !data) return <Loading />;

  const d = data?.d;
  return (
    <Screen>
      {error ? <Banner tone="error" text={error} action="Retry" onAction={reload} /> : null}
      {err ? <Banner tone="error" text={err} /> : null}
      {info ? <Banner text={info} /> : null}
      {d ? (
        <>
          <Card>
            <T bold>Your data on the server</T>
            <T size="small">Voice profiles: {d.counts.voice_profiles} · Samples: {d.counts.voice_samples} · Original recordings: {d.counts.original_recordings}</T>
            <T size="small">Generated audio: {d.counts.generated_audio} · Conversations: {d.counts.conversations} · Notes: {d.counts.notes} · Reminders: {d.counts.reminders}</T>
            <T size="small">Consent records: {d.counts.consent_records} · Storage used: {fmtBytes(d.storage_bytes)}</T>
            <T size="small">Training use of your voice: {d.training_consent ? 'ALLOWED (you opted in)' : 'Not allowed'}</T>
            <T size="tiny" muted>{d.retention_policy}</T>
          </Card>

          <Section title="Voice profiles & permissions" />
          {d.voice_profiles.map((p: any) => (
            <Card key={p.id}>
              <T bold>{p.name} · {p.status}</T>
              <T size="small" muted>
                {Object.entries(p.permissions).filter(([, v]) => v).map(([k]) => USE_CASE_LABELS[k]?.title || k).join(', ') || 'No uses allowed'}
              </T>
              <Row>
                <Button small variant="secondary" title="Review permissions" onPress={() => navigation.navigate('ProfilePermissions', { profileId: p.id })} />
                <Button small variant="danger" title="Delete profile" onPress={() => confirm('Delete voice profile?', `${p.name}'s voice profile, samples and generated audio will be deleted.`, () => Privacy.deleteProfile(p.id))} />
              </Row>
            </Card>
          ))}

          <Section title="Original recordings" />
          {d.recordings.length ? d.recordings.map((r: any) => (
            <Row key={r.id} style={{ justifyContent: 'space-between' }}>
              <T size="small" style={{ flex: 1 }}>{r.title} · {fmtBytes(r.size_bytes)}</T>
              <Button small variant="ghost" title="Delete" onPress={() => confirm('Delete recording?', r.title, () => Privacy.deleteRecording(r.id))} />
            </Row>
          )) : <T size="small" muted>None</T>}

          <Section title="Delete data" />
          <Button variant="secondary" title="Delete all generated audio" onPress={() => confirm('Delete all generated audio?', 'All AI-generated audio files will be deleted.', Privacy.deleteGenerated)} />
          <Button variant="secondary" title="Delete conversation history" onPress={() => confirm('Delete all conversations?', 'All conversation history will be deleted.', Privacy.deleteConversations)} />

          <Section title="Activity log" />
          <Card>
            {(data?.log || []).slice(0, 15).map((a: any, i: number) => (
              <T key={i} size="tiny" muted>{fmtDate(a.created_at)} · {a.action}</T>
            ))}
          </Card>

          <Section title="Delete account" />
          <Card>
            <T size="small">Permanently deletes your account, voice profiles (also at the voice provider), recordings, conversations, notes and reminders on the server.</T>
            <Field label="Password" value={pw} onChangeText={setPw} secureTextEntry />
            <Button variant="danger" title="Delete my account" disabled={!pw} onPress={() => confirm('Delete account permanently?', 'This cannot be undone.', async () => {
              await Privacy.deleteAccount(pw);
              await clearUserCache();
              await useAuth.getState().clear();
              useApp.getState().set({ guest: false });
              navigation.reset({ index: 0, routes: [{ name: 'Login' }] });
            })} />
          </Card>
        </>
      ) : null}
    </Screen>
  );
}
