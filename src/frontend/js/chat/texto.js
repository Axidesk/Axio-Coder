export function contar(n, singular, plural) {
    return `${n} ${n === 1 ? singular : plural}`;
}

export function formatarTamanhoEmKb(kb) {
    const v = Number(kb) || 0;
    if (v >= 1024) return (v / 1024).toFixed(1).replace('.', ',') + ' MB';
    return String(Math.round(v * 10) / 10).replace('.', ',') + ' KB';
}
