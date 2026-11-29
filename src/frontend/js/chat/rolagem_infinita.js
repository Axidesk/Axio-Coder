export function criarVigiaDeFim(opcoes) {
    let observador = null;
    let listaAtual = null;
    const sentinela = document.createElement('div');
    sentinela.className = opcoes.classe || 'item-sentinela';
    sentinela.setAttribute('aria-hidden', 'true');

    return function vigiar(lista) {
        if (!lista) return;
        listaAtual = lista;
        if (!opcoes.haMais()) {
            if (observador) observador.disconnect();
            return;
        }
        lista.appendChild(sentinela);
        if (!observador) {
            observador = new IntersectionObserver((entradas) => {
                if (!entradas.some((entrada) => entrada.isIntersecting)) return;
                if (!opcoes.haMais() || opcoes.ocupado()) return;
                const curta = listaAtual.scrollHeight <= listaAtual.clientHeight + 8;
                if (curta && opcoes.quantidade() >= opcoes.teto) return;
                opcoes.aoChegar();
            }, { root: lista, rootMargin: '260px' });
        }
        observador.disconnect();
        observador.observe(sentinela);
    };
}
