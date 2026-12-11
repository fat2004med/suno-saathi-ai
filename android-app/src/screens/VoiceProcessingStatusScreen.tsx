import React, { useEffect, useState } from 'react';
import { errorMessage } from '../api/client';
import { Profiles } from '../api/endpoints';
import { Banner, Button, Card, Progress, Screen, T } from '../components/ui';
import type { ScreenProps } from '../navigation/types';
import type { Job } from '../types';

const STAGES: Record<string, string> = {
  queued: 'Waiting to start',
  validating: 'Checking consent and recordings',
  analyzing: 'Normalizing audio · detecting speech',
  preparing: 'Removing unusable parts · preparing reference',
  creating_voice: 'Configuring the voice engine',
  test_synthesis: 'Generating a test preview',
  done: 'Done',
};

export function VoiceProcessingStatusScreen({ navigation, route }: ScreenProps<'VoiceProcessingStatus'>) {
  const { profileId } = route.params;
  const [job, setJob] = useState<Job | null>(null);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    let timer: ReturnType<typeof setTimeout>;
    const poll = async () => {
      try {
        const j = route.params.jobId ? await Profiles.job(route.params.jobId) : await Profiles.latestJob(profileId);
        if (!alive) return;
        setJob(j);
        setErr(null);
        if (j && (j.status === 'queued' || j.status === 'running')) timer = setTimeout(poll, 1500);
      } catch (e) {
        if (!alive) return;
        setErr(errorMessage(e));
        timer = setTimeout(poll, 4000);
      }
    };
    poll();
    return () => {
      alive = false;
      clearTimeout(timer);
    };
  }, [profileId, route.params.jobId]);

  return (
    <Screen>
      {err ? <Banner tone="warn" text={`${err} Retrying…`} /> : null}
      <Card>
        <T size="h3">{job ? STAGES[job.stage] || job.stage : 'Loading…'}</T>
        <Progress value={job?.progress || 0} />
        <T muted size="small">{job?.message}</T>
      </Card>
      {job?.status === 'running' || job?.status === 'queued' ? <T muted>This can take from a few seconds to a few minutes depending on the voice engine. You can leave this screen; processing continues on the server.</T> : null}
      {job?.status === 'succeeded' ? <Button title="Listen to preview" onPress={() => navigation.replace('VoicePreview', { profileId })} /> : null}
      {job?.status === 'failed' ? (
        <>
          <Banner tone="error" text={job.error || 'Processing failed.'} />
          <Button title="Back to profile" onPress={() => navigation.goBack()} />
        </>
      ) : null}
    </Screen>
  );
}
