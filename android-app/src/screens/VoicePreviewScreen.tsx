import React, { useState } from 'react';
import { Alert } from 'react-native';
import { errorMessage } from '../api/client';
import { Profiles } from '../api/endpoints';
import { Badge, Banner, Button, Card, Field, Loading, Row, Screen, T } from '../components/ui';
import type { ScreenProps } from '../navigation/types';
import { useLoader } from '../services/hooks';
import { playFile, stopSpeaking } from '../services/player';
import type { AudioOut } from '../types';

export function VoicePreviewScreen({ navigation, route }: ScreenProps<'VoicePreview'>) {
  const id = route.params.profileId;
  const { data: p, loading, reload } = useLoader(() => Profiles.get(id), [id]);
  const [audio, setAudio] = useState<AudioOut | null>(null);
  const [text, setText] = useState('');
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  if (loading && !p) return <Loading />;
  if (!p) return <Screen><Banner tone="error" text="Profile not found." /></Screen>;

  const generate = async (custom?: string) => {
    setBusy(true);
    setErr(null);
    try {
      const a = await Profiles.preview(id, custom);
      setAudio(a);
      await playFile(a.url, a.label);
    } catch (e) {
      setErr(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  const decide = async (status: 'approved' | 'discarded') => {
    try {
      await Profiles.update(id, { status });
      if (status === 'approved') {
        Alert.alert('Approved', `${p.display_name}'s voice profile is ready for Personal Talk.`);
        navigation.navigate('ProfileDetail', { profileId: id });
      } else navigation.goBack();
    } catch (e) {
      setErr(errorMessage(e));
    }
  };

  return (
    <Screen>
      <Badge text="AI-GENERATED PREVIEW — not the real person" tone="ai" />
      {err ? <Banner tone="error" text={err} /> : null}
      {p.provider === 'test' ? <Banner tone="warn" text="Test mode: this preview uses a standard voice, not a clone. Configure a cloning engine on the server for real voice similarity." /> : null}
      <Card>
        <T bold>Quality indicator: {p.quality_score != null ? `${Math.round(p.quality_score)}/100` : '—'}</T>
        {p.quality_notes.length ? p.quality_notes.map((q, i) => <T key={i} size="small" muted>• {q}</T>) : <T size="small" muted>No issues detected.</T>}
        <T size="tiny" muted>No engine reproduces a voice perfectly. More clean recordings usually improve similarity.</T>
      </Card>
      <Row>
        <Button title="▶ Play preview" loading={busy} onPress={() => (audio ? playFile(audio.url, audio.label) : generate())} />
        <Button variant="ghost" title="Stop" onPress={stopSpeaking} />
      </Row>
      <Field label="Try your own sentence" value={text} onChangeText={setText} placeholder="Beta, khana kha liya?" />
      <Button variant="secondary" title="Generate" disabled={!text.trim()} loading={busy} onPress={() => generate(text.trim())} />
      {audio ? <T size="small" muted>{audio.label} · {audio.voice_label}</T> : null}
      {p.status === 'approved' ? (
        <Banner text="This profile is approved." />
      ) : (
        <Row>
          <Button title="Approve voice" onPress={() => decide('approved')} />
          <Button variant="danger" title="Discard" onPress={() => decide('discarded')} />
        </Row>
      )}
      <Button small variant="ghost" title="Refresh" onPress={reload} />
    </Screen>
  );
}
