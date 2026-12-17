export const toUnit = (c, unit) => (unit === 'F' ? c * 9 / 5 + 32 : c);
export const fmtTemp = (c, unit) => (c == null ? '–' : `${Math.round(toUnit(c, unit))}°${unit}`);
export const fmtWind = (kmh, unit) => (kmh == null ? '–' : unit === 'F' ? `${Math.round(kmh * 0.621)} mph` : `${Math.round(kmh)} km/h`);
export const fmtDay = (iso) => new Date(`${iso}T12:00:00`).toLocaleDateString(undefined, { weekday: 'short', month: 'short', day: 'numeric' });
