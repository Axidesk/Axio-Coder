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

function pararAnimacao(alvo) {
    const entrada = saidas.get(alvo);
    if (!entrada) return;
    clearTimeout(entrada.relogio);
    if (entrada.animacao) entrada.animacao.cancel();
    saidas.delete(alvo);
}

function soltar(alvo) {
    alvo.classList.remove('vista-saindo');
    alvo.style.left = '';
    alvo.style.top = '';
    alvo.style.width = '';
    alvo.style.height = '';
}

function congelar(alvo) {
    const pai = alvo.offsetParent || alvo.parentElement;
    if (!pai) return;
    const caixa = alvo.getBoundingClientRect();
    if (!caixa.width || !caixa.height) return;
    const doPai = pai.getBoundingClientRect();
    const estilo = getComputedStyle(alvo);
    const margemTopo = parseFloat(estilo.marginTop) || 0;
    const margemEsq = parseFloat(estilo.marginLeft) || 0;
    alvo.classList.add('vista-saindo');
    alvo.style.left = (caixa.left - doPai.left - pai.clientLeft + pai.scrollLeft - margemEsq) + 'px';
    alvo.style.top = (caixa.top - doPai.top - pai.clientTop + pai.scrollTop - margemTopo) + 'px';
    alvo.style.width = caixa.width + 'px';
    alvo.style.height = caixa.height + 'px';
}

function iniciarSaida(alvo) {
    pararAnimacao(alvo);
    if (!alvo.classList.contains('vista-saindo')) congelar(alvo);
    const entrada = { relogio: 0, animacao: animar(alvo, 1, 0) };
    const terminar = () => {
        if (saidas.get(alvo) !== entrada) return;
        saidas.delete(alvo);
        alvo.classList.add('hidden');
        soltar(alvo);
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
    const lista = [...alvos].filter(Boolean);
    for (const alvo of lista) {
        if (alvo === alvoVisivel) continue;
        if (alvo.classList.contains('hidden')) continue;
        iniciarSaida(alvo);
    }
    if (!lista.includes(alvoVisivel)) return;
    pararAnimacao(alvoVisivel);
    const voltando = alvoVisivel.style.left !== '';
    const escondido = alvoVisivel.classList.contains('hidden');
    soltar(alvoVisivel);
    alvoVisivel.classList.remove('hidden');
    if (escondido || voltando) surgirSuave(alvoVisivel);
}
