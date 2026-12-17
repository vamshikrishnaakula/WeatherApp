import { useCallback, useEffect, useState } from 'react';
import { getWeather, listRecords } from './api.js';
import CurrentWeather from './components/CurrentWeather.jsx';
import Forecast from './components/Forecast.jsx';
import RecordForm from './components/RecordForm.jsx';
import RecordsTable from './components/RecordsTable.jsx';
import Footer from './components/Footer.jsx';

export default function App() {
  const [query, setQuery] = useState('');
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [unit, setUnit] = useState('C');
  const [records, setRecords] = useState([]);
  const [recordsError, setRecordsError] = useState('');

  const search = useCallback(async (q) => {
    if (!q.trim()) { setError('Please enter a location.'); return; }
    setLoading(true); setError('');
    try { setData(await getWeather(q)); }
    catch (e) { setData(null); setError(e.message); }
    finally { setLoading(false); }
  }, []);

  const useMyLocation = () => {
    if (!navigator.geolocation) { setError('Geolocation is not supported by your browser.'); return; }
    setLoading(true); setError('');
    navigator.geolocation.getCurrentPosition(
      ({ coords }) => { const q = `${coords.latitude.toFixed(4)}, ${coords.longitude.toFixed(4)}`; setQuery(q); search(q); },
      (err) => {
        setLoading(false);
        setError(err.code === 1 ? 'Location permission was denied. Type a location instead.' : 'Could not determine your location.');
      },
      { timeout: 10000 },
    );
  };

  const refresh = useCallback(async () => {
    try { setRecords(await listRecords()); setRecordsError(''); }
    catch (e) { setRecordsError(e.message); }
  }, []);
  useEffect(() => { refresh(); }, [refresh]);

  return (
    <div className="app">
      <header className="header">
        <h1>🌦️ Weather App</h1>
        <div className="unit-toggle" role="group" aria-label="Temperature unit">
          {['C', 'F'].map((u) => (
            <button key={u} className={unit === u ? 'active' : ''} onClick={() => setUnit(u)} aria-pressed={unit === u}>°{u}</button>
          ))}
        </div>
      </header>

      <main>
        <section className="card">
          <form className="search" onSubmit={(e) => { e.preventDefault(); search(query); }}>
            <input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="City, zip/postal code, landmark, or lat, lon"
              aria-label="Location"
            />
            <button type="submit" disabled={loading}>Search</button>
            <button type="button" className="secondary" onClick={useMyLocation} disabled={loading}>📍 My location</button>
          </form>
          {loading && <p className="muted" role="status">Loading…</p>}
          {error && <p className="error" role="alert">{error}</p>}
          {data && !loading && (<><CurrentWeather data={data} unit={unit} /><Forecast daily={data.daily} unit={unit} /></>)}
          {!data && !loading && !error && <p className="muted">Search for a place or use your current location to see the weather.</p>}
        </section>

        <RecordForm onSaved={refresh} />
        <RecordsTable records={records} error={recordsError} onChange={refresh} unit={unit} />
      </main>
      <Footer />
    </div>
  );
}
