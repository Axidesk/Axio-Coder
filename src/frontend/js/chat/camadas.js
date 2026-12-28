const controles = new Map();
let visivel = '';
const suspensas = [];
let restauradoEm = 0;

export function registrarCamada(id, controle) {
    if (id) controles.set(id, controle || {});
}

function controleDe(id) {
    return controles.get(id) || {};
}

export function camadaAberta(id) {
    const controle = controleDe(id);
    return !!(controle.aberta && controle.aberta());
}

export function camadaSuspensa(id) {
    return suspensas.includes(id);
}

export function houveRestauracaoRecente(ms = 150) {
    return Date.now() - restauradoEm < ms;
}

export function abrirCamada(id) {
    if (!controles.has(id) || visivel === id) return;
    if (visivel) {
        const atual = controleDe(visivel);
        if (!atual.aberta || atual.aberta()) {
            if (!suspensas.includes(visivel)) suspensas.push(visivel);
            try { if (atual.esconder) atual.esconder(); } catch (e) {}
        }
    }
    const pos = suspensas.indexOf(id);
    if (pos !== -1) suspensas.splice(pos, 1);
    visivel = id;
    const novo = controleDe(id);
    try { if (novo.mostrar) novo.mostrar(); } catch (e) {}
}

export function fecharCamada(id) {
    const pos = suspensas.indexOf(id);
    if (pos !== -1) suspensas.splice(pos, 1);
    if (visivel !== id) return;
    const atual = controleDe(id);
    try { if (atual.esconder) atual.esconder(); } catch (e) {}
    visivel = '';
    while (suspensas.length) {
        const anterior = suspensas.pop();
        if (!camadaAberta(anterior)) continue;
        visivel = anterior;
        restauradoEm = Date.now();
        try {
            const controle = controleDe(anterior);
            if (controle.mostrar) controle.mostrar();
        } catch (e) {}
        return;
    }
}
