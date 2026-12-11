/** Offline crisis detection (mirrors backend/app/ai/safety.py). */
const PATTERNS = [
  /kill myself/i, /end my life/i, /suicide/i, /suicidal/i, /want to die/i, /don'?t want to live/i, /hurt myself/i,
  /self[- ]harm/i, /cut myself/i, /no reason to live/i, /better off dead/i, /khudkushi/i, /khud ?kushi/i,
  /mar jana chahta/i, /mar jana chahti/i, /marna chahta/i, /marna chahti/i, /jeena nahi chahta/i, /jeena nahi chahti/i,
  /zindagi khatam/i, /apni jaan/i, /khud ko nuqsan/i, /khud ko nuksan/i, /jaan de doon/i, /jaan de dun/i,
  /خودکشی/, /خود کشی/, /مر جانا چاہت/, /مرنا چاہت/, /جینا نہیں چاہت/, /زندگی ختم/, /اپنی جان/, /خود کو نقصان/,
];

export const HELPLINES: [string, string][] = [
  ['Emergency (Rescue)', '1122'],
  ['Police emergency', '15'],
  ['National Mental Health Helpline', '1166'],
  ['Umang Pakistan (24/7)', '0311-7786264'],
  ['Rozan Counseling Helpline', '0800-22-444'],
];

export function isCrisis(text: string): boolean {
  return PATTERNS.some(p => p.test(text || ''));
}

export function crisisText(lang: string): string {
  const lines = HELPLINES.map(([n, num]) => `• ${n}: ${num}`).join('\n');
  if (lang === 'ur') {
    return `میں ایک AI معاون ہوں اور مجھے آپ کی فکر ہے۔ آپ اکیلے نہیں ہیں۔ اگر آپ خطرے میں ہیں تو ابھی رابطہ کریں:\n${lines}\nکسی قابلِ اعتماد گھر والے یا دوست کو بھی ابھی بتائیں۔`;
  }
  if (lang === 'roman_ur' || lang === 'pa') {
    return `Main aik AI assistant hoon aur mujhe aap ki fikr hai. Aap akelay nahi hain. Agar aap khatre mein hain to abhi rabta karein:\n${lines}\nKisi bharosemand ghar wale ya dost ko bhi abhi batayein.`;
  }
  return `I'm an AI assistant and I'm concerned about you. You are not alone. If you are in danger, please reach out now:\n${lines}\nPlease also tell someone you trust right now.`;
}
