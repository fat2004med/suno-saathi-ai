jest.mock('@react-native-async-storage/async-storage', () => {
  const m = require('@react-native-async-storage/async-storage/jest');
  return m.default ? m : { __esModule: true, default: m };
});
jest.mock('@react-native-community/netinfo', () => ({
  fetch: jest.fn(async () => ({ isConnected: true })),
  addEventListener: jest.fn(() => () => {}),
}));
