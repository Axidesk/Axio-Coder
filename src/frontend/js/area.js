export function areaAtiva() {
    try {
        const viva = window.__axioAreaAtiva;
        return (typeof viva === 'function' ? viva() : '') || 'principal';
    } catch (e) {
        return 'principal';
    }
}
