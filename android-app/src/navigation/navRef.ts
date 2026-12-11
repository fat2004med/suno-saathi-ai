import { createNavigationContainerRef } from '@react-navigation/native';
import type { RootStackParamList, TabParamList } from './types';

export const navRef = createNavigationContainerRef<RootStackParamList>();

/** Navigate by an assistant "navigate" intent target. */
export function navigateToTarget(target: string): boolean {
  if (!navRef.isReady()) return false;
  const map: Record<string, () => void> = {
    voice_studio: () => navRef.navigate('VoiceStudio'),
    apno_se_baat: () => navRef.navigate('Main'),
    reminders: () => navRef.navigate('Main'),
    settings: () => navRef.navigate('Main'),
    privacy: () => navRef.navigate('PrivacyCenter'),
    history: () => navRef.navigate('ConversationHistory', {}),
    assistant: () => navRef.navigate('Main'),
  };
  const tab: Record<string, keyof TabParamList> = { apno_se_baat: 'ApnoSeBaat', reminders: 'Tasks', settings: 'Settings', assistant: 'Assistant' };
  if (tab[target]) {
    (navRef as any).navigate('Main', { screen: tab[target] });
    return true;
  }
  const fn = map[target];
  if (fn) fn();
  return !!fn;
}
