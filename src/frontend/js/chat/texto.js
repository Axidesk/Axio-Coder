export function contar(n, singular, plural) {
    return `${n} ${n === 1 ? singular : plural}`;
}
