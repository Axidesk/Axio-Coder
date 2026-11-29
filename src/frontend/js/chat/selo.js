export const AUTOR_DA_CASA = 'Axio Coder';
export const LOGO_DA_CASA = '/icons/icon.ico';

function iniciais(nome) {
    const produto = (nome || '').includes('/') ? nome.split('/').pop() : (nome || '');
    const partes = (produto || nome || '?').split(/[-_.\s]+/).filter(Boolean);
    if (!partes.length) return '?';
    const letras = partes.length > 1 ? partes[0][0] + partes[1][0] : partes[0].slice(0, 2);
    return letras.toUpperCase();
}

function tom(nome) {
    let soma = 0;
    for (let i = 0; i < (nome || '').length; i += 1) soma = (soma * 31 + nome.charCodeAt(i)) % 360;
    return soma;
}

export function seloDeItem(nome, enderecoDaMarca, limpo = false) {
    const selo = document.createElement('div');
    selo.className = 'item-selo' + (limpo ? ' selo-da-casa' : '');
    selo.textContent = iniciais(nome);
    if (!limpo) {
        const cor = tom(nome || '');
        selo.style.background = `hsl(${cor} 42% 28%)`;
        selo.style.color = `hsl(${cor} 62% 86%)`;
    }
    if (enderecoDaMarca) {
        const marca = document.createElement('img');
        marca.className = 'item-selo-marca';
        marca.src = enderecoDaMarca;
        marca.alt = '';
        marca.loading = 'lazy';
        marca.referrerPolicy = 'no-referrer';
        marca.addEventListener('error', () => marca.remove());
        selo.appendChild(marca);
    }
    return selo;
}
