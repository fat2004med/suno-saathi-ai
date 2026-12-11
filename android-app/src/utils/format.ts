import { parseLocalIso } from './intent';

export function uid(prefix = 'loc'): string {
  return `${prefix}_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 10)}`;
}

export function fmtDuration(seconds: number): string {
  const s = Math.max(0, Math.round(seconds));
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
}

export function fmtBytes(n: number): string {
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`;
  return `${(n / 1024 / 1024).toFixed(1)} MB`;
}

export function fmtWhen(localIso: string): string {
  const d = parseLocalIso(localIso);
  const today = new Date();
  const tomorrow = new Date();
  tomorrow.setDate(today.getDate() + 1);
  const time = d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
  if (d.toDateString() === today.toDateString()) return `Today, ${time}`;
  if (d.toDateString() === tomorrow.toDateString()) return `Tomorrow, ${time}`;
  return `${d.toDateString()}, ${time}`;
}

export function fmtDate(iso: string | null | undefined): string {
  if (!iso) return '';
  const d = new Date(iso.length <= 10 ? `${iso}T00:00:00` : iso);
  return isNaN(d.getTime()) ? iso : d.toDateString();
}

export const RELATIONSHIPS = ['Mama', 'Baba', 'Bhai', 'Behn', 'Grandmother', 'Grandfather', 'Friend', 'Myself', 'Other'];

export const USE_CASE_LABELS: Record<string, { title: string; desc: string }> = {
  personal_talk: { title: 'Personal Talk', desc: 'AI-simulated conversations in this voice' },
  read_reminders: { title: 'Read reminders', desc: 'Speak your reminders in this voice' },
  read_explanations: { title: 'Read study explanations', desc: 'Read assistant explanations aloud' },
  read_notes: { title: 'Read saved notes', desc: 'Read your notes aloud' },
  public_sharing: { title: 'Public sharing', desc: 'Not available in this version (always off)' },
  export_voice_model: { title: 'Export voice profile', desc: 'Download the prepared reference and consent record' },
};

export const STATUS_LABELS: Record<string, string> = {
  draft: 'Draft — add recordings and consent',
  consented: 'Consent recorded — ready to process',
  processing: 'Processing…',
  preview_ready: 'Preview ready — listen and approve',
  approved: 'Approved',
  failed: 'Processing failed',
  discarded: 'Discarded',
};
