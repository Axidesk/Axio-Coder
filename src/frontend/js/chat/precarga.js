const _guardados = new Map();
const _emVoo = new Map();

export function lerDoCache(endereco) {
    const guardado = _guardados.get(String(endereco));
    return guardado || null;
}

export async function pedirEmCache(endereco) {
    const chave = String(endereco);
    if (_emVoo.has(chave)) return _emVoo.get(chave);
    const pedido = fetch(chave)
        .then((resposta) => resposta.json())
        .then((dados) => {
            _guardados.set(chave, dados);
            return dados;
        })
        .finally(() => {
            _emVoo.delete(chave);
        });
    _emVoo.set(chave, pedido);
    return pedido;
}

export function precarregar(tarefas) {
    const correr = () => {
        tarefas.forEach((tarefa) => {
            try {
                const pedido = tarefa();
                if (pedido && typeof pedido.catch === 'function') pedido.catch(() => {});
            } catch (e) {
                return;
            }
        });
    };
    if (typeof requestIdleCallback === 'function') requestIdleCallback(correr, { timeout: 3000 });
    else setTimeout(correr, 1200);
}
