import React from 'react';
import { View } from 'react-native';
import { Profiles } from '../api/endpoints';
import { Avatar, Badge, Banner, Button, Card, Empty, Loading, Row, Screen, Section, T } from '../components/ui';
import type { ScreenProps } from '../navigation/types';
import { cached } from '../services/cache';
import { useLoader } from '../services/hooks';
import { useApp } from '../store/app';
import type { VoiceProfile } from '../types';
import { STATUS_LABELS } from '../utils/format';

export function ProfileRow({ p, onPress }: { p: VoiceProfile; onPress: () => void }) {
  return (
    <Card onPress={onPress} accessibilityLabel={`${p.display_name} voice profile`}>
      <Row>
        <Avatar profileId={p.id} name={p.display_name} hasPhoto={p.has_photo} size={48} />
        <View style={{ flex: 1, gap: 2 }}>
          <T bold>{p.display_name}</T>
          <T size="small" muted>{p.relationship_label} · {STATUS_LABELS[p.status] || p.status}</T>
          <Row>
            {p.status === 'approved' ? <Badge text="Ready" tone="ok" /> : null}
            {p.consent_status === 'missing' || p.consent_status === 'revoked' ? <Badge text="Consent needed" tone="warn" /> : <Badge text="Consent ✓" tone="original" />}
            {p.provider === 'test' ? <Badge text="Test mode voice" tone="muted" /> : null}
          </Row>
        </View>
      </Row>
    </Card>
  );
}

export function VoiceStudioScreen({ navigation }: ScreenProps<'VoiceStudio'>) {
  const status = useApp(s => s.status);
  const { data, loading, error, reload } = useLoader(async () => (await cached('profiles', () => Profiles.list(), [] as VoiceProfile[]))[0]);

  return (
    <Screen>
      <T muted>Create authorized voice profiles from recordings. Each profile needs consent, is processed into an AI voice and must be approved by you before use. Generated speech is always labelled as AI.</T>
      {status?.clone.is_test_mode ? (
        <Banner tone="warn" text="Voice cloning is in TEST MODE on your server: the full workflow works, but speech uses a standard voice labelled 'not a clone'. See Help → Voice cloning setup." />
      ) : status ? (
        <Banner text={`Voice engine: ${status.clone.name} — ${status.clone.message}`} />
      ) : null}
      <Row>
        <Button title="New voice profile" icon="＋" onPress={() => navigation.navigate('CreateVoiceProfile', { kind: 'loved_one' })} />
        <Button title="My own voice" variant="secondary" onPress={() => navigation.navigate('CreateVoiceProfile', { kind: 'personal' })} />
      </Row>
      <Card>
        <T bold>Tips for clean voice samples</T>
        <T size="small" muted>• Quiet room, no fan/TV · phone about 20 cm from the mouth{'\n'}• 10–60 seconds of natural speech per clip, 2–5 clips is ideal{'\n'}• One speaker only, no music{'\n'}• Add what was said (transcript) for better results{'\n'}• Old recordings of loved ones work, but noisy audio lowers similarity</T>
      </Card>
      <Section title="Your voice profiles" />
      {loading && !data ? <Loading /> : null}
      {error ? <Banner tone="error" text={error} action="Retry" onAction={reload} /> : null}
      {data && data.length === 0 ? <Empty title="No voice profiles yet" text="Start with a recording of your own voice, or a loved one's voice with their consent." /> : null}
      {(data || []).map(p => <ProfileRow key={p.id} p={p} onPress={() => navigation.navigate('ProfileDetail', { profileId: p.id })} />)}
    </Screen>
  );
}
