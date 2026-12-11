import AsyncStorage from '@react-native-async-storage/async-storage';
import React, { useEffect, useState } from 'react';
import { Alert } from 'react-native';
import { absoluteUrl, errorMessage } from '../api/client';
import { Memories, Notes } from '../api/endpoints';
import { Badge, Banner, Button, Card, Empty, Field, Loading, Row, Screen, T } from '../components/ui';
import type { ScreenProps } from '../navigation/types';
import { cached } from '../services/cache';
import { useLoader } from '../services/hooks';
import { NativeAudio } from '../services/native';
import { playFile, stopSpeaking, usePlayer } from '../services/player';
import { useAuth } from '../store/auth';
import type { Recording } from '../types';
import { fmtBytes, fmtDate, fmtDuration } from '../utils/format';

const dlKey = () => `suno.downloads.${useAuth.getState().user?.id}`;

export function OriginalMemoriesScreen({ navigation, route }: ScreenProps<'OriginalMemories'>) {
  const profileId = route.params?.profileId;
  const [q, setQ] = useState('');
  const [query, setQuery] = useState('');
  const [downloads, setDownloads] = useState<Record<string, string>>({});
  const [noteFor, setNoteFor] = useState<string | null>(null);
  const [note, setNote] = useState('');
  const [err, setErr] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);
  const speaking = usePlayer(s => s.speaking);
  const { data, loading, error, reload } = useLoader(
    async () => cached(`memories.${profileId || 'all'}.${query}`, () => Memories.list(query || undefined, profileId), [] as Recording[]),
    [profileId, query],
  );
  const [items, fromCache] = data || [[], false];

  useEffect(() => {
    AsyncStorage.getItem(dlKey()).then(r => setDownloads(r ? JSON.parse(r) : {})).catch(() => undefined);
  }, []);
  const saveDownloads = async (d: Record<string, string>) => {
    setDownloads(d);
    await AsyncStorage.setItem(dlKey(), JSON.stringify(d));
  };

  const play = async (r: Recording) => {
    setErr(null);
    try {
      const local = downloads[r.id];
      if (local && (await NativeAudio.exists(local))) return await playFile(local, 'Original recording');
      const l = await Memories.link('recording', r.id);
      await playFile(l.url, 'Original recording');
    } catch (e) {
      setErr(`Could not play: ${errorMessage(e)}${!downloads[r.id] ? ' Download recordings to play them offline.' : ''}`);
    }
  };

  const download = async (r: Recording) => {
    setBusyId(r.id);
    try {
      const info = await NativeAudio.storageInfo();
      if (info.freeBytes < r.size_bytes * 2 + 20 * 1024 * 1024) throw new Error('Not enough free storage on the phone.');
      const l = await Memories.link('recording', r.id);
      const ext = (r.original_filename.split('.').pop() || 'm4a').toLowerCase();
      const path = await NativeAudio.download(absoluteUrl(l.url), `${r.id}.${ext}`);
      await saveDownloads({ ...downloads, [r.id]: path });
    } catch (e) {
      setErr(errorMessage(e));
    } finally {
      setBusyId(null);
    }
  };

  const removeDownload = async (r: Recording) => {
    const p = downloads[r.id];
    if (p) await NativeAudio.deleteFile(p);
    const d = { ...downloads };
    delete d[r.id];
    await saveDownloads(d);
  };

  const del = (r: Recording) =>
    Alert.alert('Delete recording?', `"${r.title}" will be permanently deleted from the server${downloads[r.id] ? ' and this phone' : ''}.`, [
      { text: 'Cancel', style: 'cancel' },
      { text: 'Delete', style: 'destructive', onPress: async () => {
        try {
          await Memories.remove(r.id);
          await removeDownload(r);
          reload();
        } catch (e) {
          setErr(errorMessage(e));
        }
      } },
    ]);

  const addNote = async (r: Recording) => {
    if (!note.trim()) return;
    try {
      await Notes.create(note.trim(), '', r.profile_id, r.id);
      setNote('');
      setNoteFor(null);
      reload();
    } catch (e) {
      setErr(errorMessage(e));
    }
  };

  return (
    <Screen>
      <Badge text="ORIGINAL RECORDINGS — not AI-generated" tone="original" />
      <Row>
        <Button small title="＋ Upload" onPress={() => navigation.navigate('UploadRecording', { mode: 'memory', profileId })} />
        <Button small variant="secondary" title="🎙 Record" onPress={() => navigation.navigate('RecordVoice', { mode: 'memory', profileId })} />
        {speaking ? <Button small variant="danger" title="Stop" onPress={stopSpeaking} /> : null}
      </Row>
      <Field label="Search" value={q} onChangeText={setQ} placeholder="Title or description" returnKeyType="search" onSubmitEditing={() => setQuery(q.trim())} />
      {fromCache ? <Banner tone="warn" text="Offline — showing saved list. Only downloaded recordings can be played." /> : null}
      {err ? <Banner tone="error" text={err} action="OK" onAction={() => setErr(null)} /> : null}
      {error ? <Banner tone="error" text={error} action="Retry" onAction={reload} /> : null}
      {loading && !data ? <Loading /> : null}
      {data && !items.length ? <Empty title="No recordings yet" text="Upload voice notes, videos' audio or messages from your loved ones to keep them safe." /> : null}
      {items.map(r => (
        <Card key={r.id}>
          <Row style={{ justifyContent: 'space-between' }}>
            <T bold style={{ flex: 1 }}>{r.title}</T>
            {downloads[r.id] ? <Badge text="On phone" tone="ok" /> : null}
          </Row>
          <T size="small" muted>{[fmtDate(r.recorded_on), fmtDuration(r.duration_s), fmtBytes(r.size_bytes)].filter(Boolean).join(' · ')}</T>
          {r.description ? <T size="small">{r.description}</T> : null}
          {r.notes.map(n => <T key={n.id} size="small" muted>📝 {n.content}</T>)}
          <Row>
            <Button small title="▶ Play" onPress={() => play(r)} />
            {downloads[r.id] ? (
              <Button small variant="ghost" title="Remove from phone" onPress={() => removeDownload(r)} />
            ) : (
              <Button small variant="secondary" title="Download for offline" loading={busyId === r.id} onPress={() => download(r)} />
            )}
            <Button small variant="ghost" title="Add note" onPress={() => setNoteFor(noteFor === r.id ? null : r.id)} />
            <Button small variant="ghost" title="Delete" onPress={() => del(r)} />
          </Row>
          {noteFor === r.id ? (
            <>
              <Field label="Personal note" value={note} onChangeText={setNote} multiline />
              <Button small title="Save note" onPress={() => addNote(r)} />
            </>
          ) : null}
        </Card>
      ))}
    </Screen>
  );
}
