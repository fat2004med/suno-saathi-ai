import React, { useEffect } from 'react';
import { ActivityIndicator, Text, View } from 'react-native';
import type { ScreenProps } from '../navigation/types';
import { useApp } from '../store/app';
import { useAuth } from '../store/auth';
import { useTheme } from '../theme';

export function SplashScreen({ navigation }: ScreenProps<'Splash'>) {
  const t = useTheme();
  const hydrated = useApp(s => s.hydrated);
  const onboarded = useApp(s => s.onboarded);
  const guest = useApp(s => s.guest);
  const loaded = useAuth(s => s.loaded);
  const user = useAuth(s => s.user);

  useEffect(() => {
    if (!hydrated || !loaded) return;
    const id = setTimeout(() => {
      if (!onboarded) navigation.replace('Onboarding');
      else if (user || guest) navigation.replace('Main');
      else navigation.replace('Login');
    }, 600);
    return () => clearTimeout(id);
  }, [hydrated, loaded, onboarded, user, guest, navigation]);

  return (
    <View style={{ flex: 1, backgroundColor: t.colors.primary, alignItems: 'center', justifyContent: 'center', gap: 12 }}>
      <Text style={{ color: '#fff', fontSize: 40, fontWeight: '800' }}>سنو ساتھی</Text>
      <Text style={{ color: '#fff', fontSize: 22, fontWeight: '700' }}>Suno Saathi AI</Text>
      <Text style={{ color: '#E7F3F1', fontSize: 14 }}>Aap ki baat, aap ki zabaan mein</Text>
      <ActivityIndicator color="#fff" style={{ marginTop: 24 }} />
    </View>
  );
}
