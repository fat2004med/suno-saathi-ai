import { useColorScheme } from 'react-native';
import { useApp } from '../store/app';

const palette = {
  teal900: '#0E3B3A',
  teal700: '#145C59',
  teal500: '#1F8A84',
  teal100: '#D9EFEC',
  saffron: '#E9A23B',
  rose: '#C8566B',
  sand50: '#FBF8F3',
  sand100: '#F3EDE3',
  ink: '#1D2421',
  slate: '#5C6763',
  white: '#FFFFFF',
  night: '#0F1513',
  night2: '#18211E',
  night3: '#22302C',
};

export interface Theme {
  dark: boolean;
  colors: {
    bg: string;
    surface: string;
    surfaceAlt: string;
    text: string;
    textMuted: string;
    primary: string;
    primaryText: string;
    accent: string;
    danger: string;
    success: string;
    warning: string;
    border: string;
    aiBadge: string;
    aiBadgeText: string;
    originalBadge: string;
    bubbleUser: string;
    bubbleAi: string;
  };
  radius: { sm: number; md: number; lg: number; pill: number };
  space: (n: number) => number;
  font: { h1: number; h2: number; h3: number; body: number; small: number; tiny: number };
}

const base = {
  radius: { sm: 8, md: 14, lg: 22, pill: 999 },
  space: (n: number) => n * 4,
  font: { h1: 28, h2: 22, h3: 18, body: 16, small: 14, tiny: 12 },
};

export const lightTheme: Theme = {
  dark: false,
  colors: {
    bg: palette.sand50,
    surface: palette.white,
    surfaceAlt: palette.sand100,
    text: palette.ink,
    textMuted: palette.slate,
    primary: palette.teal700,
    primaryText: palette.white,
    accent: palette.saffron,
    danger: '#B3261E',
    success: '#2E7D4F',
    warning: '#9A6300',
    border: '#E2DACD',
    aiBadge: '#FFF1D6',
    aiBadgeText: '#7A4B00',
    originalBadge: palette.teal100,
    bubbleUser: palette.teal700,
    bubbleAi: palette.white,
  },
  ...base,
};

export const darkTheme: Theme = {
  dark: true,
  colors: {
    bg: palette.night,
    surface: palette.night2,
    surfaceAlt: palette.night3,
    text: '#EEF2F0',
    textMuted: '#A3B0AB',
    primary: palette.teal500,
    primaryText: palette.white,
    accent: palette.saffron,
    danger: '#F2B8B5',
    success: '#7FD3A0',
    warning: '#F5C46A',
    border: '#2E3B37',
    aiBadge: '#3D2F14',
    aiBadgeText: '#F5C46A',
    originalBadge: '#183B38',
    bubbleUser: palette.teal500,
    bubbleAi: palette.night3,
  },
  ...base,
};

export function useTheme(): Theme {
  const scheme = useColorScheme();
  const pref = useApp(s => s.theme);
  const dark = pref === 'dark' || (pref === 'system' && scheme === 'dark');
  return dark ? darkTheme : lightTheme;
}
