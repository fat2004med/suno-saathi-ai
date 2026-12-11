import { keepLocalCopy, pick, types } from '@react-native-documents/picker';
import React, { useEffect, useState } from 'react';
import { errorMessage } from '../api/client';
import { Profiles } from '../api/endpoints';
import { Avatar, Banner, Button, Card, ChipRow, Field, Loading, Row, Screen, Section, T } from '../components/ui';
import type { ScreenProps } from '../navigation/types';
import type { Lang, VoiceProfile } from '../types';
import { RELATIONSHIPS } from '../utils/format';

export function CreateVoiceProfileScreen({ navigation, route }: ScreenProps<'CreateVoiceProfile'>) {
  const editId = route.params?.profileId;
  const kind = route.params?.kind || 'loved_one';
  const [loading, setLoading] = useState(!!editId);
  const [existing, setExisting] = useState<VoiceProfile | null>(null);
  const [name, setName] = useState(kind === 'personal' ? 'My voice' : '');
  const [relationship, setRelationship] = useState(kind === 'personal' ? 'Myself' : 'Mama');
  const [language, setLanguage] = useState<Lang>('ur');
  const [description, setDescription] = useState('');
  const [style, setStyle] = useState('');
  const [examples, setExamples] = useState('');
  const [info, setInfo] = useState('');
  const [speed, setSpeed] = useState(1.0);
  const [gender, setGender] = useState<'female' | 'male'>('female');
  const [photo, setPhoto] = useState<{ uri: string; type: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    if (!editId) return;
    Profiles.get(editId)
      .then(p => {
        setExisting(p);
        setName(p.display_name);
        setRelationship(p.relationship_label);
        setLanguage(p.language);
        setDescription(p.description);
        setStyle(p.speaking_style);
        setExamples(p.style_examples);
        setInfo(p.personal_info);
        setSpeed(p.voice_settings.speed ?? 1);
        setGender((p.voice_settings.gender as any) || 'female');
      })
      .catch(e => setErr(errorMessage(e)))
      .finally(() => setLoading(false));
  }, [editId]);

  const choosePhoto = async () => {
    try {
      const [f] = await pick({ type: [types.images] });
      const [copy] = await keepLocalCopy({ files: [{ uri: f.uri, fileName: f.name || 'photo.jpg' }], destination: 'cachesDirectory' });
      if (copy.status === 'success') setPhoto({ uri: copy.localUri, type: f.type || 'image/jpeg' });
    } catch (e: any) {
      if (!String(e?.code || e?.message).includes('CANCEL')) setErr(errorMessage(e));
    }
  };

  const save = async () => {
    if (!name.trim()) return setErr('Please enter a display name.');
    setBusy(true);
    setErr(null);
    const body = {
      display_name: name.trim(), relationship_label: relationship, language, description, speaking_style: style,
      style_examples: examples, personal_info: info, voice_settings: { speed, pitch: 0, volume: 1, similarity: 0.8, gender, pronunciation_notes: '' },
    };
    try {
      const p = editId ? await Profiles.update(editId, body) : await Profiles.create({ ...body, kind } as any);
      if (photo) await Profiles.uploadPhoto(p.id, photo.uri, photo.type);
      if (editId) navigation.goBack();
      else navigation.replace('ProfileDetail', { profileId: p.id });
    } catch (e) {
      setErr(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  if (loading) return <Loading />;
  return (
    <Screen>
      {err ? <Banner tone="error" text={err} /> : null}
      <Row>
        <Avatar profileId={existing?.id} name={name || '?'} hasPhoto={existing?.has_photo && !photo} size={64} />
        <Button small variant="secondary" title={photo ? 'Photo selected ✓' : 'Add photo (optional)'} onPress={choosePhoto} />
      </Row>
      <Field label="Display name" value={name} onChangeText={setName} placeholder="e.g. Ammi Jaan" />
      <T bold>Relationship</T>
      <ChipRow options={RELATIONSHIPS.map(r => ({ label: r, value: r }))} value={relationship} onChange={setRelationship} />
      <T bold>Language</T>
      <ChipRow options={[{ label: 'اردو', value: 'ur' }, { label: 'Roman Urdu', value: 'roman_ur' }, { label: 'English', value: 'en' }, { label: 'Punjabi', value: 'pa' }]} value={language} onChange={setLanguage} />
      <Field label="Description (optional)" value={description} onChangeText={setDescription} multiline />

      <Section title="Speaking style" />
      <T size="small" muted>Describes HOW the AI should talk. It does not reproduce a full personality and the AI will not invent memories.</T>
      <Row>
        {['Speaks gently', 'Uses simple Urdu', 'Speaks slowly', 'Uses Punjabi expressions', 'Uses affectionate phrases', 'Short sentences', 'Cheerful'].map(s => (
          <Button key={s} small variant="ghost" title={s} onPress={() => setStyle(prev => (prev.includes(s) ? prev : `${prev}${prev ? ', ' : ''}${s}`))} />
        ))}
      </Row>
      <Field label="Speaking-style description" value={style} onChangeText={setStyle} multiline placeholder="e.g. Speaks gently in simple Urdu, calls me 'beta', gives calm advice" />
      <Field label="Example phrases / transcripts (optional)" value={examples} onChangeText={setExamples} multiline placeholder="Phrases they often said. Used only as style guidance." />
      <Field label="Things you want the AI to know (optional)" value={info} onChangeText={setInfo} multiline placeholder="Facts you choose to share, e.g. favourite dua, family names. The AI uses only this." />

      <Section title="Voice settings" />
      <Card>
        <T bold>Speaking speed: {speed.toFixed(1)}×</T>
        <Row>
          {[0.8, 0.9, 1.0, 1.1, 1.2].map(v => <Button key={v} small variant={Math.abs(speed - v) < 0.01 ? 'primary' : 'ghost'} title={`${v}×`} onPress={() => setSpeed(v)} />)}
        </Row>
        <T bold>Voice used in test mode / fallback</T>
        <ChipRow options={[{ label: 'Female', value: 'female' }, { label: 'Male', value: 'male' }]} value={gender} onChange={setGender} />
        <T size="tiny" muted>Similarity and pitch depend on the cloning engine configured on your server.</T>
      </Card>
      <Button title={editId ? 'Save changes' : 'Create profile & continue'} onPress={save} loading={busy} />
    </Screen>
  );
}
