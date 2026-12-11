jest.mock('../src/services/native', () => ({
  NativeReminders: { schedule: jest.fn(async () => ({ scheduled: true, exact: true })), cancel: jest.fn(async () => true) },
  ensureNotificationPermission: jest.fn(async () => true),
}));
jest.mock('../src/services/connection', () => ({ isServerReachable: () => false }));
jest.mock('react-native-keychain', () => ({ getGenericPassword: jest.fn(), setGenericPassword: jest.fn(), resetGenericPassword: jest.fn(), ACCESSIBLE: {} }));

import { NativeReminders } from '../src/services/native';
import { getLocalNotes, respondOffline } from '../src/services/offlineAssistant';
import { useReminders } from '../src/services/reminders';

describe('offline assistant', () => {
  it('answers time, calculations and saves notes locally', async () => {
    expect((await respondOffline('12 * 7 kitna hai?', 'roman_ur')).text).toContain('84');
    const r = await respondOffline('note karo: chai ki patti lani hai', 'roman_ur');
    expect(r.text).toBe('Note save ho gaya.');
    expect((await getLocalNotes())[0].content).toBe('chai ki patti lani hai');
  });

  it('never claims a reminder was set before confirmation', async () => {
    const r = await respondOffline('Kal subah 8 baje mujhe reminder dena', 'roman_ur');
    expect(r.intent?.name).toBe('create_reminder');
    expect(r.text).toMatch(/^Kya main yeh reminder bana doon\?/);
    expect(NativeReminders.schedule).not.toHaveBeenCalled();
  });

  it('shows crisis helplines offline', async () => {
    const r = await respondOffline('I want to end my life', 'en');
    expect(r.crisis).toBe(true);
    expect(r.text).toContain('1166');
  });

  it('is honest about needing online AI', async () => {
    expect((await respondOffline('Explain quantum physics', 'en')).text).toMatch(/online AI/);
  });
});

describe('local reminders', () => {
  it('schedules a native alarm and stores it', async () => {
    await useReminders.getState().load();
    const due = new Date(Date.now() + 3600_000);
    const pad = (n: number) => String(n).padStart(2, '0');
    const iso = `${due.getFullYear()}-${pad(due.getMonth() + 1)}-${pad(due.getDate())}T${pad(due.getHours())}:${pad(due.getMinutes())}`;
    const { reminder, exact } = await useReminders.getState().add({ title: 'Dawai', due_at: iso, recurrence: 'daily' });
    expect(exact).toBe(true);
    expect(NativeReminders.schedule).toHaveBeenCalledWith(reminder.client_id, 'Dawai', expect.any(String), expect.any(Number), 'daily');
    await useReminders.getState().complete(reminder.id, true);
    expect(NativeReminders.cancel).toHaveBeenCalledWith(reminder.client_id);
    await useReminders.getState().remove(reminder.id);
    expect(useReminders.getState().items.find(x => x.id === reminder.id)).toBeUndefined();
  });
});
