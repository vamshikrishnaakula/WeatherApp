import { describe, packingTip } from '../weatherCodes.js';
import { fmtTemp, fmtWind } from '../units.js';

export default function CurrentWeather({ data, unit }) {
  const { place, current: c, daily } = data;
  const [label, icon] = describe(c.weather_code);
  return (
    <div className="current">
      <h2>{place.name}{place.country ? `, ${place.country}` : ''}</h2>
      <div className="current-main">
        <span className="big-icon" aria-hidden="true">{icon}</span>
        <div>
          <div className="big-temp">{fmtTemp(c.temperature_2m, unit)}</div>
          <div className="muted">{label} · Feels like {fmtTemp(c.apparent_temperature, unit)}</div>
        </div>
      </div>
      <ul className="details">
        <li>💧 Humidity <b>{c.relative_humidity_2m}%</b></li>
        <li>💨 Wind <b>{fmtWind(c.wind_speed_10m, unit)}</b></li>
        <li>🕒 Local time zone <b>{data.timezone}</b></li>
      </ul>
      <p className="tip">🎒 {packingTip(daily.temperature_2m_max[0], daily.temperature_2m_min[0], daily.precipitation_probability_max?.[0])}</p>
    </div>
  );
}
