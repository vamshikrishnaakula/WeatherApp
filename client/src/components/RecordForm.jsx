import { useState } from 'react';
import { createRecord } from '../api.js';

const today = () => new Date().toISOString().slice(0, 10);

export default function RecordForm({ onSaved }) {
  const [form, setForm] = useState({ location: '', start_date: today(), end_date: today(), notes: '' });
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState({ type: '', text: '' });
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });

  const submit = async (e) => {
    e.preventDefault();
    // light client-side checks; the server is the source of truth
    if (!form.location.trim()) return setMsg({ type: 'error', text: 'Location is required.' });
    if (form.start_date > form.end_date) return setMsg({ type: 'error', text: 'Start date must be on or before end date.' });
    setBusy(true); setMsg({ type: '', text: '' });
    try {
      const rec = await createRecord(form);
      setMsg({ type: 'ok', text: `Saved “${rec.location_name}” (${rec.daily.length} days).` });
      onSaved();
    } catch (err) { setMsg({ type: 'error', text: err.message }); }
    finally { setBusy(false); }
  };

  return (
    <section className="card">
      <h2>Save a weather lookup for a date range</h2>
      <form className="grid-form" onSubmit={submit}>
        <label>Location<input value={form.location} onChange={set('location')} placeholder="e.g. Paris, 11776, Eiffel Tower" /></label>
        <label>Start<input type="date" value={form.start_date} onChange={set('start_date')} /></label>
        <label>End<input type="date" value={form.end_date} onChange={set('end_date')} /></label>
        <label className="wide">Notes (optional)<input value={form.notes} onChange={set('notes')} maxLength={500} /></label>
        <button type="submit" disabled={busy}>{busy ? 'Saving…' : 'Fetch & save'}</button>
      </form>
      {msg.text && <p className={msg.type === 'error' ? 'error' : 'success'} role="alert">{msg.text}</p>}
    </section>
  );
}
