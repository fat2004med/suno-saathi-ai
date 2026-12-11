import React, { useEffect } from 'react';
import { View } from 'react-native';
import { ConnectionBadge } from '../components/voice';
import { Banner, Button, Card, Row, Screen, Section, T } from '../components/ui';
import { syncLocalNotes } from '../services/offlineAssistant';
import { useReminders } from '../services/reminders';
import { useApp } from '../store/app';
import { useAuth } from '../store/auth';
import { useTheme } from '../theme';
import { fmtWhen } from '../utils/format';

export function DashboardScreen({ navigation }: any) {
  const t = useTheme();
  const user = useAuth(s => s.user);
  const guest = useApp(s => s.guest);
  const connection = useApp(s => s.connection);
  const status = useApp(s => s.status);
  const reminders = useReminders(s => s.items);

  useEffect(() => {
    if (!useReminders.getState().loaded) useReminders.getState().load();
  }, []);
  useEffect(() => {
    if (connection === 'online' || connection === 'ai_unavailable') {
      useReminders.getState().sync().catch(() => undefined);
      syncLocalNotes().catch(() => undefined);
    }
  }, [connection]);

  const next = reminders.filter(r => !r.completed && !r.deleted).sort((a, b) => a.due_at.localeCompare(b.due_at))[0];
  const needAccount = (fn: () => void) => () => (user ? fn() : navigation.navigate('Login'));

  return (
    <Screen>
      <Row style={{ justifyContent: 'space-between' }}>
        <View style={{ flex: 1 }}>
          <T size="h2">{user ? `Salam, ${user.display_name.split(' ')[0]}` : 'Salam!'}</T>
          <T muted size="small">{guest && !user ? 'Guest mode — offline basics' : 'Aaj main aap ki kya madad karoon?'}</T>
        </View>
        <ConnectionBadge />
      </Row>

      {connection === 'ai_unavailable' && status?.llm.is_test_mode ? (
        <Banner tone="warn" text="Test mode: no AI model key is configured on the server, so replies are basic. See Help → Setup to add a free key." action="Help" onAction={() => navigation.navigate('HelpAbout')} />
      ) : null}
      {connection === 'offline' ? (
        <Banner tone="warn" text="Offline: reminders, notes, saved memories and basic commands still work." action="What works?" onAction={() => navigation.navigate('OfflineMode')} />
      ) : null}

      <Card onPress={() => navigation.navigate('VoiceAssistant')} accessibilityLabel="AI Assistant" style={{ backgroundColor: t.colors.primary, borderColor: t.colors.primary }}>
        <T size="h3" style={{ color: '#fff' }}>✦ AI Assistant</T>
        <T style={{ color: '#E7F3F1' }}>Talk to your everyday AI assistant.</T>
        <T style={{ color: '#E7F3F1' }} size="small">سوال پوچھیں، ریمائنڈر لگائیں، نوٹس بنائیں</T>
      </Card>
      <Card onPress={needAccount(() => navigation.navigate('VoiceStudio'))} accessibilityLabel="Voice Studio">
        <T size="h3">🎙 Voice Studio</T>
        <T muted>Create and manage authorized voice profiles.</T>
      </Card>
      <Card onPress={() => navigation.navigate('ApnoSeBaat')} accessibilityLabel="Apno Se Baat">
        <T size="h3">♡ Apno Se Baat</T>
        <T muted>Preserve voice memories and start AI-simulated personal conversations.</T>
      </Card>

      <Section title="Quick actions" />
      <Row>
        <Button small title="Talk now" icon="🎙" onPress={() => navigation.navigate('VoiceAssistant')} />
        <Button small variant="secondary" title="Add a recording" onPress={needAccount(() => navigation.navigate('UploadRecording', { mode: 'memory' }))} />
        <Button small variant="secondary" title="Create reminder" onPress={() => navigation.navigate('ReminderCreate')} />
        <Button small variant="secondary" title="View memories" onPress={needAccount(() => navigation.navigate('OriginalMemories'))} />
        <Button small variant="ghost" title="Notes" onPress={() => navigation.navigate('Notes')} />
      </Row>

      <Section title="Next reminder" />
      <Card onPress={() => navigation.navigate('Tasks')}>
        {next ? (
          <>
            <T bold>{next.title}</T>
            <T muted size="small">{fmtWhen(next.due_at)}{next.recurrence !== 'none' ? ` · repeats ${next.recurrence}` : ''}</T>
          </>
        ) : (
          <T muted>No upcoming reminders. Try saying "Kal subah 8 baje mujhe reminder dena".</T>
        )}
      </Card>
    </Screen>
  );
}
