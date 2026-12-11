import type { Lang } from '../types';

const ROMAN_URDU = new Set(
  (
    'hai hain hoon hun mein main mujhe mujh mera meri mere aap ap tum kya kyun kaise kesay kaisay nahi nahin acha achha ' +
    'theek thik batao bataen karo karna kar dena do kal aaj subah shaam raat baje bohat bahut bohot dil udaas pareshan ' +
    'khush shukriya assalam alaikum walaikum salam yaar bhai behn ammi abbu mama baba ke ka ki ko se par pe wala wali ' +
    'jee ji haan han nai sab kuch koi abhi phir lekin magar aur ya samjhao sunao yaad dilao liye kab kahan kaun kitna ' +
    'kitne zaroor bilkul thori thora'
  ).split(' '),
);
const URDU_RE = /[؀-ۿݐ-ݿﭐ-﷿ﹰ-﻿]/g;
const GURMUKHI_RE = /[਀-੿]/;

/** Same rules as backend/app/ai/language.py */
export function detectLanguage(text: string): Lang {
  if (!text || !text.trim()) return 'en';
  if (GURMUKHI_RE.test(text)) return 'pa';
  const urduChars = (text.match(URDU_RE) || []).length;
  if (urduChars >= Math.max(2, 0.3 * text.replace(/\s/g, '').length)) return 'ur';
  const words = (text.toLowerCase().match(/[a-z']+/g) || []) as string[];
  if (!words.length) return urduChars ? 'ur' : 'en';
  const hits = words.filter(w => ROMAN_URDU.has(w)).length;
  if (hits >= 2 || (words.length <= 3 && hits >= 1)) return 'roman_ur';
  return 'en';
}

export function isRtl(text: string): boolean {
  return detectLanguage(text) === 'ur';
}

export const LANG_LABELS: Record<Lang, string> = {
  ur: 'اردو (Urdu)',
  roman_ur: 'Roman Urdu',
  en: 'English',
  pa: 'Punjabi',
};
