// ?? statt ||: ein leerer Wert ("") bleibt erhalten und ergibt relative Pfade (gleiche
// Origin, z.B. hinter einem Reverse-Proxy); nur ein fehlender Wert fällt auf localhost zurück.
export const API_BASE = import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:5003'

async function request(path, options = {}) {
  const isFormData = options.body instanceof FormData
  const response = await fetch(`${API_BASE}${path}`, {
    credentials: 'include',
    ...options,
    headers: {
      ...(isFormData ? {} : { 'Content-Type': 'application/json' }),
      ...options.headers,
    },
  })

  let data = null
  try {
    data = await response.json()
  } catch {
    data = null
  }

  if (!response.ok) {
    const error = new Error((data && data.error) || `Anfrage fehlgeschlagen (${response.status})`)
    error.status = response.status
    error.data = data
    throw error
  }
  return data
}

export const apiGet = (path) => request(path)
export const apiPost = (path, body, headers) =>
  request(path, {
    method: 'POST',
    body: body instanceof FormData ? body : JSON.stringify(body),
    headers,
  })
export const apiPut = (path, body) => request(path, { method: 'PUT', body: JSON.stringify(body) })
export const apiPatch = (path, body) => request(path, { method: 'PATCH', body: JSON.stringify(body) })
export const apiDelete = (path, body) =>
  request(path, { method: 'DELETE', ...(body ? { body: JSON.stringify(body) } : {}) })

// GET mit Datei-Antwort (z.B. PDF-Download): liefert ein Blob statt JSON.
export async function apiGetBlob(path) {
  const response = await fetch(`${API_BASE}${path}`, { credentials: 'include' })
  if (!response.ok) {
    let data = null
    try {
      data = await response.json()
    } catch {
      data = null
    }
    throw new Error((data && data.error) || `Anfrage fehlgeschlagen (${response.status})`)
  }
  return response.blob()
}

// POST mit JSON-Body und Datei-Antwort (z.B. Datenexport mit Passwort): liefert
// { blob, filename } - der Dateiname kommt aus Content-Disposition.
export async function apiPostBlob(path, body) {
  const response = await fetch(`${API_BASE}${path}`, {
    method: 'POST',
    credentials: 'include',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  if (!response.ok) {
    let data = null
    try {
      data = await response.json()
    } catch {
      data = null
    }
    throw new Error((data && data.error) || `Anfrage fehlgeschlagen (${response.status})`)
  }
  const disposition = response.headers.get('Content-Disposition') || ''
  const match = disposition.match(/filename="?([^";]+)"?/)
  return { blob: await response.blob(), filename: match ? match[1] : 'download' }
}

// Blob als Datei herunterladen (Browser-Dialog "Speichern").
export function saveBlob(blob, filename) {
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  document.body.appendChild(link)
  link.click()
  link.remove()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}
