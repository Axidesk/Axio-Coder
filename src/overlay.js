const path = require('path');
const { BrowserWindow, screen } = require('electron');

let janelaDoOverlay = null;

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
    janelaDoOverlay.on('closed', () => {
        janelaDoOverlay = null;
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
    if (!deveMostrar) {
        if (!janela.isDestroyed() && janela.isVisible()) janela.hide();
        return { ok: true, visivel: false };
    }
    const factor = escalaDaTela();
    const caixaEmDip = {
        x: Math.round((Number(caixa.x) || 0) / factor),
        y: Math.round((Number(caixa.y) || 0) / factor),
        width: Math.round(largura / factor),
        height: Math.round(altura / factor)
    };
    janela.setBounds(caixaEmDip);
    if (!janela.isVisible()) janela.showInactive();
    enviar(janela, { cursores });
    return { ok: true, visivel: true, caixa: caixaEmDip };
}

function esconder() {
    if (janelaDoOverlay && !janelaDoOverlay.isDestroyed() && janelaDoOverlay.isVisible()) {
        janelaDoOverlay.hide();
    }
}

function destruir() {
    if (janelaDoOverlay && !janelaDoOverlay.isDestroyed()) janelaDoOverlay.destroy();
    janelaDoOverlay = null;
}

module.exports = { atualizar, esconder, destruir };
