import { createBottomTabNavigator } from '@react-navigation/bottom-tabs';
import { DarkTheme, DefaultTheme, NavigationContainer } from '@react-navigation/native';
import { createNativeStackNavigator } from '@react-navigation/native-stack';
import React from 'react';
import { Text } from 'react-native';
import { ConsentScreen } from '../screens/ConsentScreen';
import { ConversationHistoryScreen } from '../screens/ConversationHistoryScreen';
import { CreateVoiceProfileScreen } from '../screens/CreateVoiceProfileScreen';
import { DashboardScreen } from '../screens/DashboardScreen';
import { ApnoSeBaatScreen } from '../screens/ApnoSeBaatScreen';
import { AssistantChatScreen } from '../screens/AssistantChatScreen';
import { ForgotPasswordScreen, LoginScreen, RegisterScreen } from '../screens/AuthScreens';
import { HelpAboutScreen } from '../screens/HelpAboutScreen';
import { LovedOnesListScreen } from '../screens/LovedOnesListScreen';
import { NotesScreen } from '../screens/NotesScreen';
import { OfflineModeScreen } from '../screens/OfflineModeScreen';
import { OnboardingScreen } from '../screens/OnboardingScreen';
import { OriginalMemoriesScreen } from '../screens/OriginalMemoriesScreen';
import { PersonalTalkScreen } from '../screens/PersonalTalkScreen';
import { PrivacyCenterScreen } from '../screens/PrivacyCenterScreen';
import { ProfileDetailScreen } from '../screens/ProfileDetailScreen';
import { ProfilePermissionsScreen } from '../screens/ProfilePermissionsScreen';
import { RecordVoiceScreen } from '../screens/RecordVoiceScreen';
import { ReminderCreateScreen } from '../screens/ReminderCreateScreen';
import { SettingsScreen } from '../screens/SettingsScreen';
import { SplashScreen } from '../screens/SplashScreen';
import { TaskManagerScreen } from '../screens/TaskManagerScreen';
import { UploadRecordingScreen } from '../screens/UploadRecordingScreen';
import { VoiceAssistantScreen } from '../screens/VoiceAssistantScreen';
import { VoicePreviewScreen } from '../screens/VoicePreviewScreen';
import { VoiceProcessingStatusScreen } from '../screens/VoiceProcessingStatusScreen';
import { VoiceStudioScreen } from '../screens/VoiceStudioScreen';
import { useTheme } from '../theme';
import { navRef } from './navRef';
import type { RootStackParamList, TabParamList } from './types';

const Stack = createNativeStackNavigator<RootStackParamList>();
const Tab = createBottomTabNavigator<TabParamList>();

const icon = (glyph: string) => ({ color }: { color: string }) => <Text style={{ color, fontSize: 20 }}>{glyph}</Text>;

function MainTabs() {
  const t = useTheme();
  return (
    <Tab.Navigator
      screenOptions={{
        headerStyle: { backgroundColor: t.colors.bg },
        headerTitleStyle: { color: t.colors.text },
        headerShadowVisible: false,
        tabBarActiveTintColor: t.colors.primary,
        tabBarInactiveTintColor: t.colors.textMuted,
        tabBarStyle: { backgroundColor: t.colors.surface, borderTopColor: t.colors.border },
      }}>
      <Tab.Screen name="Home" component={DashboardScreen} options={{ title: 'Suno Saathi', tabBarLabel: 'Home', tabBarIcon: icon('⌂') }} />
      <Tab.Screen name="Assistant" component={AssistantChatScreen} options={{ title: 'AI Assistant', tabBarIcon: icon('✦') }} />
      <Tab.Screen name="ApnoSeBaat" component={ApnoSeBaatScreen} options={{ title: 'Apno Se Baat', tabBarIcon: icon('♡') }} />
      <Tab.Screen name="Tasks" component={TaskManagerScreen} options={{ title: 'Reminders', tabBarIcon: icon('⏰') }} />
      <Tab.Screen name="Settings" component={SettingsScreen} options={{ title: 'Settings', tabBarIcon: icon('⚙') }} />
    </Tab.Navigator>
  );
}

export function RootNavigator() {
  const t = useTheme();
  const navTheme = t.dark
    ? { ...DarkTheme, colors: { ...DarkTheme.colors, background: t.colors.bg, card: t.colors.bg, primary: t.colors.primary, text: t.colors.text } }
    : { ...DefaultTheme, colors: { ...DefaultTheme.colors, background: t.colors.bg, card: t.colors.bg, primary: t.colors.primary, text: t.colors.text } };
  return (
    <NavigationContainer ref={navRef} theme={navTheme}>
      <Stack.Navigator
        initialRouteName="Splash"
        screenOptions={{ headerStyle: { backgroundColor: t.colors.bg }, headerTintColor: t.colors.text, headerShadowVisible: false, animation: 'slide_from_right' }}>
        <Stack.Screen name="Splash" component={SplashScreen} options={{ headerShown: false }} />
        <Stack.Screen name="Onboarding" component={OnboardingScreen} options={{ headerShown: false }} />
        <Stack.Screen name="Login" component={LoginScreen} options={{ title: 'Sign in' }} />
        <Stack.Screen name="Register" component={RegisterScreen} options={{ title: 'Create account' }} />
        <Stack.Screen name="ForgotPassword" component={ForgotPasswordScreen} options={{ title: 'Reset password' }} />
        <Stack.Screen name="Main" component={MainTabs} options={{ headerShown: false }} />
        <Stack.Screen name="AssistantChat" component={AssistantChatScreen} options={{ title: 'Conversation' }} />
        <Stack.Screen name="VoiceAssistant" component={VoiceAssistantScreen} options={{ title: 'Voice Assistant' }} />
        <Stack.Screen name="VoiceStudio" component={VoiceStudioScreen} options={{ title: 'Voice Studio' }} />
        <Stack.Screen name="CreateVoiceProfile" component={CreateVoiceProfileScreen} options={{ title: 'Voice profile' }} />
        <Stack.Screen name="ProfileDetail" component={ProfileDetailScreen} options={{ title: 'Voice profile' }} />
        <Stack.Screen name="Consent" component={ConsentScreen} options={{ title: 'Consent & authorization' }} />
        <Stack.Screen name="UploadRecording" component={UploadRecordingScreen} options={{ title: 'Upload recording' }} />
        <Stack.Screen name="RecordVoice" component={RecordVoiceScreen} options={{ title: 'Record voice' }} />
        <Stack.Screen name="VoiceProcessingStatus" component={VoiceProcessingStatusScreen} options={{ title: 'Processing', headerBackVisible: true }} />
        <Stack.Screen name="VoicePreview" component={VoicePreviewScreen} options={{ title: 'Voice preview' }} />
        <Stack.Screen name="LovedOnesList" component={LovedOnesListScreen} options={{ title: 'Loved ones' }} />
        <Stack.Screen name="OriginalMemories" component={OriginalMemoriesScreen} options={{ title: 'Original voice memories' }} />
        <Stack.Screen name="PersonalTalk" component={PersonalTalkScreen} options={{ title: 'Personal Talk' }} />
        <Stack.Screen name="ConversationHistory" component={ConversationHistoryScreen} options={{ title: 'Conversation history' }} />
        <Stack.Screen name="ProfilePermissions" component={ProfilePermissionsScreen} options={{ title: 'Profile permissions' }} />
        <Stack.Screen name="ReminderCreate" component={ReminderCreateScreen} options={{ title: 'Reminder' }} />
        <Stack.Screen name="Notes" component={NotesScreen} options={{ title: 'Notes' }} />
        <Stack.Screen name="PrivacyCenter" component={PrivacyCenterScreen} options={{ title: 'Privacy center' }} />
        <Stack.Screen name="OfflineMode" component={OfflineModeScreen} options={{ title: 'Offline mode' }} />
        <Stack.Screen name="HelpAbout" component={HelpAboutScreen} options={{ title: 'Help & about' }} />
      </Stack.Navigator>
    </NavigationContainer>
  );
}

