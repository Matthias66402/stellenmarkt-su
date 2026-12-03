import DOMPurify from 'dompurify'

// HTML aus Nutzer- oder KI-Texten (Stellenanzeigen, Anschreiben, Entwürfe)
// anzeigen: zusätzlich zu DOMPurify ohne Elemente, die externe Inhalte laden.
// Ein eingeschleustes <img src="https://...?mail=..."> würde sonst beim
// Anzeigen Daten an fremde Server schicken (Phase 3, Schritt 2,
// services/injection_guard.py).
const OPTIONS = {
    FORBID_TAGS: ['img', 'picture', 'source', 'svg', 'video', 'audio', 'iframe', 'object', 'embed', 'link',
        'style', 'form', 'input'],
    FORBID_ATTR: ['srcset', 'background', 'poster'],
}

export default function safeHtml(html) {
    return DOMPurify.sanitize(html || '', OPTIONS)
}
