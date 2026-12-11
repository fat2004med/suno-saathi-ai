import React from 'react';
import { Alert } from 'react-native';
import { errorMessage } from '../api/client';
import { Conversations } from '../api/endpoints';
import { Badge, Banner, Button, Card, Empty, Loading, Row, Screen, T } from '../components/ui';
import type { ScreenProps } from '../navigation/types';
import { cached } from '../services/cache';
import { useLoader } from '../services/hooks';
import type { Conversation } from '../types';
import { fmtDate } from '../utils/format';

export function ConversationHistoryScreen({ navigation, route }: ScreenProps<'ConversationHistory'>) {
  const kind = route.params?.kind;
  const profileId = route.params?.profileId;
  const { data, loading, error, reload } = useLoader(
    () => cached(`conversations.${kind || 'all'}.${profileId || ''}`, () => Conversations.list(kind, profileId), [] as Conversation[]),
    [kind, profileId],
  );
  const [items, fromCache] = data || [[], false];

  const open = (c: Conversation) => {
    if (c.kind === 'personal_talk' && c.profile_id) navigation.navigate('PersonalTalk', { profileId: c.profile_id, conversationId: c.id });
    else navigation.navigate('AssistantChat', { conversationId: c.id });
  };

  const del = (c: Conversation) =>
    Alert.alert('Delete conversation?', 'Messages and generated audio for this conversation will be deleted.', [
      { text: 'Cancel', style: 'cancel' },
      { text: 'Delete', style: 'destructive', onPress: () => Conversations.remove(c.id).then(reload).catch(e => Alert.alert('Error', errorMessage(e))) },
    ]);

  return (
    <Screen>
      {fromCache ? <Banner tone="warn" text="Offline — showing saved list." /> : null}
      {error ? <Banner tone="error" text={error} action="Retry" onAction={reload} /> : null}
      {loading && !data ? <Loading /> : null}
      {data && !items.length ? <Empty title="No conversations yet" text="Conversation saving can be turned on or off in Settings." /> : null}
      {items.map(c => (
        <Card key={c.id} onPress={() => open(c)}>
          <Row style={{ justifyContent: 'space-between' }}>
            <T bold style={{ flex: 1 }} numberOfLines={1}>{c.title}</T>
            <Badge text={c.kind === 'personal_talk' ? `AI simulation · ${c.profile_name || ''}` : 'Assistant'} tone={c.kind === 'personal_talk' ? 'ai' : 'muted'} />
          </Row>
          {c.last_message ? <T size="small" muted numberOfLines={2}>{c.last_message}</T> : null}
          <Row style={{ justifyContent: 'space-between' }}>
            <T size="tiny" muted>{fmtDate(c.updated_at)}{c.ended_at ? ' · ended' : ''}</T>
            <Button small variant="ghost" title="Delete" onPress={() => del(c)} />
          </Row>
        </Card>
      ))}
    </Screen>
  );
}
