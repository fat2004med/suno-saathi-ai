import { keepLocalCopy, pick, types } from '@react-native-documents/picker';
import React, { useState } from 'react';
import { errorMessage } from '../api/client';
import { Memories, Profiles } from '../api/endpoints';
import { Banner, Button, Card, ChipRow, Field, Row, Screen, T } from '../components/ui';
import type { ScreenProps } from '../navigation/types';
import { useLoader } from '../services/hooks';
import { useApp } from '../store/app';
import type { VoiceSample } from '../types';
import { fmtBytes, fmtDuration } from '../utils/format';

const EXT_OK = /\.(wav|mp3|m4a|aac|ogg|oga|opus|flac|webm|3gp|mp4|amr)$/i;

interface Picked { uri: string; name: string; type: string; size: number }

export function UploadRecordingScreen({ navigation, route }: ScreenProps<'UploadRecording'>) {
  const { mode, profileId } = route.params;
  const maxMb = useApp(s => s.status?.limits.max_upload_mb) || 25;
  const [files, setFiles] = useState<Picked[]>([]);
  const [transcript, setTranscript] = useState('');
  const [title, setTitle] = useState('');
  const [description, setDescription] = useState('');
  const [date, setDate] = useState('');
  const [profile, setProfile] = useState<string>(profileId || '');
  const [busy, setBusy] = useState(false);
  const [progress, setProgress] = useState('');
  const [results, setResults] = useState<VoiceSample[]>([]);
  const [err, setErr] = useState<string | null>(null);
  const profiles = useLoader(() => (mode === 'memory' ? Profiles.list() : Promise.resolve([])), [mode]);

  const choose = async () => {
    setErr(null);
    try {
      const picked = await pick({ type: [types.audio, 'video/mp4'], allowMultiSelection: mode === 'sample' });
      const ok: Picked[] = [];
      for (const f of picked) {
        const name = f.name || 'audio.m4a';
        if (!EXT_OK.test(name)) {
          setErr(`"${name}" is not a supported audio format (WAV, MP3, M4A, AAC, OGG, OPUS, FLAC).`);
          continue;
        }
        if ((f.size || 0) > (mode === 'memory' ? 50 : maxMb) * 1024 * 1024) {
          setErr(`"${name}" is larger than the ${mode === 'memory' ? 50 : maxMb} MB limit.`);
          continue;
        }
        if (!f.size) {
          setErr(`"${name}" is empty.`);
          continue;
        }
        const [copy] = await keepLocalCopy({ files: [{ uri: f.uri, fileName: name }], destination: 'cachesDirectory' });
        if (copy.status !== 'success') {
          setErr(`Could not read "${name}".`);
          continue;
        }
        ok.push({ uri: copy.localUri, name, type: f.type || 'audio/mpeg', size: f.size || 0 });
      }
      setFiles(prev => (mode === 'sample' ? [...prev, ...ok] : ok.slice(0, 1)));
      if (mode === 'memory' && ok[0] && !title) setTitle(ok[0].name.replace(/\.[^.]+$/, ''));
    } catch (e: any) {
      if (!String(e?.code || e?.message).toUpperCase().includes('CANCEL')) setErr(errorMessage(e));
    }
  };

  const upload = async () => {
    if (!files.length) return setErr('Choose a file first.');
    setBusy(true);
    setErr(null);
    try {
      if (mode === 'memory') {
        if (!title.trim()) throw new Error('Please add a title.');
        if (date && !/^\d{4}-\d{2}-\d{2}$/.test(date)) throw new Error('Date must look like 2019-06-05.');
        setProgress('Uploading…');
        await Memories.upload(files[0].uri, files[0].name, files[0].type, title.trim(), description, date || null, profile || null);
        navigation.goBack();
        return;
      }
      const out: VoiceSample[] = [];
      for (let i = 0; i < files.length; i++) {
        setProgress(`Uploading and checking ${i + 1} of ${files.length}…`);
        out.push(await Profiles.uploadSample(profileId!, files[i].uri, files[i].name, files[i].type, i === 0 ? transcript : '', mode === 'consent'));
      }
      setResults(out);
      setFiles([]);
    } catch (e) {
      setErr(errorMessage(e));
    } finally {
      setBusy(false);
      setProgress('');
    }
  };

  return (
    <Screen>
      <T muted>
        {mode === 'memory'
          ? 'Save an original recording of a loved one. It is stored exactly as uploaded and always shown as an original — never mixed with AI audio.'
          : mode === 'consent'
          ? "Upload the speaker's own recorded consent statement."
          : 'Upload one or more clear recordings of the voice (10–60 seconds each is ideal).'}
      </T>
      {err ? <Banner tone="error" text={err} /> : null}
      <Button title={files.length ? 'Choose more files' : 'Choose audio file'} variant="secondary" onPress={choose} />
      {files.map((f, i) => (
        <Card key={i} style={{ padding: 10 }}>
          <Row style={{ justifyContent: 'space-between' }}>
            <T size="small">{f.name} · {fmtBytes(f.size)}</T>
            <Button small variant="ghost" title="Remove" onPress={() => setFiles(files.filter((_, j) => j !== i))} />
          </Row>
        </Card>
      ))}
      {mode === 'sample' ? <Field label="Transcript of the first file (optional)" value={transcript} onChangeText={setTranscript} multiline hint="Exactly what is said in the recording. Improves cloning quality." /> : null}
      {mode === 'memory' ? (
        <>
          <Field label="Title" value={title} onChangeText={setTitle} placeholder="e.g. Ammi's Eid message" />
          <Field label="Description (optional)" value={description} onChangeText={setDescription} multiline />
          <Field label="Date recorded (optional)" value={date} onChangeText={setDate} placeholder="YYYY-MM-DD" />
          {profiles.data && profiles.data.length ? (
            <>
              <T bold>Belongs to</T>
              <ChipRow options={[{ label: 'Nobody', value: '' }, ...profiles.data.map(p => ({ label: p.display_name, value: p.id }))]} value={profile} onChange={setProfile} />
            </>
          ) : null}
        </>
      ) : null}
      <Button title="Upload" onPress={upload} loading={busy} disabled={!files.length} />
      {progress ? <T muted center>{progress}</T> : null}
      {results.map(r => (
        <Card key={r.id}>
          <T bold>✓ {r.original_filename} · {fmtDuration(r.duration_s)}</T>
          <T size="small">Quality: {Math.round(r.quality_score)}/100 · speech {Math.round(r.speech_ratio * 100)}%</T>
          {r.quality_issues.map((q, i) => <T key={i} size="tiny" muted>• {q}</T>)}
        </Card>
      ))}
      {results.length ? <Button title="Done" variant="secondary" onPress={() => navigation.goBack()} /> : null}
    </Screen>
  );
}
