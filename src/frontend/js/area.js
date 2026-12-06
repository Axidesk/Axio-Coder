export function areaAtiva() {
    try {
        const viva = window.__axioAreaAtiva;
        return (typeof viva === 'function' ? viva() : '') || 'principal';
    } catch (e) {
        return 'principal';
    }
}

export function daAreaAtiva(area) {
    const dona = String(area || '');
    return !dona || dona === areaAtiva();
}
