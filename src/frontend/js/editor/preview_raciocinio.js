import { EVENTOS_DE_FIM, eventoDoRaciocinio } from '/js/raciocinio_evento.js';

let ipcRenderer = null;
try {
    ipcRenderer = window.require('electron').ipcRenderer;
} catch (e) {
    ipcRenderer = null;
}

const turnoPorArea = new Map();

export function alimentarRaciocinio(dados) {
    if (!ipcRenderer || !dados || !dados.type) return;
    const area = dados.workspace || '';
    if (!area) return;
    if (dados.turn_id && dados.turn_id !== (turnoPorArea.get(area) || null)) {
        turnoPorArea.set(area, dados.turn_id);
        ipcRenderer.send('raciocinio:evento', { tipo: 'inicio', area });
    }
    if (EVENTOS_DE_FIM.has(dados.type)) {
        turnoPorArea.delete(area);
        ipcRenderer.send('raciocinio:evento', { tipo: 'fim', area });
        return;
    }
    const evento = eventoDoRaciocinio(dados);
    if (evento) ipcRenderer.send('raciocinio:evento', { ...evento, area });
}
