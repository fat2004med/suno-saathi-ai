/**
 * Offline assistant: works with no server and no internet.
 * Handles predefined commands (reminders, notes, time, date, calculations,
 * navigation) and gives honest, basic supportive replies. It says clearly when
 * a question needs the online AI.
 */
import AsyncStorage from '@react-native-async-storage/async-storage';
import { Notes } from '../api/endpoints';
import { useAuth } from '../store/auth';
import type { IntentResult, Lang, Note } from '../types';
import { fmtWhen, uid } from '../utils/format';
import { detectIntent } from '../utils/intent';
import { detectLanguage } from '../utils/lang';
import { crisisText, isCrisis } from '../utils/safety';
import { isServerReachable } from './connection';
import { useReminders } from './reminders';

const SUPPORT: Record<string, { ur: string; roman_ur: string; en: string; words: RegExp }> = {
  sadness: {
    words: /(sad|udaas|udas|dukhi|dukh|rona|اداس|دکھ)/i,
    ur: 'مجھے افسوس ہے کہ آپ کا دل اداس ہے۔ آپ کے احساسات اہم ہیں۔ کسی قریبی شخص سے بات کرنا بھی مدد دے سکتا ہے۔',
    roman_ur: 'Mujhe afsos hai ke aap ka dil udaas hai. Aap ke ehsasaat ahem hain. Kisi qareebi shakhs se baat karna bhi madad de sakta hai.',
    en: "I'm sorry you're feeling low. Your feelings matter. Talking to someone close to you can help too.",
  },
  stress: {
    words: /(stress|pareshan|tension|fikr|fikar|anxious|پریشان|ٹینشن)/i,
    ur: 'ایک گہری سانس لیں۔ مسئلے کو چھوٹے قدموں میں بانٹیں — سب سے پہلے کون سا کام ضروری ہے؟',
    roman_ur: 'Aik gehri saans lein. Masle ko chhote qadmon mein baantein — sab se pehle kaun sa kaam zaroori hai?',
    en: "Take a slow breath. Let's break it into small steps — what's the most urgent thing first?",
  },
};

const OFFLINE_MSG = {
  ur: 'یہ سوال آن لائن AI کے بغیر جواب نہیں دیا جا سکتا۔ آف لائن میں ریمائنڈر، نوٹس، وقت، تاریخ اور حساب میں مدد کر سکتی ہوں۔',
  roman_ur: 'Yeh sawal online AI ke baghair jawab nahi diya ja sakta. Offline mein reminders, notes, time, date aur hisab mein madad kar sakti hoon.',
  en: "I can't answer that without the online AI. Offline, I can help with reminders, notes, time, date and calculations.",
};

export interface LocalReply {
  text: string;
  intent: IntentResult | null;
  lang: Lang;
  crisis?: boolean;
}

function pick(lang: Lang, v: { ur: string; roman_ur: string; en: string }) {
  return lang === 'ur' ? v.ur : lang === 'en' ? v.en : v.roman_ur;
}

// ------------------------------------------------------------------ local notes
const notesKey = () => `suno.notes.local.${useAuth.getState().user?.id || 'guest'}`;

export async function getLocalNotes(): Promise<Note[]> {
  try {
    return JSON.parse((await AsyncStorage.getItem(notesKey())) || '[]');
  } catch {
    return [];
  }
}

export async function saveNoteAnywhere(content: string): Promise<Note> {
  if (useAuth.getState().accessToken && isServerReachable()) {
    try {
      return await Notes.create(content);
    } catch {
      /* fall back to local */
    }
  }
  const now = new Date().toISOString();
  const n: Note = { id: uid('note'), title: content.slice(0, 60), content, profile_id: null, recording_id: null, created_at: now, updated_at: now, local: true };
  const all = [n, ...(await getLocalNotes())];
  await AsyncStorage.setItem(notesKey(), JSON.stringify(all));
  return n;
}

export async function deleteLocalNote(id: string): Promise<void> {
  const all = (await getLocalNotes()).filter(n => n.id !== id);
  await AsyncStorage.setItem(notesKey(), JSON.stringify(all));
}

/** Upload notes written offline once the server is reachable. */
export async function syncLocalNotes(): Promise<void> {
  if (!useAuth.getState().accessToken || !isServerReachable()) return;
  const local = await getLocalNotes();
  const remaining: Note[] = [];
  for (const n of local) {
    try {
      await Notes.create(n.content, n.title);
    } catch {
      remaining.push(n);
    }
  }
  await AsyncStorage.setItem(notesKey(), JSON.stringify(remaining));
}

// ------------------------------------------------------------------ respond
export async function respondOffline(text: string, preferred: Lang): Promise<LocalReply> {
  const detected = detectLanguage(text);
  const lang: Lang = detected === 'en' && preferred !== 'en' ? 'en' : detected === 'pa' ? 'roman_ur' : detected;
  if (isCrisis(text)) return { text: crisisText(lang), intent: null, lang, crisis: true };
  const intent = detectIntent(text);
  const d = intent.data;
  const ur = lang === 'ur';
  const ro = lang === 'roman_ur';
  switch (intent.name) {
    case 'time':
      return { text: ur ? `ابھی ${d.now} ہوئے ہیں۔` : ro ? `Abhi ${d.now} hue hain.` : `It's ${d.now}.`, intent, lang };
    case 'date':
      return { text: ur ? `آج ${d.today} ہے۔` : ro ? `Aaj ${d.today} hai.` : `Today is ${d.today}.`, intent, lang };
    case 'calculate':
      return { text: `${d.expression} = ${d.result}`, intent, lang };
    case 'create_reminder': {
      const when = fmtWhen(d.due_at);
      const t = ur
        ? `کیا میں یہ ریمائنڈر بنا دوں؟ «${d.title}» — ${when}`
        : ro
        ? `Kya main yeh reminder bana doon? "${d.title}" — ${when}`
        : `Shall I create this reminder? "${d.title}" — ${when}`;
      return { text: d.ambiguous ? `${t} (${ro || ur ? 'waqt check kar lein' : 'please check the time'})` : t, intent, lang };
    }
    case 'list_reminders': {
      const items = useReminders.getState().items.filter(r => !r.completed && !r.deleted).slice(0, 5);
      if (!items.length) return { text: ur ? 'کوئی ریمائنڈر باقی نہیں۔' : ro ? 'Koi reminder baqi nahi.' : 'You have no pending reminders.', intent, lang };
      return { text: items.map(r => `• ${r.title} — ${fmtWhen(r.due_at)}`).join('\n'), intent, lang };
    }
    case 'create_note': {
      await saveNoteAnywhere(d.content);
      return { text: ur ? 'نوٹ محفوظ ہو گیا۔' : ro ? 'Note save ho gaya.' : 'Note saved.', intent, lang };
    }
    case 'navigate':
      return { text: ur ? 'ٹھیک ہے، کھول رہی ہوں۔' : ro ? 'Theek hai, khol rahi hoon.' : 'Okay, opening it.', intent, lang };
    default:
      break;
  }
  for (const v of Object.values(SUPPORT)) {
    if (v.words.test(text)) return { text: pick(lang, v), intent: null, lang };
  }
  if (/(assalam|salam|hello|^hi\b|aoa|السلام)/i.test(text)) {
    return {
      text: pick(lang, {
        ur: 'وعلیکم السلام! میں ساتھی ہوں۔ آف لائن موڈ میں بنیادی کام کر سکتی ہوں۔',
        roman_ur: 'Walaikum Assalam! Main Saathi hoon. Offline mode mein basic kaam kar sakti hoon.',
        en: "Hello! I'm Saathi. In offline mode I can do the basics.",
      }),
      intent: null,
      lang,
    };
  }
  return { text: pick(lang, OFFLINE_MSG), intent: null, lang };
}
