import React, { useEffect, useState } from 'react';
import { Alert, Pressable, Text, View } from 'react-native';
import { errorMessage } from '../api/client';
import { Speech } from '../api/endpoints';
import { Banner, Button, Card, Chip, Empty, Row, Screen, T } from '../components/ui';
import { isServerReachable } from '../services/connection';
import { NativeReminders } from '../services/native';
import { playFile, speakWithDevice } from '../services/player';
import { useReminders } from '../services/reminders';
import { useAuth } from '../store/auth';
import { useTheme } from '../theme';
import type { Reminder } from '../types';
import { fmtWhen } from '../utils/format';

export function TaskManagerScreen({ navigation }: any) {
  const t = useTheme();
  const { items, loaded, load, complete, remove, sync } = useReminders();
  const user = useAuth(s => s.user);
  const [filter, setFilter] = useState<'pending' | 'done'>('pending');
  const [exact, setExact] = useState(true);
  const [notif, setNotif] = useState(true);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    if (!loaded) load();
    NativeReminders.canScheduleExact().then(setExact).catch(() => undefined);
    NativeReminders.notificationsEnabled().then(setNotif).catch(() => undefined);
  }, [loaded, load]);

  const list = items
    .filter(r => !r.deleted && (filter === 'pending' ? !r.completed : r.completed))
    .sort((a, b) => a.due_at.localeCompare(b.due_at));

  const readAloud = async (r: Reminder) => {
    setErr(null);
    const text = `Reminder: ${r.title}. ${fmtWhen(r.due_at)}.`;
    if (user && isServerReachable()) {
      try {
        // uses the reminder's authorized profile voice if one is set (permission enforced by the server)
        const a = await Speech.speak(text, r.voice_profile_id, r.voice_profile_id ? 'read_reminders' : 'assistant');
        return await playFile(a.url, a.label);
      } catch (e) {
        if (r.voice_profile_id) setErr(`${errorMessage(e)} Using the default voice.`);
      }
    }
    speakWithDevice(text);
  };

  return (
    <Screen>
      {!notif ? <Banner tone="warn" text="Notifications are off for Suno Saathi, so reminders can't alert you. Enable them in Android Settings." /> : null}
      {!exact ? <Banner tone="warn" text="Exact alarms are not allowed, so reminders may arrive a few minutes late." action="Allow" onAction={() => NativeReminders.openExactAlarmSettings()} /> : null}
      {err ? <Banner tone="warn" text={err} /> : null}
      <Row style={{ justifyContent: 'space-between' }}>
        <Row>
          <Chip label="Pending" selected={filter === 'pending'} onPress={() => setFilter('pending')} />
          <Chip label="Completed" selected={filter === 'done'} onPress={() => setFilter('done')} />
        </Row>
        <Button small title="＋ New" onPress={() => navigation.navigate('ReminderCreate')} />
      </Row>
      <T size="small" muted>Tip: in the assistant say "Kal subah 8 baje mujhe reminder dena". Reminders work offline once created.</T>
      {!list.length ? <Empty title={filter === 'pending' ? 'Nothing pending' : 'Nothing completed yet'} /> : null}
      {list.map(r => (
        <Card key={r.id}>
          <View style={{ flexDirection: 'row', gap: 12, alignItems: 'flex-start' }}>
            <Pressable
              accessibilityRole="checkbox"
              accessibilityState={{ checked: r.completed }}
              onPress={() => complete(r.id, !r.completed).catch(e => setErr(errorMessage(e)))}
              style={{ width: 26, height: 26, borderRadius: 13, borderWidth: 2, borderColor: t.colors.primary, alignItems: 'center', justifyContent: 'center', marginTop: 2, backgroundColor: r.completed ? t.colors.primary : 'transparent' }}>
              {r.completed ? <Text style={{ color: '#fff', fontWeight: '800' }}>✓</Text> : null}
            </Pressable>
            <View style={{ flex: 1, gap: 2 }}>
              <T bold style={r.completed ? { textDecorationLine: 'line-through' } : undefined}>{r.title}</T>
              <T size="small" muted>{fmtWhen(r.due_at)}{r.recurrence !== 'none' ? ` · repeats ${r.recurrence}` : ''}{r.synced ? '' : ' · not synced yet'}</T>
              {r.notes ? <T size="small">{r.notes}</T> : null}
            </View>
          </View>
          <Row>
            <Button small variant="ghost" title="🔊 Read" onPress={() => readAloud(r)} />
            <Button small variant="ghost" title="Edit" onPress={() => navigation.navigate('ReminderCreate', { reminderId: r.id })} />
            <Button small variant="ghost" title="Delete" onPress={() => Alert.alert('Delete reminder?', r.title, [{ text: 'Cancel', style: 'cancel' }, { text: 'Delete', style: 'destructive', onPress: () => remove(r.id) }])} />
          </Row>
        </Card>
      ))}
      {user ? <Button small variant="ghost" title="Sync now" onPress={() => sync()} /> : null}
    </Screen>
  );
}
