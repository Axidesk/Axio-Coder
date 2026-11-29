const DURACAO = 170;
const FOLGA = 80;
const CURVA = 'cubic-bezier(0.4, 0, 0.2, 1)';

const saidas = new WeakMap();

function animar(elemento, de, para) {
    if (!elemento || typeof elemento.animate !== 'function') return null;
    return elemento.animate([{ opacity: de }, { opacity: para }], {
        duration: DURACAO,
        easing: CURVA,
        fill: 'both',
    });
}

function cancelarSaida(alvo) {
    const entrada = saidas.get(alvo);
    if (!entrada) return;
    clearTimeout(entrada.relogio);
    if (entrada.animacao) entrada.animacao.cancel();
    saidas.delete(alvo);
    alvo.classList.remove('vista-saindo');
}

function iniciarSaida(alvo) {
    cancelarSaida(alvo);
    alvo.classList.add('vista-saindo');
    const entrada = { relogio: 0, animacao: animar(alvo, 1, 0) };
    const terminar = () => {
        if (saidas.get(alvo) !== entrada) return;
        saidas.delete(alvo);
        alvo.classList.add('hidden');
        alvo.classList.remove('vista-saindo');
        if (entrada.animacao) entrada.animacao.cancel();
    };
    if (entrada.animacao) entrada.animacao.onfinish = terminar;
    entrada.relogio = setTimeout(terminar, DURACAO + FOLGA);
    saidas.set(alvo, entrada);
}

export function surgirSuave(elemento) {
    const animacao = animar(elemento, 0, 1);
    if (animacao) animacao.onfinish = () => animacao.cancel();
}

export function surgirTexto(elemento) {
    if (!elemento || typeof elemento.animate !== 'function') return;
    const animacao = elemento.animate(
        [{ opacity: 0.4, transform: 'translateY(4px)' }, { opacity: 1, transform: 'none' }],
        { duration: 160, easing: CURVA, fill: 'both' }
    );
    animacao.onfinish = () => animacao.cancel();
}

export function trocarVista(alvos, alvoVisivel) {
    for (const alvo of alvos) {
        if (!alvo) continue;
        if (alvo === alvoVisivel) {
            const escondido = alvo.classList.contains('hidden');
            cancelarSaida(alvo);
            alvo.classList.remove('hidden');
            if (escondido) surgirSuave(alvo);
            continue;
        }
        if (alvo.classList.contains('hidden')) continue;
        iniciarSaida(alvo);
    }
}
