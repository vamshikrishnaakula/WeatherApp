// Thin fetch wrapper: every failure becomes an Error with a user-friendly message.
async function request(path, options = {}) {
  let res;
  try {
    res = await fetch(`/api${path}`, {
      headers: { 'Content-Type': 'application/json' },
      ...options,
    });
  } catch {
    throw new Error('Cannot reach the server. Check your connection and that the API is running.');
  }
  if (res.status === 204) return null;
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.error || `Request failed (${res.status})`);
  return data;
}

export const getWeather = (q) => request(`/weather?q=${encodeURIComponent(q)}`);
export const listRecords = () => request('/records');
export const createRecord = (body) => request('/records', { method: 'POST', body: JSON.stringify(body) });
export const updateRecord = (id, body) => request(`/records/${id}`, { method: 'PUT', body: JSON.stringify(body) });
export const deleteRecord = (id) => request(`/records/${id}`, { method: 'DELETE' });
export const getExtras = (id) => request(`/records/${id}/extras`);
export const exportUrl = (format, id) => `/api/export?format=${format}${id ? `&id=${id}` : ''}`;
