export type Lang = 'ur' | 'roman_ur' | 'en' | 'pa';

export interface User {
  id: string;
  email: string;
  display_name: string;
  created_at: string;
}

export interface Tokens {
  access_token: string;
  refresh_token: string;
  expires_in: number;
  user: User;
}

export interface UserSettings {
  preferred_language: Lang;
  assistant_voice: 'female' | 'male';
  response_style: 'warm' | 'concise' | 'detailed';
  theme: 'system' | 'light' | 'dark';
  emotional_analysis_enabled: boolean;
  save_conversations: boolean;
  conversation_memory_enabled: boolean;
  training_consent: boolean;
  speech_rate: number;
}

export type UseCase =
  | 'personal_talk'
  | 'read_reminders'
  | 'read_explanations'
  | 'read_notes'
  | 'public_sharing'
  | 'export_voice_model';

export interface Permission {
  use_case: UseCase;
  allowed: boolean;
  previewed_at: string | null;
}

export interface VoiceSettings {
  speed: number;
  pitch: number;
  volume: number;
  similarity: number;
  gender: 'female' | 'male';
  pronunciation_notes: string;
}

export type ProfileStatus = 'draft' | 'consented' | 'processing' | 'preview_ready' | 'approved' | 'failed' | 'discarded';

export interface VoiceProfile {
  id: string;
  kind: 'loved_one' | 'personal' | 'assistant';
  display_name: string;
  relationship_label: string;
  language: Lang;
  description: string;
  speaking_style: string;
  style_examples: string;
  personal_info: string;
  has_photo: boolean;
  status: ProfileStatus;
  quality_score: number | null;
  quality_notes: string[];
  provider: string | null;
  voice_settings: Partial<VoiceSettings>;
  is_test_profile: boolean;
  created_at: string;
  updated_at: string;
  last_used_at: string | null;
  consent_status: 'missing' | 'self_declared' | 'verified' | 'revoked';
  sample_count: number;
  permissions: Permission[];
}

export interface VoiceSample {
  id: string;
  profile_id: string;
  original_filename: string;
  duration_s: number;
  quality_score: number;
  quality_issues: string[];
  transcript: string;
  is_consent_statement: boolean;
  speech_ratio: number;
  created_at: string;
}

export interface Job {
  id: string;
  profile_id: string;
  status: 'queued' | 'running' | 'succeeded' | 'failed';
  stage: string;
  progress: number;
  message: string;
  error: string | null;
}

export interface AudioOut {
  audio_id: string;
  url: string;
  mime_type: string;
  voice_label: string;
  provider: string;
  is_ai_generated: boolean;
  is_clone: boolean;
  label: string;
}

export interface Message {
  id: string;
  role: 'user' | 'assistant' | 'notice';
  text: string;
  language: string;
  emotion: string | null;
  safety_flag: string | null;
  is_ai_generated: boolean;
  provider: string;
  created_at: string;
  audio_id?: string | null;
  // client-side only
  audio?: AudioOut | null;
  local?: boolean;
  aiLabel?: string;
}

export interface Conversation {
  id: string;
  kind: 'assistant' | 'personal_talk';
  title: string;
  language: Lang;
  store_history: boolean;
  started_at: string;
  updated_at: string;
  ended_at: string | null;
  profile_id: string | null;
  profile_name: string | null;
  last_message: string | null;
  messages?: Message[];
}

export interface IntentResult {
  name: 'create_reminder' | 'list_reminders' | 'time' | 'date' | 'calculate' | 'create_note' | 'navigate' | 'chat';
  data: Record<string, any>;
  needs_confirmation: boolean;
}

export interface Turn {
  user_message: Message;
  reply: Message;
  audio: AudioOut | null;
  audio_error: string | null;
  intent: IntentResult | null;
  emotion: { label: string; confidence: number; note: string } | null;
  ai_label: string;
  notices: string[];
  transcript?: string | null;
}

export interface Recording {
  id: string;
  profile_id: string | null;
  title: string;
  description: string;
  recorded_on: string | null;
  mime_type: string;
  original_filename: string;
  size_bytes: number;
  duration_s: number;
  created_at: string;
  notes: Note[];
  localPath?: string | null;
}

export interface Note {
  id: string;
  title: string;
  content: string;
  profile_id: string | null;
  recording_id: string | null;
  created_at: string;
  updated_at: string;
  local?: boolean;
}

export type Recurrence = 'none' | 'daily' | 'weekly' | 'monthly';

export interface Reminder {
  id: string; // server id, or local id until synced
  client_id: string;
  server_id?: string | null;
  title: string;
  notes: string;
  due_at: string; // local wall-clock ISO without timezone: 2026-12-12T09:00
  recurrence: Recurrence;
  completed: boolean;
  voice_profile_id: string | null;
  synced: boolean;
  deleted?: boolean;
}

export interface SystemStatus {
  version: string;
  llm: { name: string; configured: boolean; message: string; is_test_mode: boolean };
  stt: { name: string; configured: boolean; message: string };
  tts: { name: string; configured: boolean; message: string };
  clone: { name: string; configured: boolean; message: string; is_test_mode: boolean };
  limits: { max_upload_mb: number; max_audio_seconds: number; min_sample_seconds: number };
}

export type Connection = 'online' | 'offline' | 'connecting' | 'ai_unavailable';
