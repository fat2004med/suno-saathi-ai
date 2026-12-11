import type {
  AudioOut,
  Conversation,
  Job,
  Lang,
  Note,
  Permission,
  Recording,
  SystemStatus,
  Tokens,
  Turn,
  User,
  UserSettings,
  VoiceProfile,
  VoiceSample,
} from '../types';
import { api, fileField } from './client';

export const Auth = {
  register: (email: string, password: string, display_name: string, preferred_language: Lang) =>
    api<Tokens>('/api/auth/register', { method: 'POST', body: { email, password, display_name, preferred_language, device_name: 'Android' }, auth: false }),
  login: (email: string, password: string) =>
    api<Tokens>('/api/auth/login', { method: 'POST', body: { email, password, device_name: 'Android' }, auth: false }),
  logout: () => api('/api/auth/logout', { method: 'POST' }),
  requestReset: (email: string) =>
    api<{ message: string; dev_reset_code?: string }>('/api/auth/password-reset/request', { method: 'POST', body: { email }, auth: false }),
  confirmReset: (token: string, new_password: string) =>
    api<{ message: string }>('/api/auth/password-reset/confirm', { method: 'POST', body: { token, new_password }, auth: false }),
  me: () => api<User>('/api/users/me'),
  updateMe: (display_name: string) => api<User>('/api/users/me', { method: 'PATCH', body: { display_name } }),
  changePassword: (current_password: string, new_password: string) =>
    api('/api/users/me/password', { method: 'POST', body: { current_password, new_password } }),
  settings: () => api<UserSettings>('/api/users/me/settings'),
  patchSettings: (s: Partial<UserSettings>) => api<UserSettings>('/api/users/me/settings', { method: 'PATCH', body: s }),
};

export const System = {
  health: () => api<{ status: string; database: boolean; version: string }>('/health', { auth: false, timeoutMs: 6000 }),
  status: () => api<SystemStatus>('/api/system/status', { auth: false, timeoutMs: 15000 }),
};

export interface ConsentInput {
  speaker_status: 'self' | 'living_other' | 'deceased' | 'synthetic_test';
  owns_or_permitted: boolean;
  speaker_consented: boolean;
  legal_family_authorization: boolean;
  no_misuse_pledge: boolean;
  consenting_person_name: string;
  authorizer_relationship: string;
  evidence_note: string;
  consent_statement_sample_id?: string | null;
}

export const Profiles = {
  list: (kind?: string) => api<VoiceProfile[]>(`/api/voice-profiles${kind ? `?kind=${kind}` : ''}`),
  get: (id: string) => api<VoiceProfile>(`/api/voice-profiles/${id}`),
  create: (body: Partial<VoiceProfile>) => api<VoiceProfile>('/api/voice-profiles', { method: 'POST', body }),
  update: (id: string, body: Record<string, any>) => api<VoiceProfile>(`/api/voice-profiles/${id}`, { method: 'PATCH', body }),
  remove: (id: string) => api(`/api/voice-profiles/${id}`, { method: 'DELETE' }),
  uploadPhoto: (id: string, uri: string, type: string) => {
    const f = new FormData();
    f.append('file', fileField(uri, type.includes('png') ? 'photo.png' : 'photo.jpg', type));
    return api<VoiceProfile>(`/api/voice-profiles/${id}/photo`, { method: 'POST', form: f });
  },
  samples: (id: string) => api<VoiceSample[]>(`/api/voice-profiles/${id}/samples`),
  uploadSample: (id: string, uri: string, name: string, type: string, transcript = '', isConsent = false) => {
    const f = new FormData();
    f.append('file', fileField(uri, name, type));
    f.append('transcript', transcript);
    f.append('is_consent_statement', isConsent ? 'true' : 'false');
    return api<VoiceSample>(`/api/voice-profiles/${id}/samples`, { method: 'POST', form: f, timeoutMs: 180000 });
  },
  deleteSample: (sid: string) => api(`/api/voice-samples/${sid}`, { method: 'DELETE' }),
  consent: (id: string, body: ConsentInput) => api(`/api/voice-profiles/${id}/consent`, { method: 'POST', body }),
  revokeConsent: (id: string) => api<VoiceProfile>(`/api/voice-profiles/${id}/consent/revoke`, { method: 'POST' }),
  process: (id: string) => api<Job>(`/api/voice-profiles/${id}/process`, { method: 'POST' }),
  job: (jobId: string) => api<Job>(`/api/processing-jobs/${jobId}`),
  latestJob: (id: string) => api<Job | null>(`/api/voice-profiles/${id}/jobs/latest`),
  preview: (id: string, text?: string, use_case?: string) =>
    api<AudioOut>(`/api/voice-profiles/${id}/preview`, { method: 'POST', body: { text: text || null, use_case: use_case || null }, timeoutMs: 180000 }),
  exportLink: (id: string) => api<{ url: string }>(`/api/voice-profiles/${id}/export-link`),
  permissions: (id: string) => api<Permission[]>(`/api/voice-profiles/${id}/permissions`),
  setPermissions: (id: string, permissions: Record<string, boolean>) =>
    api<Permission[]>(`/api/voice-profiles/${id}/permissions`, { method: 'PATCH', body: { permissions } }),
};

export const Conversations = {
  create: (kind: 'assistant' | 'personal_talk', profile_id?: string, language?: Lang) =>
    api<Conversation>('/api/conversations', { method: 'POST', body: { kind, profile_id, language } }),
  list: (kind?: string, profile_id?: string) => {
    const q = [kind && `kind=${kind}`, profile_id && `profile_id=${profile_id}`].filter(Boolean).join('&');
    return api<Conversation[]>(`/api/conversations${q ? `?${q}` : ''}`);
  },
  get: (id: string) => api<Conversation>(`/api/conversations/${id}`),
  send: (id: string, text: string, want_audio = true) =>
    api<Turn>(`/api/conversations/${id}/messages`, {
      method: 'POST',
      body: { text, want_audio, client_now: localNow() },
      timeoutMs: 120000,
    }),
  sendAudio: (id: string, uri: string, want_audio = true) => {
    const f = new FormData();
    f.append('file', fileField(uri, 'turn.m4a', 'audio/mp4'));
    f.append('want_audio', want_audio ? 'true' : 'false');
    return api<Turn>(`/api/conversations/${id}/audio`, { method: 'POST', form: f, timeoutMs: 120000 });
  },
  end: (id: string) => api<Conversation>(`/api/conversations/${id}/end`, { method: 'POST' }),
  remove: (id: string) => api(`/api/conversations/${id}`, { method: 'DELETE' }),
  clear: (id: string) => api(`/api/conversations/${id}/messages`, { method: 'DELETE' }),
};

export const Memories = {
  list: (q?: string, profile_id?: string) => {
    const p = [q && `q=${encodeURIComponent(q)}`, profile_id && `profile_id=${profile_id}`].filter(Boolean).join('&');
    return api<Recording[]>(`/api/memories${p ? `?${p}` : ''}`);
  },
  upload: (uri: string, name: string, type: string, title: string, description: string, recorded_on: string | null, profile_id: string | null) => {
    const f = new FormData();
    f.append('file', fileField(uri, name, type));
    f.append('title', title);
    f.append('description', description);
    if (recorded_on) f.append('recorded_on', recorded_on);
    if (profile_id) f.append('profile_id', profile_id);
    return api<Recording>('/api/memories', { method: 'POST', form: f, timeoutMs: 300000 });
  },
  update: (id: string, body: Partial<Recording>) => api<Recording>(`/api/memories/${id}`, { method: 'PATCH', body }),
  remove: (id: string) => api(`/api/memories/${id}`, { method: 'DELETE' }),
  link: (kind: 'recording' | 'generated' | 'sample' | 'photo', id: string) => api<{ url: string }>(`/api/media/${kind}/${id}/link`),
};

export const Notes = {
  list: (q?: string, profile_id?: string) => {
    const p = [q && `q=${encodeURIComponent(q)}`, profile_id && `profile_id=${profile_id}`].filter(Boolean).join('&');
    return api<Note[]>(`/api/notes${p ? `?${p}` : ''}`);
  },
  create: (content: string, title = '', profile_id?: string | null, recording_id?: string | null) =>
    api<Note>('/api/notes', { method: 'POST', body: { content, title, profile_id, recording_id } }),
  update: (id: string, content: string, title = '') => api<Note>(`/api/notes/${id}`, { method: 'PATCH', body: { content, title } }),
  remove: (id: string) => api(`/api/notes/${id}`, { method: 'DELETE' }),
};

export const RemindersApi = {
  list: () => api<any[]>('/api/reminders?include_completed=true'),
  create: (body: Record<string, any>) => api<any>('/api/reminders', { method: 'POST', body }),
  update: (id: string, body: Record<string, any>) => api<any>(`/api/reminders/${id}`, { method: 'PATCH', body }),
  remove: (id: string) => api(`/api/reminders/${id}`, { method: 'DELETE' }),
};

export const Speech = {
  speak: (text: string, profile_id?: string | null, use_case = 'assistant', language?: Lang) =>
    api<AudioOut>('/api/speech/speak', { method: 'POST', body: { text, profile_id: profile_id || null, use_case, language }, timeoutMs: 120000 }),
  transcribe: (uri: string, language?: string) => {
    const f = new FormData();
    f.append('file', fileField(uri, 'speech.m4a', 'audio/mp4'));
    if (language) f.append('language', language);
    return api<{ text: string; language: string | null }>('/api/speech/transcribe', { method: 'POST', form: f, timeoutMs: 90000 });
  },
};

export const Privacy = {
  data: () => api<any>('/api/privacy/data'),
  consents: () => api<any[]>('/api/privacy/consents'),
  auditLog: () => api<any[]>('/api/privacy/audit-log'),
  deleteRecording: (id: string) => api(`/api/privacy/recordings/${id}`, { method: 'DELETE' }),
  deleteProfile: (id: string) => api(`/api/privacy/voice-profiles/${id}`, { method: 'DELETE' }),
  deleteGenerated: () => api('/api/privacy/generated-audio', { method: 'DELETE' }),
  deleteConversations: () => api('/api/privacy/conversations', { method: 'DELETE' }),
  deleteAccount: (password: string) => api('/api/privacy/account', { method: 'DELETE', body: { password, confirm: 'DELETE' } }),
};

function localNow(): string {
  const d = new Date();
  const p = (n: number) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}T${p(d.getHours())}:${p(d.getMinutes())}:${p(d.getSeconds())}`;
}
