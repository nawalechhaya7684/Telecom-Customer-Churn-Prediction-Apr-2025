// Empty by default: the Vite dev server proxies /api and /uploads to the backend.
// Set VITE_API_URL (e.g. http://localhost:8000) to call the backend directly.
const BASE = import.meta.env.VITE_API_URL ?? "";

async function request(path, options) {
  let res;
  try {
    res = await fetch(`${BASE}${path}`, options);
  } catch {
    throw new Error("Cannot reach the classification server. Check that the backend is running on port 8000.");
  }
  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (body.detail) message = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
    } catch {
      // response had no JSON body
    }
    throw new Error(message);
  }
  return res.status === 204 ? null : res.json();
}

function filterParams({ label, status } = {}) {
  const params = new URLSearchParams();
  if (label) params.set("label", label);
  if (status) params.set("status", status);
  return params;
}

export const api = {
  health: () => request("/api/health"),
  stats: () => request("/api/stats"),

  predict: (file) => {
    const form = new FormData();
    form.append("file", file);
    return request("/api/predict", { method: "POST", body: form });
  },

  history: ({ limit = 20, offset = 0, ...filters } = {}) => {
    const params = filterParams(filters);
    params.set("limit", limit);
    params.set("offset", offset);
    return request(`/api/history?${params}`);
  },

  deleteRecord: (id) => request(`/api/history/${id}`, { method: "DELETE" }),
  clearRecords: () => request("/api/history", { method: "DELETE" }),

  exportUrl: (filters) => `${BASE}/api/history/export?${filterParams(filters)}`,
};

export const imageUrl = (path) => `${BASE}${path}`;
