import { useState } from 'react';
import { deleteRecord, exportUrl, getExtras, updateRecord } from '../api.js';
import { fmtTemp } from '../units.js';

const FORMATS = ['json', 'csv', 'xml', 'md', 'pdf'];

export default function RecordsTable({ records, error, onChange, unit }) {
  const [editing, setEditing] = useState(null);   // {id, location, start_date, end_date, notes}
  const [extras, setExtras] = useState(null);     // {id, data}
  const [msg, setMsg] = useState('');

  const run = async (fn) => {
    setMsg('');
    try { await fn(); onChange(); } catch (e) { setMsg(e.message); }
  };

  const save = () => run(async () => {
    const { id, ...body } = editing;
    await updateRecord(id, body);
    setEditing(null);
  });
  const remove = (r) => {
    if (window.confirm(`Delete the record for ${r.location_name}?`)) run(() => deleteRecord(r.id));
  };
  const showExtras = (id) => run(async () => setExtras({ id, data: await getExtras(id) }));

  return (
    <section className="card">
      <div className="row-between">
        <h2>Saved records</h2>
        <div className="export">
          Export:&nbsp;
          {FORMATS.map((f) => <a key={f} className="pill" href={exportUrl(f)} download>{f.toUpperCase()}</a>)}
        </div>
      </div>
      {error && <p className="error">{error}</p>}
      {msg && <p className="error" role="alert">{msg}</p>}
      {!records.length && !error && <p className="muted">No records yet. Save one above.</p>}

      <div className="table-wrap">
        {records.length > 0 && (
          <table>
            <thead><tr><th>Location</th><th>Dates</th><th>Avg high / low</th><th>Notes</th><th>Actions</th></tr></thead>
            <tbody>
              {records.map((r) => {
                const avg = (k) => r.daily.reduce((s, d) => s + d[k], 0) / r.daily.length;
                const isEditing = editing?.id === r.id;
                return (
                  <tr key={r.id}>
                    {isEditing ? (
                      <>
                        <td><input value={editing.location} onChange={(e) => setEditing({ ...editing, location: e.target.value })} /></td>
                        <td className="dates">
                          <input type="date" value={editing.start_date} onChange={(e) => setEditing({ ...editing, start_date: e.target.value })} />
                          <input type="date" value={editing.end_date} onChange={(e) => setEditing({ ...editing, end_date: e.target.value })} />
                        </td>
                        <td>—</td>
                        <td><input value={editing.notes} onChange={(e) => setEditing({ ...editing, notes: e.target.value })} /></td>
                        <td className="actions"><button onClick={save}>Save</button><button className="secondary" onClick={() => setEditing(null)}>Cancel</button></td>
                      </>
                    ) : (
                      <>
                        <td>{r.location_name}{r.country ? `, ${r.country}` : ''}</td>
                        <td>{r.start_date} → {r.end_date}</td>
                        <td>{fmtTemp(avg('temp_max'), unit)} / {fmtTemp(avg('temp_min'), unit)}</td>
                        <td>{r.notes}</td>
                        <td className="actions">
                          <button className="secondary" onClick={() => showExtras(r.id)}>Map</button>
                          <button className="secondary" onClick={() => setEditing({ id: r.id, location: r.query, start_date: r.start_date, end_date: r.end_date, notes: r.notes })}>Edit</button>
                          <button className="danger" onClick={() => remove(r)}>Delete</button>
                        </td>
                      </>
                    )}
                  </tr>
                );
              })}
            </tbody>
          </table>
        )}
      </div>

      {extras && (
        <div className="extras">
          <div className="row-between"><h3>Map &amp; videos</h3><button className="secondary" onClick={() => setExtras(null)}>Close</button></div>
          <iframe title="Map" src={extras.data.map.embedUrl} loading="lazy" />
          <p><a href={extras.data.map.googleMapsUrl} target="_blank" rel="noreferrer">Open in Google Maps</a> · <a href={extras.data.videos.searchUrl} target="_blank" rel="noreferrer">Watch travel videos on YouTube</a></p>
          {extras.data.videos.items.length > 0 && (
            <div className="videos">
              {extras.data.videos.items.map((v) => (
                <iframe key={v.id} title={v.title} src={`https://www.youtube.com/embed/${v.id}`} allowFullScreen loading="lazy" />
              ))}
            </div>
          )}
        </div>
      )}
    </section>
  );
}
