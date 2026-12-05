import { EVENTOS_DE_FIM, eventoDoRaciocinio } from '/js/raciocinio_evento.js';

let ipcRenderer = null;
try {
    ipcRenderer = window.require('electron').ipcRenderer;
} catch (e) {
    ipcRenderer = null;
}

let turnoAtual = null;

export function alimentarRaciocinio(dados) {
    if (!ipcRenderer || !dados || !dados.type) return;
    const area = dados.workspace || '';
    if (!area) return;
    const ativa = typeof window.__axioAreaAtiva === 'function' ? window.__axioAreaAtiva() : '';
    if (ativa && area !== ativa) return;
    if (dados.turn_id && dados.turn_id !== turnoAtual) {
        turnoAtual = dados.turn_id;
        ipcRenderer.send('raciocinio:evento', { tipo: 'inicio', area });
    }
    if (EVENTOS_DE_FIM.has(dados.type)) {
        ipcRenderer.send('raciocinio:evento', { tipo: 'fim', area });
        return;
    }
    const evento = eventoDoRaciocinio(dados);
    if (evento) ipcRenderer.send('raciocinio:evento', { ...evento, area });
}
