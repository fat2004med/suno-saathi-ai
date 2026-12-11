/** Mirrors backend/tests/test_units.py so phone and server understand commands the same way. */
import { detectIntent, parseReminder, safeEval } from '../src/utils/intent';
import { detectLanguage } from '../src/utils/lang';
import { isCrisis } from '../src/utils/safety';

const NOW = new Date(2026, 11, 11, 22, 0); // Fri 11 Dec 2026, 10 PM local

describe('reminder parsing', () => {
  it.each([
    ['Kal subah 8 baje mujhe reminder dena.', '2026-12-12T08:00', false],
    ['Kal mujhe 9 baje assignment submit karne ka reminder dena.', '2026-12-12T09:00', true],
    ['remind me tomorrow at 9 pm to call Ali', '2026-12-12T21:00', false],
    ['aaj shaam 5 baje yaad dilana', '2026-12-12T17:00', false],
    ['10 minute baad reminder dena chai', '2026-12-11T22:10', false],
    ['remind me in 2 hours to sleep', '2026-12-12T00:00', false],
    ['parson raat 10 baje reminder', '2026-12-13T22:00', false],
    ['remind me to buy 2 eggs tomorrow', '2026-12-12T09:00', true],
  ])('%s', (text, due, amb) => {
    const r = parseReminder(text, NOW);
    expect(r.due_at).toBe(due);
    expect(r.ambiguous).toBe(amb);
  });

  it('extracts title and recurrence', () => {
    expect(parseReminder('Kal mujhe 9 baje assignment submit karne ka reminder dena.', NOW).title.toLowerCase()).toContain('assignment submit');
    expect(parseReminder('har roz subah 7 baje dawai ka reminder', NOW).recurrence).toBe('daily');
  });
});

describe('intents', () => {
  it('detects common commands', () => {
    expect(detectIntent('Assalam o Alaikum, mujhe aaj ka schedule batao.', NOW).name).toBe('list_reminders');
    expect(detectIntent('2+2*3', NOW).data.result).toBe(8);
    expect(detectIntent('apno se baat kholo', NOW).data.target).toBe('apno_se_baat');
    expect(detectIntent('note karo: doodh lana hai', NOW)).toMatchObject({ name: 'create_note', data: { content: 'doodh lana hai' } });
    expect(detectIntent('Explain photosynthesis in simple Urdu', NOW).name).toBe('chat');
    expect(detectIntent('Kal subah 8 baje mujhe reminder dena', NOW).needs_confirmation).toBe(true);
  });
  it('safe evaluator rejects code', () => {
    expect(() => safeEval("alert('x')")).toThrow();
    expect(() => safeEval('9**9999')).toThrow();
    expect(safeEval('(2+3)*4')).toBe(20);
  });
});

describe('language & safety', () => {
  it.each([
    ['آج کا موسم کیسا ہے؟', 'ur'],
    ['Mujhe aaj ka schedule batao', 'roman_ur'],
    ['Explain this topic in simple Urdu.', 'en'],
    ['ਸਤ ਸ੍ਰੀ ਅਕਾਲ', 'pa'],
  ])('%s -> %s', (text, lang) => expect(detectLanguage(text)).toBe(lang));

  it('detects crisis language offline', () => {
    expect(isCrisis('mujhe khudkushi ka khayal aata hai')).toBe(true);
    expect(isCrisis('میں خودکشی کے بارے میں سوچ رہا ہوں')).toBe(true);
    expect(isCrisis('I want to kill this bug')).toBe(false);
  });
});
