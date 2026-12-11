import React, { useState } from 'react';
import { Alert, View } from 'react-native';
import { absoluteUrl, errorMessage } from '../api/client';
import { Memories, Profiles } from '../api/endpoints';
import { Avatar, Badge, Banner, Button, Card, Loading, Row, Screen, Section, T } from '../components/ui';
import type { ScreenProps } from '../navigation/types';
import { useLoader } from '../services/hooks';
import { NativeAudio } from '../services/native';
import { playFile } from '../services/player';
import { useTheme } from '../theme';
import { STATUS_LABELS, fmtDuration } from '../utils/format';

function Step({ n, title, done, children }: { n: number; title: string; done: boolean; children?: React.ReactNode }) {
  const t = useTheme();
  return (
    <Card style={done ? { borderColor: t.colors.success } : undefined}>
      <Row>
        <View style={{ width: 28, height: 28, borderRadius: 14, backgroundColor: done ? t.colors.success : t.colors.surfaceAlt, alignItems: 'center', justifyContent: 'center' }}>
          <T bold style={{ color: done ? '#fff' : t.colors.text }}>{done ? '✓' : String(n)}</T>
        </View>
        <T bold style={{ flex: 1 }}>{title}</T>
      </Row>
      {children}
    </Card>
  );
}

export function ProfileDetailScreen({ navigation, route }: ScreenProps<'ProfileDetail'>) {
  const id = route.params.profileId;
  const { data, loading, error, reload } = useLoader(async () => {
    const [p, samples] = await Promise.all([Profiles.get(id), Profiles.samples(id)]);
    return { p, samples };
  }, [id]);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  if (loading && !data) return <Loading />;
  if (!data) return <Screen><Banner tone="error" text={error || 'Not found'} action="Retry" onAction={reload} /></Screen>;
  const { p, samples } = data;
  const voiceSamples = samples.filter(s => !s.is_consent_statement);
  const consentOk = p.consent_status === 'self_declared' || p.consent_status === 'verified';
  const processed = ['preview_ready', 'approved'].includes(p.status);

  const process = async () => {
    setBusy(true);
    setErr(null);
    try {
      const job = await Profiles.process(id);
      navigation.navigate('VoiceProcessingStatus', { profileId: id, jobId: job.id });
    } catch (e) {
      setErr(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  const confirmDelete = () =>
    Alert.alert('Delete voice profile?', `This permanently deletes ${p.display_name}'s voice profile, samples and generated audio. Original memories are kept.`, [
      { text: 'Cancel', style: 'cancel' },
      { text: 'Delete', style: 'destructive', onPress: async () => {
        try {
          await Profiles.remove(id);
          navigation.goBack();
        } catch (e) {
          setErr(errorMessage(e));
        }
      } },
    ]);

  const revoke = () =>
    Alert.alert('Revoke consent?', 'Voice generation stops immediately and the prepared voice is deleted. Samples stay until you delete them.', [
      { text: 'Cancel', style: 'cancel' },
      { text: 'Revoke', style: 'destructive', onPress: async () => {
        await Profiles.revokeConsent(id).catch(e => setErr(errorMessage(e)));
        reload();
      } },
    ]);

  const exportProfile = async () => {
    try {
      const link = await Profiles.exportLink(id);
      const path = await NativeAudio.download(absoluteUrl(link.url), `voice-profile-${id.slice(0, 8)}.zip`);
      setErr(null);
      Alert.alert('Exported', `Saved inside the app's private storage:\n${path}`);
    } catch (e) {
      setErr(errorMessage(e));
    }
  };

  return (
    <Screen>
      <Row>
        <Avatar profileId={p.id} name={p.display_name} hasPhoto={p.has_photo} size={72} />
        <View style={{ flex: 1, gap: 4 }}>
          <T size="h2">{p.display_name}</T>
          <T muted>{p.relationship_label} · {STATUS_LABELS[p.status]}</T>
          {p.quality_score != null ? <Badge text={`Quality ${Math.round(p.quality_score)}/100`} tone={p.quality_score >= 60 ? 'ok' : 'warn'} /> : null}
        </View>
      </Row>
      {err ? <Banner tone="error" text={err} /> : null}
      {error ? <Banner tone="error" text={error} /> : null}

      <Step n={1} title={`Voice recordings (${voiceSamples.length})`} done={voiceSamples.length > 0}>
        {voiceSamples.map(s => (
          <Card key={s.id} style={{ padding: 10 }}>
            <Row style={{ justifyContent: 'space-between' }}>
              <T size="small" bold>{s.original_filename || 'Recording'} · {fmtDuration(s.duration_s)}</T>
              <Badge text={`${Math.round(s.quality_score)}/100`} tone={s.quality_score >= 60 ? 'ok' : 'warn'} />
            </Row>
            {s.quality_issues.map((q, i) => <T key={i} size="tiny" muted>• {q}</T>)}
            <Row>
              <Button small variant="ghost" title="▶ Play" onPress={async () => {
                try {
                  const l = await Memories.link('sample', s.id);
                  await playFile(l.url, 'Original voice sample');
                } catch (e) {
                  setErr(errorMessage(e));
                }
              }} />
              <Button small variant="ghost" title="Delete" onPress={async () => { await Profiles.deleteSample(s.id).catch(e => setErr(errorMessage(e))); reload(); }} />
            </Row>
          </Card>
        ))}
        <Row>
          <Button small title="Record" icon="🎙" onPress={() => navigation.navigate('RecordVoice', { profileId: id, mode: 'sample' })} />
          <Button small variant="secondary" title="Upload files" onPress={() => navigation.navigate('UploadRecording', { profileId: id, mode: 'sample' })} />
        </Row>
      </Step>

      <Step n={2} title={`Consent & authorization${consentOk ? ` (${p.consent_status === 'verified' ? 'verified statement' : 'declared'})` : ''}`} done={consentOk}>
        {!consentOk ? <T size="small" muted>Required before any voice can be generated.</T> : null}
        <Row>
          <Button small variant={consentOk ? 'ghost' : 'primary'} title={consentOk ? 'Update consent' : 'Give consent'} onPress={() => navigation.navigate('Consent', { profileId: id })} />
          {consentOk ? <Button small variant="ghost" title="Revoke consent" onPress={revoke} /> : null}
        </Row>
      </Step>

      <Step n={3} title="Process voice" done={processed}>
        <T size="small" muted>Validates audio, removes silence/noise, prepares a reference and configures the voice engine. Similarity is never perfect.</T>
        {p.quality_notes.map((q, i) => <T key={i} size="tiny" muted>• {q}</T>)}
        <Button small title={processed ? 'Process again' : 'Start processing'} disabled={!consentOk || !voiceSamples.length || p.status === 'processing'} loading={busy} onPress={process} />
        {p.status === 'processing' ? <Button small variant="ghost" title="View progress" onPress={() => navigation.navigate('VoiceProcessingStatus', { profileId: id })} /> : null}
      </Step>

      <Step n={4} title="Preview & approve" done={p.status === 'approved'}>
        <Button small title="Open preview" disabled={!processed} onPress={() => navigation.navigate('VoicePreview', { profileId: id })} />
      </Step>

      <Section title="Use this profile" />
      <Row>
        <Button title="Start Personal Talk" disabled={p.status !== 'approved'} onPress={() => navigation.navigate('PersonalTalk', { profileId: id })} />
        <Button variant="secondary" title="Permissions" onPress={() => navigation.navigate('ProfilePermissions', { profileId: id })} />
        <Button variant="secondary" title="Memories" onPress={() => navigation.navigate('OriginalMemories', { profileId: id })} />
        <Button variant="ghost" title="Talk history" onPress={() => navigation.navigate('ConversationHistory', { kind: 'personal_talk', profileId: id })} />
      </Row>
      <Row>
        <Button small variant="ghost" title="Edit profile" onPress={() => navigation.navigate('CreateVoiceProfile', { profileId: id })} />
        <Button small variant="ghost" title="Export" onPress={exportProfile} />
        <Button small variant="danger" title="Delete profile" onPress={confirmDelete} />
      </Row>
    </Screen>
  );
}
