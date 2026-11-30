const path = require('path');
const fs = require('fs');
const { BrowserWindow, screen } = require('electron');

let janelaDoOverlay = null;
let ultimaCaixa = '';

const CAMINHO_RASTREIO = path.join(__dirname, '..', '_rastreio_cursores.jsonl');

function rastrear(dados) {
    try {
        fs.appendFileSync(CAMINHO_RASTREIO,
            JSON.stringify(Object.assign({ t: Date.now() / 1000, etapa: 'overlay' }, dados)) + '\n');
    } catch (e) {}
}

function escalaDaTela() {
    try {
        return screen.getPrimaryDisplay().scaleFactor || 1;
    } catch (e) {
        return 1;
    }
}

function garantir() {
    if (janelaDoOverlay && !janelaDoOverlay.isDestroyed()) return janelaDoOverlay;
    janelaDoOverlay = new BrowserWindow({
        width: 600,
        height: 400,
        frame: false,
        transparent: true,
        backgroundColor: '#00000000',
        hasShadow: false,
        resizable: false,
        movable: false,
        minimizable: false,
        maximizable: false,
        fullscreenable: false,
        skipTaskbar: true,
        focusable: false,
        show: false,
        alwaysOnTop: true,
        webPreferences: {
            nodeIntegration: true,
            contextIsolation: false,
            backgroundThrottling: false
        }
    });
    janelaDoOverlay.setAlwaysOnTop(true, 'screen-saver');
    janelaDoOverlay.setIgnoreMouseEvents(true, { forward: true });
    janelaDoOverlay.setMenuBarVisibility(false);
    janelaDoOverlay.loadFile(path.join(__dirname, 'frontend', 'agentes.html'));
    janelaDoOverlay.once('ready-to-show', () => {
        if (!janelaDoOverlay || janelaDoOverlay.isDestroyed()) return;
        janelaDoOverlay.setBounds({ x: -32000, y: -32000, width: 600, height: 400 });
        janelaDoOverlay.showInactive();
    });
    janelaDoOverlay.on('closed', () => {
        janelaDoOverlay = null;
        ultimaCaixa = '';
    });
    return janelaDoOverlay;
}

function enviar(janela, dados) {
    const despachar = () => {
        if (!janela || janela.isDestroyed()) return;
        try {
            janela.webContents.send('agentes', dados);
        } catch (e) {}
    };
    if (janela.webContents.isLoading()) {
        janela.webContents.once('did-finish-load', despachar);
        return;
    }
    despachar();
}

function atualizar(dados) {
    const pedido = dados || {};
    const cursores = pedido.cursores || [];
    const caixa = pedido.janela || {};
    const largura = Number(caixa.largura) || 0;
    const altura = Number(caixa.altura) || 0;
    const deveMostrar = !!pedido.visivel && cursores.length > 0 && largura > 40 && altura > 40;
    const janela = garantir();
    rastrear({
        recebi: cursores.length, visivel: !!pedido.visivel, largura, altura,
        deveMostrar, destruida: !janela || janela.isDestroyed(),
        carregando: janela ? janela.webContents.isLoading() : null,
        visivelJanela: janela && !janela.isDestroyed() ? janela.isVisible() : null,
        nomes: cursores.map(c => c.nome)
    });
    if (!deveMostrar) {
        enviar(janela, { cursores: [] });
        return { ok: true, visivel: false };
    }
    const factor = escalaDaTela();
    const caixaEmDip = {
        x: Math.round((Number(caixa.x) || 0) / factor),
        y: Math.round((Number(caixa.y) || 0) / factor),
        width: Math.round(largura / factor),
        height: Math.round(altura / factor)
    };
    const chave = caixaEmDip.x + ':' + caixaEmDip.y + ':' + caixaEmDip.width + ':' + caixaEmDip.height;
    if (chave !== ultimaCaixa) {
        janela.setBounds(caixaEmDip);
        ultimaCaixa = chave;
        rastrear({ etapa: 'mover', caixa: caixaEmDip, factor });
    }
    if (!janela.isVisible()) janela.showInactive();
    enviar(janela, { cursores });
    return { ok: true, visivel: true, caixa: caixaEmDip };
}

function esconder() {
    if (janelaDoOverlay && !janelaDoOverlay.isDestroyed()) {
        enviar(janelaDoOverlay, { cursores: [] });
    }
}

function destruir() {
    if (janelaDoOverlay && !janelaDoOverlay.isDestroyed()) janelaDoOverlay.destroy();
    janelaDoOverlay = null;
}

module.exports = { atualizar, esconder, destruir };
