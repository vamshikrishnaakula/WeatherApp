// The API maps OpenWeatherMap condition IDs to WMO codes for the UI.
const MAP = {
  0: ['Clear sky', '☀️'], 1: ['Mostly clear', '🌤️'], 2: ['Partly cloudy', '⛅'], 3: ['Overcast', '☁️'],
  45: ['Fog', '🌫️'], 48: ['Rime fog', '🌫️'],
  51: ['Light drizzle', '🌦️'], 53: ['Drizzle', '🌦️'], 55: ['Heavy drizzle', '🌧️'],
  56: ['Freezing drizzle', '🌧️'], 57: ['Freezing drizzle', '🌧️'],
  61: ['Light rain', '🌦️'], 63: ['Rain', '🌧️'], 65: ['Heavy rain', '🌧️'],
  66: ['Freezing rain', '🌧️'], 67: ['Freezing rain', '🌧️'],
  71: ['Light snow', '🌨️'], 73: ['Snow', '❄️'], 75: ['Heavy snow', '❄️'], 77: ['Snow grains', '❄️'],
  80: ['Rain showers', '🌦️'], 81: ['Rain showers', '🌧️'], 82: ['Violent showers', '⛈️'],
  85: ['Snow showers', '🌨️'], 86: ['Heavy snow showers', '🌨️'],
  95: ['Thunderstorm', '⛈️'], 96: ['Thunderstorm, hail', '⛈️'], 99: ['Severe thunderstorm', '⛈️'],
};
export const describe = (code) => MAP[code] ?? ['Unknown', '❓'];

// Simple packing tip from the forecast — a "not obvious" traveler feature
export function packingTip(maxC, minC, precip = 0) {
  const tips = [];
  if (maxC >= 28) tips.push('light clothing and sunscreen');
  else if (minC <= 5) tips.push('a warm coat');
  else tips.push('layers');
  if (precip >= 40) tips.push('an umbrella');
  return `Pack ${tips.join(' and ')}.`;
}
