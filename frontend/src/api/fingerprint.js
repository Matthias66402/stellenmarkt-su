// Leichtgewichtiger Browser-Fingerprint für die Anfrage-Limits des KI-Assistenten
// (Header X-Client-Fingerprint, ausgewertet in services/assistant_guard.py).
// Kein Tracking über Seiten hinweg - nur ein stabiler Schlüssel pro Gerät/Browser,
// damit Limits nicht durch Löschen von Cookies umgangen werden können.

let cached = null

function canvasSignature() {
    try {
        const canvas = document.createElement('canvas')
        canvas.width = 220
        canvas.height = 40
        const ctx = canvas.getContext('2d')
        ctx.textBaseline = 'top'
        ctx.font = '16px Arial'
        ctx.fillStyle = '#f60'
        ctx.fillRect(100, 1, 62, 20)
        ctx.fillStyle = '#069'
        ctx.fillText('Stellenmarkt-AI 🪄', 2, 15)
        ctx.fillStyle = 'rgba(102, 204, 0, 0.7)'
        ctx.fillText('Stellenmarkt-AI 🪄', 4, 17)
        return canvas.toDataURL()
    } catch {
        return 'no-canvas'
    }
}

async function sha256Hex(text) {
    const bytes = new TextEncoder().encode(text)
    const digest = await crypto.subtle.digest('SHA-256', bytes)
    return Array.from(new Uint8Array(digest))
        .map((b) => b.toString(16).padStart(2, '0'))
        .join('')
}

export function getFingerprint() {
    if (!cached) {
        const parts = [
            navigator.userAgent,
            (navigator.languages || [navigator.language]).join(','),
            Intl.DateTimeFormat().resolvedOptions().timeZone,
            `${screen.width}x${screen.height}x${screen.colorDepth}`,
            window.devicePixelRatio,
            navigator.hardwareConcurrency,
            navigator.platform,
            canvasSignature(),
        ]
        // crypto.subtle gibt es nur in sicheren Kontexten (https, localhost) -
        // sonst ohne Fingerprint (der Server drosselt dann strenger).
        cached = crypto.subtle
            ? sha256Hex(parts.join('|')).catch(() => '')
            : Promise.resolve('')
    }
    return cached
}
