import type { NativeStackScreenProps } from '@react-navigation/native-stack';

export type RecordMode = 'sample' | 'consent' | 'memory';

export type RootStackParamList = {
  Splash: undefined;
  Onboarding: undefined;
  Login: undefined;
  Register: undefined;
  ForgotPassword: undefined;
  Main: undefined;
  AssistantChat: { conversationId?: string } | undefined;
  VoiceAssistant: undefined;
  VoiceStudio: undefined;
  CreateVoiceProfile: { kind?: 'personal' | 'loved_one'; profileId?: string } | undefined;
  ProfileDetail: { profileId: string };
  Consent: { profileId: string };
  UploadRecording: { profileId?: string; mode: RecordMode };
  RecordVoice: { profileId?: string; mode: RecordMode };
  VoiceProcessingStatus: { profileId: string; jobId?: string };
  VoicePreview: { profileId: string };
  LovedOnesList: undefined;
  OriginalMemories: { profileId?: string } | undefined;
  PersonalTalk: { profileId: string; conversationId?: string };
  ConversationHistory: { kind?: 'assistant' | 'personal_talk'; profileId?: string } | undefined;
  ProfilePermissions: { profileId: string };
  ReminderCreate: { reminderId?: string; title?: string; due_at?: string; recurrence?: string } | undefined;
  Notes: undefined;
  PrivacyCenter: undefined;
  OfflineMode: undefined;
  HelpAbout: undefined;
};

export type TabParamList = {
  Home: undefined;
  Assistant: undefined;
  ApnoSeBaat: undefined;
  Tasks: undefined;
  Settings: undefined;
};

export type ScreenProps<K extends keyof RootStackParamList> = NativeStackScreenProps<RootStackParamList, K>;
