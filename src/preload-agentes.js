const { contextBridge, ipcRenderer } = require('electron');

contextBridge.exposeInMainWorld('axioAgentes', {
    aoAtualizar: function (retorno) {
        ipcRenderer.on('agentes', function (_evento, dados) { retorno(dados); });
    },
    pronto: function () {
        ipcRenderer.send('agentes-pronto', null);
    },
    registar: function (dados) {
        ipcRenderer.send('agentes-rastreio', dados || {});
    }
});
