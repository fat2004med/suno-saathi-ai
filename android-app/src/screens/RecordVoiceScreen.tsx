import React, { useEffect, useRef, useState } from 'react';
import { View } from 'react-native';
import { errorMessage } from '../api/client';
import { Memories, Profiles } from '../api/endpoints';
import { Banner, Button, Card, Field, Row, Screen, T } from '../components/ui';
import { MicButton, Waveform } from '../components/voice';
import type { ScreenProps } from '../navigation/types';
import { ensureMicPermission, NativeAudio } from '../services/native';
import { playFile, stopSpeaking } from '../services/player';
import type { VoiceSample } from '../types';
import { fmtDuration } from '../utils/format';

const SCRIPTS = [
  'Assalam o Alaikum. Aaj mausam bohat acha hai. Main subah jaldi uthta hoon aur chai peeta hoon.',
  'Ghar mein sab khairiyat se hain. Bachon ne school ka kaam mukammal kar liya hai. Shaam ko hum sab mil kar khana khayenge.',
  'Zindagi mein sabr aur mehnat bohat zaroori hain. Har din kuch naya seekhne ki koshish karni chahiye.',
];

export function RecordVoiceScreen({ navigation, route }: ScreenProps<'RecordVoice'>) {
  const { mode, profileId } = route.params;
  const [state, setState] = useState<'idle' | 'listening' | 'processing'>('idle');
  const [level, setLevel] = useState(0);
  const [elapsed, setElapsed] = useState(0);
  const [rec, setRec] = useState<{ path: string; uri: string; durationMs: number } | null>(null);
  const [scriptIdx, setScriptIdx] = useState(0);
  const [transcript, setTranscript] = useState('');
  const [title, setTitle] = useState('');
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<VoiceSample | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const timer = useRef<ReturnType<typeof setInterval> | null>(null);
  const started = useRef(0);

  useEffect(() => () => {
    if (timer.current) clearInterval(timer.current);
    NativeAudio.cancelRecording().catch(() => undefined);
  }, []);

  const start = async () => {
    setErr(null);
    setResult(null);
    if (!(await ensureMicPermission())) return setErr('Microphone permission was denied. Enable it in Android Settings → Apps → Suno Saathi AI → Permissions.');
    try {
      await stopSpeaking();
      await NativeAudio.startRecording(`${mode}_${Date.now()}.m4a`);
      started.current = Date.now();
      setState('listening');
      timer.current = setInterval(async () => {
        const secs = (Date.now() - started.current) / 1000;
        setElapsed(secs);
        setLevel(await NativeAudio.getAmplitude());
        if (secs > 300) stop();
      }, 150);
    } catch (e) {
      setErr(errorMessage(e));
    }
  };

  const stop = async () => {
    if (timer.current) clearInterval(timer.current);
    setLevel(0);
    try {
      const r = await NativeAudio.stopRecording();
      setRec(r);
      if (mode !== 'memory') setTranscript(mode === 'consent' ? transcript : SCRIPTS[scriptIdx]);
    } catch (e) {
      setErr(errorMessage(e));
    } finally {
      setState('idle');
    }
  };

  const upload = async () => {
    if (!rec) return;
    setBusy(true);
    setErr(null);
    try {
      if (mode === 'memory') {
        await Memories.upload(rec.uri, `memory_${Date.now()}.m4a`, 'audio/mp4', title.trim() || 'Voice memory', '', new Date().toISOString().slice(0, 10), profileId || null);
        await NativeAudio.deleteFile(rec.path);
        navigation.goBack();
        return;
      }
      const s = await Profiles.uploadSample(profileId!, rec.uri, `recorded_${Date.now()}.m4a`, 'audio/mp4', transcript, mode === 'consent');
      await NativeAudio.deleteFile(rec.path); // server copy is the private copy
      setResult(s);
      setRec(null);
      setElapsed(0);
    } catch (e) {
      setErr(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Screen>
      {err ? <Banner tone="error" text={err} /> : null}
      {mode === 'sample' ? (
        <Card>
          <T bold>Read this aloud, naturally:</T>
          <T size="h3">{SCRIPTS[scriptIdx]}</T>
          <Button small variant="ghost" title="Another sentence" onPress={() => setScriptIdx((scriptIdx + 1) % SCRIPTS.length)} />
          <T size="tiny" muted>Quiet room · phone ~20 cm away · normal speaking voice. Or speak freely and type what you said below.</T>
        </Card>
      ) : null}
      {mode === 'consent' ? (
        <Card>
          <T bold>The speaker should say, in their own voice:</T>
          <T size="h3">"Main [apna naam], Suno Saathi AI mein apni awaaz ki AI copy banane ki ijazat deta/deti hoon."</T>
        </Card>
      ) : null}
      {mode === 'memory' ? <Field label="Title" value={title} onChangeText={setTitle} placeholder="e.g. Baba telling the story of his village" /> : null}

      <View style={{ alignItems: 'center', gap: 12, paddingVertical: 16 }}>
        <T size="h1">{fmtDuration(elapsed)}</T>
        <Waveform level={level} active={state === 'listening'} height={56} />
        <MicButton size={88} state={state} onStart={start} onStop={stop} />
        <T muted size="small">{state === 'listening' ? 'Recording… tap ■ to stop' : 'Tap to start recording'}</T>
      </View>

      {rec ? (
        <Card>
          <T bold>Recorded {fmtDuration(rec.durationMs / 1000)}</T>
          {rec.durationMs < 3000 && mode !== 'memory' ? <Banner tone="warn" text="This is very short. At least 5–10 seconds of speech works much better." /> : null}
          <Row>
            <Button small variant="secondary" title="▶ Listen" onPress={() => playFile(rec.path, 'Your recording')} />
            <Button small variant="ghost" title="Record again" onPress={() => { NativeAudio.deleteFile(rec.path); setRec(null); setElapsed(0); }} />
          </Row>
          {mode !== 'memory' ? <Field label="What was said (transcript)" value={transcript} onChangeText={setTranscript} multiline /> : null}
          <Button title={mode === 'memory' ? 'Save memory' : 'Upload & check quality'} onPress={upload} loading={busy} />
        </Card>
      ) : null}

      {result ? (
        <Card>
          <T bold>✓ Uploaded · quality {Math.round(result.quality_score)}/100</T>
          {result.quality_issues.length ? result.quality_issues.map((q, i) => <T key={i} size="small" muted>• {q}</T>) : <T size="small" muted>Sounds clean.</T>}
          <Row>
            <Button small title="Record another" onPress={() => setResult(null)} />
            <Button small variant="secondary" title="Done" onPress={() => navigation.goBack()} />
          </Row>
        </Card>
      ) : null}
    </Screen>
  );
}
