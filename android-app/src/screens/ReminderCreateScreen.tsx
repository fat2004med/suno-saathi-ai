import React, { useMemo, useState } from 'react';
import { errorMessage } from '../api/client';
import { Profiles } from '../api/endpoints';
import { Banner, Button, Card, ChipRow, Field, Row, Screen, T } from '../components/ui';
import type { ScreenProps } from '../navigation/types';
import { useLoader } from '../services/hooks';
import { useReminders } from '../services/reminders';
import { useAuth } from '../store/auth';
import type { Recurrence } from '../types';
import { fmtWhen } from '../utils/format';
import { parseLocalIso, parseReminder, toLocalIso } from '../utils/intent';

const pad = (n: number) => String(n).padStart(2, '0');

export function ReminderCreateScreen({ navigation, route }: ScreenProps<'ReminderCreate'>) {
  const { items, add, update } = useReminders();
  const editing = route.params?.reminderId ? items.find(r => r.id === route.params!.reminderId) : undefined;
  const initial = useMemo(() => {
    const due = editing?.due_at || route.params?.due_at || toLocalIso(new Date(Date.now() + 3600000));
    return parseLocalIso(due);
  }, [editing, route.params?.due_at]);
  const user = useAuth(s => s.user);
  const [title, setTitle] = useState(editing?.title || route.params?.title || '');
  const [notes, setNotes] = useState(editing?.notes || '');
  const [date, setDate] = useState(`${initial.getFullYear()}-${pad(initial.getMonth() + 1)}-${pad(initial.getDate())}`);
  const [time, setTime] = useState(`${pad(initial.getHours())}:${pad(initial.getMinutes())}`);
  const [recurrence, setRecurrence] = useState<Recurrence>((editing?.recurrence || route.params?.recurrence || 'none') as Recurrence);
  const [voiceProfile, setVoiceProfile] = useState<string>(editing?.voice_profile_id || '');
  const [quick, setQuick] = useState('');
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [warn, setWarn] = useState<string | null>(null);
  const profiles = useLoader(async () => (user ? (await Profiles.list().catch(() => [])).filter(p => p.status === 'approved' && p.permissions.some(x => x.use_case === 'read_reminders' && x.allowed)) : []), [user?.id]);

  const applyQuick = () => {
    if (!quick.trim()) return;
    const p = parseReminder(quick);
    setTitle(p.title);
    const d = parseLocalIso(p.due_at);
    setDate(`${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`);
    setTime(`${pad(d.getHours())}:${pad(d.getMinutes())}`);
    setRecurrence(p.recurrence);
    setWarn(p.ambiguous ? `Please check the time — ${p.notes.join('; ')}.` : null);
  };

  const save = async () => {
    setErr(null);
    if (!title.trim()) return setErr('Please enter what to remind you about.');
    if (!/^\d{4}-\d{2}-\d{2}$/.test(date) || !/^\d{1,2}:\d{2}$/.test(time)) return setErr('Use date YYYY-MM-DD and time HH:MM (24-hour).');
    const [hh, mm] = time.split(':').map(Number);
    if (hh > 23 || mm > 59) return setErr('Time must be between 00:00 and 23:59.');
    const due = `${date}T${pad(hh)}:${pad(mm)}`;
    if (parseLocalIso(due).getTime() < Date.now() && recurrence === 'none') return setErr('That time has already passed.');
    setBusy(true);
    try {
      if (editing) await update(editing.id, { title: title.trim(), notes, due_at: due, recurrence, voice_profile_id: voiceProfile || null });
      else await add({ title: title.trim(), notes, due_at: due, recurrence, voice_profile_id: voiceProfile || null });
      navigation.goBack();
    } catch (e) {
      setErr(`Could not schedule the reminder: ${errorMessage(e)}`);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Screen>
      {!editing ? (
        <Card>
          <Field label="Quick add (Urdu/Roman Urdu/English)" value={quick} onChangeText={setQuick} placeholder="Kal 9 baje assignment submit karne ka reminder" onSubmitEditing={applyQuick} />
          <Button small variant="secondary" title="Understand" onPress={applyQuick} />
        </Card>
      ) : null}
      {warn ? <Banner tone="warn" text={warn} /> : null}
      {err ? <Banner tone="error" text={err} /> : null}
      <Field label="Remind me to…" value={title} onChangeText={setTitle} />
      <Row>
        <Field label="Date" value={date} onChangeText={setDate} placeholder="YYYY-MM-DD" style={{ minWidth: 150 }} />
        <Field label="Time (24h)" value={time} onChangeText={setTime} placeholder="HH:MM" style={{ minWidth: 100 }} />
      </Row>
      <T size="small" muted>Will remind: {/^\d{4}-\d{2}-\d{2}$/.test(date) && /^\d{1,2}:\d{2}$/.test(time) ? fmtWhen(`${date}T${time.padStart(5, '0')}`) : '—'}</T>
      <T bold>Repeat</T>
      <ChipRow options={[{ label: 'Once', value: 'none' }, { label: 'Daily', value: 'daily' }, { label: 'Weekly', value: 'weekly' }, { label: 'Monthly', value: 'monthly' }]} value={recurrence} onChange={setRecurrence} />
      <Field label="Notes (optional)" value={notes} onChangeText={setNotes} multiline />
      {profiles.data && profiles.data.length ? (
        <>
          <T bold>Read aloud with</T>
          <ChipRow options={[{ label: 'Assistant voice', value: '' }, ...profiles.data.map(p => ({ label: `${p.display_name} (AI)`, value: p.id }))]} value={voiceProfile} onChange={setVoiceProfile} />
          <T size="tiny" muted>Only profiles where you enabled "Read reminders" are shown.</T>
        </>
      ) : null}
      <Button title={editing ? 'Save' : 'Schedule reminder'} onPress={save} loading={busy} />
    </Screen>
  );
}
