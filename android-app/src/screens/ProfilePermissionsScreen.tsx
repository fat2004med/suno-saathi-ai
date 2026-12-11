import React, { useState } from 'react';
import { errorMessage } from '../api/client';
import { Profiles } from '../api/endpoints';
import { Badge, Banner, Button, Card, Loading, Screen, T, ToggleRow } from '../components/ui';
import type { ScreenProps } from '../navigation/types';
import { useLoader } from '../services/hooks';
import { playFile } from '../services/player';
import type { Permission } from '../types';
import { USE_CASE_LABELS } from '../utils/format';

const PREVIEW_TEXT: Record<string, string> = {
  read_reminders: 'Yaad dihani: shaam 7 baje dawai lena na bhooliye.',
  read_explanations: 'Photosynthesis woh amal hai jis mein paude roshni se khana banate hain.',
  read_notes: 'Aap ka note: doodh aur anday lana hai.',
  export_voice_model: 'Yeh awaaz sirf aap ki ijazat se export ho sakti hai.',
};

export function ProfilePermissionsScreen({ route }: ScreenProps<'ProfilePermissions'>) {
  const id = route.params.profileId;
  const { data, setData, loading, error, reload } = useLoader(async () => {
    const [p, perms] = await Promise.all([Profiles.get(id), Profiles.permissions(id)]);
    return { p, perms };
  }, [id]);
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);

  if (loading && !data) return <Loading />;
  if (!data) return <Screen><Banner tone="error" text={error || 'Not found'} action="Retry" onAction={reload} /></Screen>;
  const { p, perms } = data;
  const ready = p.status === 'approved' || p.status === 'preview_ready';

  const preview = async (uc: string) => {
    setBusy(uc);
    setErr(null);
    try {
      const a = await Profiles.preview(id, PREVIEW_TEXT[uc], uc);
      await playFile(a.url, a.label);
      setData({ p, perms: await Profiles.permissions(id) });
    } catch (e) {
      setErr(errorMessage(e));
    } finally {
      setBusy(null);
    }
  };

  const toggle = async (perm: Permission, allowed: boolean) => {
    setErr(null);
    try {
      setData({ p, perms: await Profiles.setPermissions(id, { [perm.use_case]: allowed }) });
    } catch (e) {
      setErr(errorMessage(e));
    }
  };

  return (
    <Screen>
      <T muted>Choose where {p.display_name}'s AI voice may be used. Permissions apply to this profile only. Every generated audio is labelled as AI-generated.</T>
      {!ready ? <Banner tone="warn" text="Process and approve this voice before enabling uses." /> : null}
      {err ? <Banner tone="error" text={err} /> : null}
      {perms.map(perm => {
        const label = USE_CASE_LABELS[perm.use_case];
        const locked = perm.use_case === 'public_sharing';
        const needsPreview = !perm.allowed && perm.use_case !== 'personal_talk' && !perm.previewed_at && !locked;
        return (
          <Card key={perm.use_case}>
            <ToggleRow title={label.title} desc={label.desc} value={perm.allowed} disabled={locked || !ready || needsPreview} onChange={v => toggle(perm, v)} />
            {locked ? <Badge text="Locked off" tone="muted" /> : null}
            {needsPreview && ready ? (
              <Button small variant="secondary" title="Preview first" loading={busy === perm.use_case} onPress={() => preview(perm.use_case)} />
            ) : null}
            {perm.previewed_at ? <T size="tiny" muted>Previewed ✓</T> : null}
          </Card>
        );
      })}
    </Screen>
  );
}
