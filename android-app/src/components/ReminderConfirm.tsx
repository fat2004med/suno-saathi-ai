import React, { useState } from 'react';
import { errorMessage } from '../api/client';
import { useReminders } from '../services/reminders';
import { useTheme } from '../theme';
import { fmtWhen } from '../utils/format';
import { Banner, Button, Card, Row, T } from './ui';

/** Confirmation card for a reminder understood from speech/text. Nothing is
 * scheduled until the user confirms; success is only reported after the phone
 * actually scheduled it. */
export function ReminderConfirm({ data, onDone, onEdit }: {
  data: { title: string; due_at: string; recurrence: any; ambiguous?: boolean; notes?: string[] };
  onDone: (msg: string) => void;
  onEdit: () => void;
}) {
  const t = useTheme();
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  return (
    <Card style={{ borderColor: t.colors.accent }}>
      <T bold>Confirm reminder</T>
      <T>{data.title}</T>
      <T muted size="small">{fmtWhen(data.due_at)}{data.recurrence && data.recurrence !== 'none' ? ` · repeats ${data.recurrence}` : ''}</T>
      {data.ambiguous ? <Banner tone="warn" text={`Please check the time: ${(data.notes || []).join('; ') || 'it was not fully clear'}.`} /> : null}
      {err ? <Banner tone="error" text={err} /> : null}
      <Row>
        <Button
          small
          title="Confirm"
          loading={busy}
          onPress={async () => {
            setBusy(true);
            setErr(null);
            try {
              const r = await useReminders.getState().add({ title: data.title, due_at: data.due_at, recurrence: data.recurrence || 'none' });
              onDone(`✓ Reminder scheduled: "${r.reminder.title}" — ${fmtWhen(r.reminder.due_at)}${r.exact ? '' : ' (approximate time: allow exact alarms in Settings for precise timing)'}`);
            } catch (e) {
              setErr(`Could not schedule: ${errorMessage(e)}`);
            } finally {
              setBusy(false);
            }
          }}
        />
        <Button small variant="secondary" title="Edit" onPress={onEdit} />
        <Button small variant="ghost" title="Cancel" onPress={() => onDone('Reminder cancelled.')} />
      </Row>
    </Card>
  );
}
