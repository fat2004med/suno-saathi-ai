import React from 'react';
import { Profiles } from '../api/endpoints';
import { Banner, Button, Empty, Loading, Row, Screen, T } from '../components/ui';
import type { ScreenProps } from '../navigation/types';
import { cached } from '../services/cache';
import { useLoader } from '../services/hooks';
import type { VoiceProfile } from '../types';
import { ProfileRow } from './VoiceStudioScreen';

export function LovedOnesListScreen({ navigation }: ScreenProps<'LovedOnesList'>) {
  const { data, loading, error, reload } = useLoader(async () => (await cached('profiles', () => Profiles.list(), [] as VoiceProfile[]))[0].filter(p => p.kind === 'loved_one'));
  return (
    <Screen>
      <Row style={{ justifyContent: 'space-between' }}>
        <T muted style={{ flex: 1 }}>Tap an approved profile to start Personal Talk.</T>
        <Button small title="＋ New" onPress={() => navigation.navigate('CreateVoiceProfile', { kind: 'loved_one' })} />
      </Row>
      {error ? <Banner tone="error" text={error} action="Retry" onAction={reload} /> : null}
      {loading && !data ? <Loading /> : null}
      {data && !data.length ? <Empty title="No loved ones yet" action="Create profile" onAction={() => navigation.navigate('CreateVoiceProfile', { kind: 'loved_one' })} /> : null}
      {(data || []).map(p => (
        <ProfileRow key={p.id} p={p} onPress={() => navigation.navigate(p.status === 'approved' ? 'PersonalTalk' : 'ProfileDetail', { profileId: p.id } as any)} />
      ))}
    </Screen>
  );
}
