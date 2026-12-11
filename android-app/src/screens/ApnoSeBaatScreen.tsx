import React from 'react';
import { Profiles } from '../api/endpoints';
import { Banner, Button, Card, Empty, Loading, Row, Screen, Section, T } from '../components/ui';
import { cached } from '../services/cache';
import { useLoader } from '../services/hooks';
import { useAuth } from '../store/auth';
import type { VoiceProfile } from '../types';
import { ProfileRow } from './VoiceStudioScreen';

export function ApnoSeBaatScreen({ navigation }: any) {
  const user = useAuth(s => s.user);
  const { data, loading, error, reload } = useLoader(async () => {
    if (!user) return [] as VoiceProfile[];
    const [all, fromCache] = await cached('profiles', () => Profiles.list(), [] as VoiceProfile[]);
    return Object.assign(all.filter(p => p.kind !== 'assistant'), { fromCache });
  }, [user?.id]);

  if (!user) {
    return (
      <Screen>
        <T size="h2">Apno Se Baat – AI Voice Memories</T>
        <T muted>Preserve your loved ones' original recordings and, with consent, have clearly-labelled AI-simulated conversations.</T>
        <Banner tone="warn" text="This feature needs an account on your Suno Saathi server, so recordings are stored privately." />
        <Button title="Sign in or create account" onPress={() => navigation.navigate('Login')} />
      </Screen>
    );
  }

  const fromCache = (data as any)?.fromCache;
  return (
    <Screen>
      <T size="h2">اپنوں سے بات</T>
      <T muted>Original voice memories stay exactly as recorded. AI conversations are simulations — they never claim to be the real person.</T>
      {fromCache ? <Banner tone="warn" text="Offline — showing saved profiles. Original recordings you downloaded can still be played." /> : null}
      {error ? <Banner tone="error" text={error} action="Retry" onAction={reload} /> : null}
      <Row>
        <Card onPress={() => navigation.navigate('OriginalMemories')} style={{ flex: 1, minWidth: 150 }}>
          <T bold>🎧 Original Voice Memories</T>
          <T size="small" muted>Real recordings, untouched</T>
        </Card>
        <Card onPress={() => navigation.navigate('LovedOnesList')} style={{ flex: 1, minWidth: 150 }}>
          <T bold>💬 AI Voice Companion</T>
          <T size="small" muted>Personal Talk with an authorized voice</T>
        </Card>
      </Row>
      <Section title="Loved ones" right={<Button small variant="ghost" title="＋ Add" onPress={() => navigation.navigate('CreateVoiceProfile', { kind: 'loved_one' })} />} />
      {loading && !data ? <Loading /> : null}
      {data && data.length === 0 ? (
        <Empty title="No loved ones added yet" text="Create a profile for Mama, Baba, Bhai, Behn or anyone you love." action="Create profile" onAction={() => navigation.navigate('CreateVoiceProfile', { kind: 'loved_one' })} />
      ) : null}
      {(data || []).map(p => (
        <ProfileRow key={p.id} p={p} onPress={() => (p.status === 'approved' ? navigation.navigate('PersonalTalk', { profileId: p.id }) : navigation.navigate('ProfileDetail', { profileId: p.id }))} />
      ))}
      <Button variant="ghost" title="Conversation history" onPress={() => navigation.navigate('ConversationHistory', { kind: 'personal_talk' })} />
      <T size="tiny" muted>If you are grieving, it can help to talk with family, friends or a counsellor too. This app is a memory aid, not a replacement for people or professional care.</T>
    </Screen>
  );
}
