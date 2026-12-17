import { describe } from '../weatherCodes.js';
import { fmtDay, fmtTemp } from '../units.js';

export default function Forecast({ daily, unit }) {
  return (
    <>
      <h3>5-day forecast</h3>
      <ul className="forecast">
        {daily.time.map((date, i) => {
          const [label, icon] = describe(daily.weather_code[i]);
          return (
            <li key={date} className="day">
              <div className="day-name">{fmtDay(date)}</div>
              <div className="day-icon" title={label} aria-label={label}>{icon}</div>
              <div><b>{fmtTemp(daily.temperature_2m_max[i], unit)}</b> <span className="muted">{fmtTemp(daily.temperature_2m_min[i], unit)}</span></div>
              <div className="muted small">☔ {daily.precipitation_probability_max?.[i] ?? 0}%</div>
            </li>
          );
        })}
      </ul>
    </>
  );
}
