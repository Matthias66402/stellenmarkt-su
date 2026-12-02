// Tailwind 3 im Vite-Build statt des Play-CDN (cdn.tailwindcss.com): kein
// Skript von fremden Servern (Datenschutz, Content-Security-Policy), gleiche
// Ausgabe wie bisher, nur die tatsächlich genutzten Klassen.
/** @type {import('tailwindcss').Config} */
export default {
    content: ['./index.html', './src/**/*.{js,jsx}'],
    theme: { extend: {} },
    plugins: [],
}
