/**
 * Typed wrappers around the app's Kotlin modules
 * (android/app/src/main/java/com/sunosaathi/app/saathi/*).
 * If a module is missing (e.g. Jest), calls fail with a clear message instead
 * of crashing.
 */
import { DeviceEventEmitter, NativeModules, PermissionsAndroid, Platform } from 'react-native';

const missing = (name: string) =>
  new Proxy(
    {},
    { get: () => () => Promise.reject(new Error(`${name} native module is not available in this build.`)) },
  ) as any;

const AudioM = NativeModules.SaathiAudio ?? missing('SaathiAudio');
const SpeechM = NativeModules.SaathiSpeech ?? missing('SaathiSpeech');
const RemM = NativeModules.SaathiReminders ?? missing('SaathiReminders');

export const nativeAvailable = !!NativeModules.SaathiAudio;

export const NativeAudio = {
  startRecording: (fileName: string): Promise<string> => AudioM.startRecording(fileName),
  stopRecording: (): Promise<{ path: string; uri: string; durationMs: number; sizeBytes: number }> => AudioM.stopRecording(),
  cancelRecording: (): Promise<boolean> => AudioM.cancelRecording(),
  getAmplitude: (): Promise<number> => AudioM.getAmplitude(),
  play: (source: string): Promise<{ durationMs: number }> => AudioM.play(source),
  stop: (): Promise<boolean> => AudioM.stopPlayback(),
  position: (): Promise<{ positionMs: number; durationMs: number; playing: boolean }> => AudioM.getPlaybackPosition(),
  download: (url: string, fileName: string): Promise<string> => AudioM.downloadFile(url, fileName),
  deleteFile: (path: string): Promise<boolean> => AudioM.deleteFile(path),
  exists: (path: string): Promise<boolean> => AudioM.fileExists(path),
  storageInfo: (): Promise<{ freeBytes: number; appBytes: number }> => AudioM.getStorageInfo(),
  clearTemp: (): Promise<boolean> => AudioM.clearTempRecordings(),
  onPlaybackEnded: (cb: (reason: string) => void) => DeviceEventEmitter.addListener('SaathiPlaybackEnded', cb),
};

export type SpeechEvent = { type: 'ready' | 'begin' | 'level' | 'end' | 'error' | 'result' | 'partial'; value?: string };

export const NativeSpeech = {
  speak: (text: string, lang: string, rate = 1, pitch = 1): Promise<string> => SpeechM.speak(text, lang, rate, pitch),
  stopSpeaking: (): Promise<boolean> => SpeechM.stopSpeaking(),
  isLanguageAvailable: (lang: string): Promise<boolean> => SpeechM.isLanguageAvailable(lang),
  isRecognitionAvailable: (): Promise<boolean> => SpeechM.isRecognitionAvailable(),
  startListening: (lang: string, preferOffline = false): Promise<boolean> => SpeechM.startListening(lang, preferOffline),
  stopListening: (): Promise<boolean> => SpeechM.stopListening(),
  cancelListening: (): Promise<boolean> => SpeechM.cancelListening(),
  startHandsFree: (): Promise<boolean> => SpeechM.startHandsFreeService(),
  stopHandsFree: (): Promise<boolean> => SpeechM.stopHandsFreeService(),
  onEvent: (cb: (e: SpeechEvent) => void) => DeviceEventEmitter.addListener('SaathiSpeechEvent', cb),
  onTts: (cb: (e: string) => void) => DeviceEventEmitter.addListener('SaathiTtsEvent', cb),
  onHandsFreeStopped: (cb: () => void) => DeviceEventEmitter.addListener('SaathiHandsFreeStopped', cb),
};

export const NativeReminders = {
  schedule: (id: string, title: string, body: string, triggerAtMs: number, recurrence: string): Promise<{ scheduled: boolean; exact: boolean }> =>
    RemM.schedule(id, title, body, triggerAtMs, recurrence),
  cancel: (id: string): Promise<boolean> => RemM.cancel(id),
  listScheduled: (): Promise<string[]> => RemM.listScheduled(),
  canScheduleExact: (): Promise<boolean> => RemM.canScheduleExact(),
  notificationsEnabled: (): Promise<boolean> => RemM.notificationsEnabled(),
  openExactAlarmSettings: (): Promise<boolean> => RemM.openExactAlarmSettings(),
  onFired: (cb: (id: string) => void) => DeviceEventEmitter.addListener('SaathiReminderFired', cb),
};

export async function ensureMicPermission(): Promise<boolean> {
  if (Platform.OS !== 'android') return true;
  const has = await PermissionsAndroid.check(PermissionsAndroid.PERMISSIONS.RECORD_AUDIO);
  if (has) return true;
  const r = await PermissionsAndroid.request(PermissionsAndroid.PERMISSIONS.RECORD_AUDIO, {
    title: 'Microphone permission',
    message: 'Suno Saathi needs the microphone to hear you and to record voice samples. Audio is only recorded while you are using these features.',
    buttonPositive: 'Allow',
    buttonNegative: 'Not now',
  });
  return r === PermissionsAndroid.RESULTS.GRANTED;
}

export async function ensureNotificationPermission(): Promise<boolean> {
  if (Platform.OS !== 'android' || (Platform.Version as number) < 33) return true;
  const perm = 'android.permission.POST_NOTIFICATIONS' as any;
  if (await PermissionsAndroid.check(perm)) return true;
  const r = await PermissionsAndroid.request(perm, {
    title: 'Allow reminders',
    message: 'Suno Saathi shows reminder notifications at the time you choose.',
    buttonPositive: 'Allow',
    buttonNegative: 'Not now',
  });
  return r === PermissionsAndroid.RESULTS.GRANTED;
}
