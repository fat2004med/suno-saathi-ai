/**
 * Offline command understanding (mirrors backend/app/ai/intent.py).
 * Lets reminders, notes, time/date, calculations and navigation work without
 * the server or internet.
 */
import type { IntentResult, Recurrence } from '../types';

const WEEKDAYS: Record<string, number> = {
  monday: 1, peer: 1, pir: 1, tuesday: 2, mangal: 2, wednesday: 3, budh: 3, bud: 3,
  thursday: 4, jumerat: 4, jumeraat: 4, friday: 5, juma: 5, jumma: 5, saturday: 6, hafta: 6, haftay: 6,
  sunday: 0, itwar: 0, itwaar: 0,
};

const NAV_TARGETS: Record<string, string[]> = {
  voice_studio: ['voice studio', 'وائس اسٹوڈیو'],
  apno_se_baat: ['apno se baat', 'apnon se baat', 'memories', 'yaadein', 'یادیں', 'اپنوں سے بات'],
  reminders: ['reminders', 'reminder list', 'tasks', 'task manager', 'kaam'],
  settings: ['settings', 'setting', 'سیٹنگ'],
  privacy: ['privacy', 'پرائیویسی'],
  history: ['history', 'conversation history', 'purani baatein'],
  assistant: ['assistant', 'chat'],
};

const pad = (n: number) => String(n).padStart(2, '0');

export function toLocalIso(d: Date): string {
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

export function parseLocalIso(s: string): Date {
  const m = s.match(/^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})/);
  if (!m) return new Date(s);
  return new Date(+m[1], +m[2] - 1, +m[3], +m[4], +m[5], 0, 0);
}

/** Safe arithmetic evaluator (no eval). Supports + - * / % ** and parentheses. */
export function safeEval(expr: string): number {
  const tokens = expr.match(/\d+(?:\.\d+)?|\*\*|[+\-*/%()]/g);
  if (!tokens || tokens.join('') !== expr.replace(/\s+/g, '')) throw new Error('unsupported');
  let i = 0;
  const peek = () => tokens[i];
  const next = () => tokens[i++];
  const primary = (): number => {
    const t = next();
    if (t === '(') {
      const v = add();
      if (next() !== ')') throw new Error('paren');
      return v;
    }
    if (t === '-') return -primary();
    if (t === '+') return primary();
    if (t !== undefined && /^\d/.test(t)) return parseFloat(t);
    throw new Error('syntax');
  };
  const power = (): number => {
    const b = primary();
    if (peek() === '**') {
      next();
      const e = power();
      if (Math.abs(e) > 100) throw new Error('exponent too large');
      return Math.pow(b, e);
    }
    return b;
  };
  const mul = (): number => {
    let v = power();
    while (peek() === '*' || peek() === '/' || peek() === '%') {
      const op = next();
      const r = power();
      v = op === '*' ? v * r : op === '/' ? v / r : v % r;
    }
    return v;
  };
  const add = (): number => {
    let v = mul();
    while (peek() === '+' || peek() === '-') {
      const op = next();
      const r = mul();
      v = op === '+' ? v + r : v - r;
    }
    return v;
  };
  const v = add();
  if (i !== tokens.length) throw new Error('trailing');
  if (!isFinite(v)) throw new Error('not finite');
  return v;
}

function extractMath(text: string): string | null {
  let t = ` ${text.toLowerCase()} `;
  const rep: [string, string][] = [
    ['×', '*'], ['÷', '/'], [' x ', ' * '], ['multiplied by', '*'], ['times', '*'], ['guna', '*'],
    ['divided by', '/'], ['taqseem', '/'], ['plus', '+'], ['jama', '+'], ['minus', '-'], ['manfi', '-'],
  ];
  for (const [a, b] of rep) t = t.split(a).join(b);
  const cands = (t.match(/[\d.\s+\-*/%()]+/g) || [])
    .map(c => c.trim())
    .filter(c => /\d/.test(c) && /[+\-*/%]/.test(c));
  if (!cands.length) return null;
  return cands.sort((a, b) => b.length - a.length)[0];
}

// group 1 = non-digit prefix (no lookbehind needed), 2 = hour, 3 = minutes, 4 = suffix
const TIME_RE = /(^|[^\d])(\d{1,2})(?:[:.](\d{2}))?\s*(am|pm|a\.m\.|p\.m\.|baje|bajay|bjy|bje|o'?clock|بجے)?/gi;
const REL_RE = /(\d+)\s*(minute|minutes|mins|min|minat|mint|ghante|ghanta|ghantay|hours|hour|hrs|din|days|day)\s*(baad|bad|later|mein|me|بعد)?/i;

export interface ParsedReminder {
  title: string;
  due_at: string;
  recurrence: Recurrence;
  ambiguous: boolean;
  notes: string[];
}

export function parseReminder(text: string, now: Date = new Date()): ParsedReminder {
  const t = text.toLowerCase();
  let ambiguous = false;
  const notes: string[] = [];
  let due: Date | null = null;

  const rel = t.match(REL_RE);
  if (rel && (rel[3] || /\bin\s+\d+/.test(t))) {
    const n = parseInt(rel[1], 10);
    const unit = rel[2];
    if (/^(min|mint|minat)/.test(unit)) due = new Date(now.getTime() + n * 60000);
    else if (/^(ghant|hour|hr)/.test(unit)) due = new Date(now.getTime() + n * 3600000);
    else {
      due = new Date(now);
      due.setDate(due.getDate() + n);
      due.setHours(9, 0, 0, 0);
      ambiguous = true;
    }
  }
  let dayOffset = 0;
  if (!due) {
    if (/\b(parson|parsoon|day after tomorrow)\b|پرسوں/.test(t)) dayOffset = 2;
    else if (/\b(kal|tomorrow|kl)\b|کل/.test(t)) dayOffset = 1;
    const base = new Date(now);
    base.setDate(base.getDate() + dayOffset);
    for (const [name, wd] of Object.entries(WEEKDAYS)) {
      if (new RegExp(`\\b${name}\\b`).test(t)) {
        const delta = (wd - now.getDay() + 7) % 7 || 7;
        base.setTime(now.getTime());
        base.setDate(now.getDate() + delta);
        break;
      }
    }
    let hour = 9;
    let minute = 0;
    let found: RegExpExecArray | null = null;
    TIME_RE.lastIndex = 0;
    let m: RegExpExecArray | null;
    const timeWords = /(subah|sobah|morning|shaam|sham|evening|raat|night|dopahar|afternoon|baje)/.test(t);
    while ((m = TIME_RE.exec(t))) {
      const num = parseInt(m[2], 10);
      const suffix = (m[4] || '').toLowerCase();
      const before = t.slice(0, m.index + m[1].length);
      if (!suffix && !/\b(at|pe|par|ko)\s*$/.test(before) && !timeWords) continue;
      if (num >= 0 && num <= 23) {
        found = m;
        break;
      }
    }
    if (found) {
      hour = parseInt(found[2], 10);
      minute = parseInt(found[3] || '0', 10);
      const suffix = (found[4] || '').toLowerCase().replace(/\./g, '');
      if (suffix === 'pm' && hour < 12) hour += 12;
      else if (suffix === 'am' && hour === 12) hour = 0;
      else if (suffix !== 'am' && suffix !== 'pm' && hour <= 12) {
        if (/\b(subah|sobah|morning|fajr)\b|صبح/.test(t)) hour = hour === 12 ? 0 : hour;
        else if (/\b(dopahar|dopehar|afternoon|noon)\b|دوپہر/.test(t)) hour = hour === 12 ? 12 : hour < 6 ? hour + 12 : hour;
        else if (/\b(shaam|sham|evening|raat|night|maghrib|isha)\b|شام|رات/.test(t)) {
          hour = hour < 12 ? hour + 12 : hour;
          if (hour === 24) hour = 0;
        } else {
          ambiguous = true;
          notes.push('AM/PM was not specified');
          if (hour >= 1 && hour <= 6) hour += 12;
        }
      }
    } else {
      ambiguous = true;
      notes.push('No time was given; 9:00 was assumed');
    }
    due = new Date(base);
    due.setHours(hour, minute, 0, 0);
    if (due.getTime() <= now.getTime() && dayOffset === 0) {
      due.setDate(due.getDate() + 1);
      notes.push('That time has passed today, so tomorrow was used');
    }
  }
  let recurrence: Recurrence = 'none';
  if (/(har roz|rozana|roz|daily|every day|everyday|روزانہ|ہر روز)/.test(t)) recurrence = 'daily';
  else if (/(har hafte|har haftay|weekly|every week|ہر ہفتے)/.test(t)) recurrence = 'weekly';
  else if (/(har mahine|monthly|every month|ہر مہینے)/.test(t)) recurrence = 'monthly';
  return { title: reminderTitle(text), due_at: toLocalIso(due), recurrence, ambiguous, notes };
}

const STRIP = [
  /remind me (to|about)?/gi, /set (a )?reminder( for| to)?/gi, /reminder (set )?(karo|kar do|dena|de dena|lagao|laga do)/gi,
  /ka reminder( dena| de dena| set karo| lagao)?/gi, /ki reminder/gi, /yaad (dilana|dila dena|dilao|karwana)/gi,
  /mujhe/gi, /mujhay/gi, /please/gi, /plz/gi, /\b(aaj|kal|parson|today|tomorrow)\b/gi,
  /\b(subah|shaam|sham|raat|dopahar|morning|evening|night|afternoon)\b/gi,
  /\d{1,2}([:.]\d{2})?\s*(am|pm|baje|bajay|o'?clock)?/gi, /\b(at|pe|par|ko|ke|ki|ka|baje|bajay)\b/gi,
  /\b(har roz|rozana|daily|every day|weekly|every week|monthly|every month)\b/gi,
  /\b(minute|minutes|mins|ghante|hours?|baad|later|in)\b/gi, /\breminder\b/gi, /\bdena\b/gi, /\bkarne\b/gi, /\bkarna\b/gi,
  /یاد دلانا/g, /یاد دلا دینا/g, /ریمائنڈر/g,
];

function reminderTitle(text: string): string {
  let t = text;
  for (const p of STRIP) t = t.replace(p, ' ');
  t = t.replace(/[\s.,!?،۔]+/g, ' ').trim().replace(/^-+|-+$/g, '').trim();
  if (t.length < 2) return 'Reminder';
  return t.charAt(0).toUpperCase() + t.slice(1, 120);
}

export function detectIntent(text: string, now: Date = new Date()): IntentResult {
  const t = text.toLowerCase().trim();
  if (/(remind|reminder|yaad dila|یاد دلا|ریمائنڈر)/.test(t) && !/(show|list|dikhao|dekhao|batao|kitne|mere reminders|my reminders)/.test(t)) {
    return { name: 'create_reminder', data: parseReminder(text, now), needs_confirmation: true };
  }
  if (/(show|list|dikhao|batao|mere|my).*(reminders|tasks)|(reminders|tasks).*(dikhao|batao|show)/.test(t)) {
    return { name: 'list_reminders', data: {}, needs_confirmation: false };
  }
  if (/(schedule|aaj ka plan|aaj kya karna)/.test(t)) return { name: 'list_reminders', data: { scope: 'today' }, needs_confirmation: false };
  if (/(note (karo|kar lo|likho|save)|note:|save (a )?note|likh lo|نوٹ)/.test(t)) {
    let content = text.trim().replace(/^(please\s+)?(note( karo| kar lo| likho| save karo)?:?|save (a )?note:?|likh lo:?)\s*/i, '');
    content = content.replace(/\s*(note (karo|kar lo|likho)|likh lo)\s*$/i, '').trim();
    return { name: 'create_note', data: { content: content || text.trim() }, needs_confirmation: false };
  }
  if (/\b(time|waqt|kitne baje)\b|ٹائم|وقت/.test(t) && /(kya|what|batao|hai|کیا)/.test(t)) {
    return { name: 'time', data: { now: now.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) }, needs_confirmation: false };
  }
  if (/\b(date|tareekh|tarikh|aaj kya din|which day|what day)\b|تاریخ/.test(t)) {
    return { name: 'date', data: { today: now.toDateString() }, needs_confirmation: false };
  }
  const expr = extractMath(t);
  if (expr && (/(calculate|calc|hisab|kitna|kitne|what is|=|\?)/.test(t) || /^[\d.\s+\-*/%()]+$/.test(t))) {
    try {
      let v = safeEval(expr);
      v = Number.isInteger(v) ? v : Math.round(v * 1e6) / 1e6;
      return { name: 'calculate', data: { expression: expr, result: v }, needs_confirmation: false };
    } catch {
      /* fall through */
    }
  }
  if (/(open|kholo|khol do|chalo|go to|le chalo|کھولو)/.test(t)) {
    for (const [target, kws] of Object.entries(NAV_TARGETS)) {
      if (kws.some(k => t.includes(k))) return { name: 'navigate', data: { target }, needs_confirmation: false };
    }
  }
  return { name: 'chat', data: {}, needs_confirmation: false };
}
