import React, { useState } from 'react';
import { errorMessage } from '../api/client';
import { Profiles } from '../api/endpoints';
import { Banner, Button, Card, ChipRow, Field, Loading, Screen, T, ToggleRow } from '../components/ui';
import type { ScreenProps } from '../navigation/types';
import { useLoader } from '../services/hooks';

type Status = 'self' | 'living_other' | 'deceased';

export function ConsentScreen({ navigation, route }: ScreenProps<'Consent'>) {
  const id = route.params.profileId;
  const { data, loading, reload } = useLoader(() => Profiles.samples(id), [id]);
  const [status, setStatus] = useState<Status>('self');
  const [owns, setOwns] = useState(false);
  const [speakerConsented, setSpeakerConsented] = useState(false);
  const [legal, setLegal] = useState(false);
  const [pledge, setPledge] = useState(false);
  const [person, setPerson] = useState('');
  const [relation, setRelation] = useState('');
  const [note, setNote] = useState('');
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  if (loading && !data) return <Loading />;
  const statements = (data || []).filter(s => s.is_consent_statement);

  const submit = async () => {
    setBusy(true);
    setErr(null);
    try {
      await Profiles.consent(id, {
        speaker_status: status, owns_or_permitted: owns, speaker_consented: status === 'self' ? true : speakerConsented,
        legal_family_authorization: legal, no_misuse_pledge: pledge, consenting_person_name: person,
        authorizer_relationship: relation, evidence_note: note,
        consent_statement_sample_id: status === 'living_other' ? statements[statements.length - 1]?.id ?? null : null,
      });
      navigation.goBack();
    } catch (e) {
      setErr(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Screen>
      <T muted>Voice cloning is only allowed with proper authorization. These confirmations are saved as a consent record with the date and time, and you can revoke them later.</T>
      {err ? <Banner tone="error" text={err} /> : null}
      <T bold>Whose voice is this?</T>
      <ChipRow
        options={[{ label: 'My own voice', value: 'self' }, { label: 'A living person', value: 'living_other' }, { label: 'A person who has passed away', value: 'deceased' }]}
        value={status}
        onChange={setStatus}
      />
      <Card>
        <ToggleRow title="I own these recordings or have permission to use them" value={owns} onChange={setOwns} />
        {status === 'living_other' ? (
          <>
            <ToggleRow title="The speaker has explicitly agreed to having an AI copy of their voice made" value={speakerConsented} onChange={setSpeakerConsented} />
            <Field label="Name of the person who consented" value={person} onChangeText={setPerson} />
            <Banner
              tone={statements.length ? 'info' : 'warn'}
              text={statements.length
                ? `✓ Recorded consent statement found (${statements.length}).`
                : "Stronger verification required: record the speaker saying, in their own voice: \"Main [naam], Suno Saathi AI mein apni awaaz ki AI copy banane ki ijazat deta/deti hoon.\""}
            />
            <Button small variant="secondary" title="Record consent statement" onPress={() => navigation.navigate('RecordVoice', { profileId: id, mode: 'consent' })} />
            <Button small variant="ghost" title="Upload consent statement" onPress={() => navigation.navigate('UploadRecording', { profileId: id, mode: 'consent' })} />
            <Button small variant="ghost" title="Refresh" onPress={reload} />
          </>
        ) : null}
        {status === 'deceased' ? (
          <>
            <ToggleRow title="I have appropriate legal and family authorization to use their voice" value={legal} onChange={setLegal} />
            <Field label="Your name (authorizing person)" value={person} onChangeText={setPerson} />
            <Field label="Your relationship to them" value={relation} onChangeText={setRelation} placeholder="e.g. Son, Daughter, Spouse" />
            <T size="small" muted>The AI will never claim to be them, to be alive, or to be speaking from beyond death.</T>
          </>
        ) : null}
        <ToggleRow title="I will not use the generated voice for impersonation, fraud, harassment or deception" value={pledge} onChange={setPledge} />
        <Field label="Notes (optional)" value={note} onChangeText={setNote} multiline placeholder="e.g. family agreed on 3 Dec 2026" />
      </Card>
      <Button title="Save consent record" onPress={submit} loading={busy} disabled={!owns || !pledge} />
    </Screen>
  );
}
