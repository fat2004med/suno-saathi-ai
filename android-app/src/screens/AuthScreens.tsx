import React, { useState } from 'react';
import { ApiError, errorMessage } from '../api/client';
import { Auth } from '../api/endpoints';
import { Banner, Button, ChipRow, Field, Screen, T } from '../components/ui';
import type { ScreenProps } from '../navigation/types';
import { useReminders } from '../services/reminders';
import { useApp } from '../store/app';
import { useAuth } from '../store/auth';
import type { Lang } from '../types';

const emailOk = (e: string) => /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(e.trim());

export function LoginScreen({ navigation }: ScreenProps<'Login'>) {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const submit = async () => {
    if (!emailOk(email) || !password) return setErr('Enter your email and password.');
    setBusy(true);
    setErr(null);
    try {
      const tok = await Auth.login(email.trim(), password);
      await useAuth.getState().saveTokens(tok);
      useApp.getState().set({ guest: false });
      useReminders.getState().load();
      navigation.reset({ index: 0, routes: [{ name: 'Main' }] });
    } catch (e) {
      setErr(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Screen>
      <T size="h1">Khush aamdeed</T>
      <T muted>Sign in to your Suno Saathi server.</T>
      {err ? <Banner tone="error" text={err} /> : null}
      <Field label="Email" value={email} onChangeText={setEmail} autoCapitalize="none" keyboardType="email-address" autoComplete="email" />
      <Field label="Password" value={password} onChangeText={setPassword} secureTextEntry autoComplete="password" onSubmitEditing={submit} />
      <Button title="Sign in" onPress={submit} loading={busy} />
      <Button title="Forgot password?" variant="ghost" onPress={() => navigation.navigate('ForgotPassword')} />
      <Button title="Create an account" variant="secondary" onPress={() => navigation.navigate('Register')} />
      <Button
        title="Continue as guest"
        variant="ghost"
        onPress={() => {
          useApp.getState().set({ guest: true });
          navigation.reset({ index: 0, routes: [{ name: 'Main' }] });
        }}
      />
    </Screen>
  );
}

export function RegisterScreen({ navigation }: ScreenProps<'Register'>) {
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [lang, setLang] = useState<Lang>(useApp.getState().language);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const submit = async () => {
    if (!name.trim()) return setErr('Please enter your name.');
    if (!emailOk(email)) return setErr('Please enter a valid email.');
    if (password.length < 8 || !/\d/.test(password) || !/[a-zA-Z]/.test(password)) {
      return setErr('Password must be at least 8 characters with letters and a number.');
    }
    setBusy(true);
    setErr(null);
    try {
      const tok = await Auth.register(email.trim(), password, name.trim(), lang);
      await useAuth.getState().saveTokens(tok);
      useApp.getState().set({ guest: false, language: lang });
      useReminders.getState().load();
      navigation.reset({ index: 0, routes: [{ name: 'Main' }] });
    } catch (e) {
      setErr(e instanceof ApiError && e.code === 'email_taken' ? 'This email is already registered. Please sign in.' : errorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Screen>
      <T size="h2">Create your account</T>
      {err ? <Banner tone="error" text={err} /> : null}
      <Field label="Your name" value={name} onChangeText={setName} autoComplete="name" />
      <Field label="Email" value={email} onChangeText={setEmail} autoCapitalize="none" keyboardType="email-address" />
      <Field label="Password" value={password} onChangeText={setPassword} secureTextEntry hint="At least 8 characters, with letters and a number." />
      <T bold>Preferred language</T>
      <ChipRow options={[{ label: 'اردو', value: 'ur' }, { label: 'Roman Urdu', value: 'roman_ur' }, { label: 'English', value: 'en' }, { label: 'Punjabi', value: 'pa' }]} value={lang} onChange={setLang} />
      <Button title="Create account" onPress={submit} loading={busy} />
      <T size="small" muted>Your data is stored on the Suno Saathi server you run. Your voice samples are never used for model training unless you separately opt in.</T>
    </Screen>
  );
}

export function ForgotPasswordScreen({ navigation }: ScreenProps<'ForgotPassword'>) {
  const [email, setEmail] = useState('');
  const [code, setCode] = useState('');
  const [password, setPassword] = useState('');
  const [sent, setSent] = useState(false);
  const [info, setInfo] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const request = async () => {
    if (!emailOk(email)) return setErr('Enter your email.');
    setBusy(true);
    setErr(null);
    try {
      const r = await Auth.requestReset(email.trim());
      setSent(true);
      if (r.dev_reset_code) setCode(r.dev_reset_code);
      setInfo(r.message);
    } catch (e) {
      setErr(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };
  const confirm = async () => {
    setBusy(true);
    setErr(null);
    try {
      await Auth.confirmReset(code.trim(), password);
      navigation.replace('Login');
    } catch (e) {
      setErr(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Screen>
      {err ? <Banner tone="error" text={err} /> : null}
      {info ? <Banner text={info} /> : null}
      <Field label="Email" value={email} onChangeText={setEmail} autoCapitalize="none" keyboardType="email-address" />
      {!sent ? <Button title="Send reset code" onPress={request} loading={busy} /> : null}
      {sent ? (
        <>
          <Field label="Reset code" value={code} onChangeText={setCode} autoCapitalize="none" />
          <Field label="New password" value={password} onChangeText={setPassword} secureTextEntry />
          <Button title="Set new password" onPress={confirm} loading={busy} />
        </>
      ) : null}
    </Screen>
  );
}
