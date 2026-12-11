import React, { useState } from 'react';
import { Alert } from 'react-native';
import { errorMessage } from '../api/client';
import { Notes as NotesApi, Speech } from '../api/endpoints';
import { Badge, Banner, Button, Card, Empty, Field, Loading, Row, Screen, T } from '../components/ui';
import { cacheGet, cacheSet } from '../services/cache';
import { isServerReachable } from '../services/connection';
import { useLoader } from '../services/hooks';
import { deleteLocalNote, getLocalNotes, saveNoteAnywhere } from '../services/offlineAssistant';
import { playFile, speakWithDevice } from '../services/player';
import { useAuth } from '../store/auth';
import type { Note } from '../types';
import { fmtDate } from '../utils/format';

export function NotesScreen() {
  const user = useAuth(s => s.user);
  const [text, setText] = useState('');
  const [err, setErr] = useState<string | null>(null);
  const { data, loading, reload } = useLoader(async () => {
    const local = await getLocalNotes();
    let remote: Note[] = [];
    if (user) {
      try {
        remote = await NotesApi.list();
        await cacheSet('notes', remote);
      } catch {
        remote = await cacheGet<Note[]>('notes', []);
      }
    }
    return [...local, ...remote.filter(n => !n.recording_id)];
  }, [user?.id]);

  const add = async () => {
    if (!text.trim()) return;
    try {
      await saveNoteAnywhere(text.trim());
      setText('');
      reload();
    } catch (e) {
      setErr(errorMessage(e));
    }
  };

  const read = async (n: Note) => {
    if (user && isServerReachable()) {
      try {
        const a = await Speech.speak(n.content);
        return await playFile(a.url, a.label);
      } catch {
        /* fall back */
      }
    }
    speakWithDevice(n.content);
  };

  const del = (n: Note) =>
    Alert.alert('Delete note?', n.title, [
      { text: 'Cancel', style: 'cancel' },
      { text: 'Delete', style: 'destructive', onPress: async () => {
        try {
          if (n.local) await deleteLocalNote(n.id);
          else await NotesApi.remove(n.id);
          reload();
        } catch (e) {
          setErr(errorMessage(e));
        }
      } },
    ]);

  return (
    <Screen>
      {err ? <Banner tone="error" text={err} /> : null}
      <Field label="New note" value={text} onChangeText={setText} multiline placeholder="Likhein… / Write…" />
      <Button title="Save note" onPress={add} disabled={!text.trim()} />
      <T size="tiny" muted>Notes work offline and sync to your server when you're signed in and connected.</T>
      {loading && !data ? <Loading /> : null}
      {data && !data.length ? <Empty title="No notes yet" text='Or say "note karo: …" to the assistant.' /> : null}
      {(data || []).map(n => (
        <Card key={n.id}>
          <T selectable>{n.content}</T>
          <Row style={{ justifyContent: 'space-between' }}>
            <Row>
              <T size="tiny" muted>{fmtDate(n.created_at)}</T>
              {n.local ? <Badge text="On phone" tone="muted" /> : null}
            </Row>
            <Row>
              <Button small variant="ghost" title="🔊" onPress={() => read(n)} />
              <Button small variant="ghost" title="Delete" onPress={() => del(n)} />
            </Row>
          </Row>
        </Card>
      ))}
    </Screen>
  );
}
