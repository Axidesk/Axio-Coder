import { EVENTOS_DE_FIM, eventoDoRaciocinio } from '/js/raciocinio_evento.js';

const ALTURA_DA_BARRA = 38;
const ALTURA_ABERTA = 200;
const ALTURA_LARGA = 540;
const LIMITE_DA_FILA = 400;

let caixa = null;
let quadro = null;
let vista = null;
let lado = null;
let pronto = false;
let fila = [];
let aberto = false;
let largo = false;
let visivel = false;
let turnoAtual = null;

function receber(evento) {
    if (!lado || evento.source !== lado) return;
    const dados = evento.data;
    if (!dados || dados.origem !== 'rc-embutido') return;
    if (dados.tipo === 'pronto') {
        pronto = true;
        const pendentes = fila;
        fila = [];
        for (const mensagem of pendentes) entregar(mensagem);
        return;
    }
    if (dados.tipo === 'estado') {
        aberto = !dados.recolhido;
        if (typeof dados.largo === 'boolean') largo = dados.largo;
        aplicarCaixa();
    }
}

function entregar(mensagem) {
    if (!lado) return;
    lado.postMessage(Object.assign({ origem: 'axio-raciocinio' }, mensagem), '*');
}

function enviar(mensagem) {
    if (pronto && lado) entregar(mensagem);
    else if (fila.length < LIMITE_DA_FILA) fila.push(mensagem);
}

function pegar() {
    if (caixa) return true;
    caixa = document.getElementById('chat-raciocinio');
    quadro = document.getElementById('chat-raciocinio-frame');
    vista = document.getElementById('chat-view');
    if (!caixa || !quadro) {
        caixa = null;
        quadro = null;
        return false;
    }
    lado = quadro.contentWindow;
    window.addEventListener('message', receber);
    return true;
}

function aplicarCaixa() {
    if (!caixa) return;
    caixa.classList.toggle('rc-recolhido', !aberto);
    caixa.classList.toggle('rc-largo', largo && aberto);
    const altura = !aberto ? ALTURA_DA_BARRA : (largo ? ALTURA_LARGA : ALTURA_ABERTA);
    caixa.style.height = altura + 'px';
    aplicarFoco();
}

function aplicarFoco() {
    if (!vista) return;
    const emFoco = visivel && aberto;
    vista.classList.toggle('rc-foco', emFoco);
    vista.classList.toggle('rc-foco-largo', emFoco && largo);
}

function mostrar() {
    if (!pegar()) return;
    const jaEstava = visivel;
    visivel = true;
    if (!quadro.getAttribute('src')) quadro.setAttribute('src', '/raciocinio?embutido=1');
    aplicarCaixa();
    void caixa.offsetHeight;
    caixa.classList.add('rc-aceso');
    if (!jaEstava) enviar({ tipo: 'abrir' });
}

function esconder() {
    if (!caixa) return;
    visivel = false;
    caixa.classList.remove('rc-aceso');
    aplicarFoco();
}

export function esconderRaciocinioDoChat() {
    enviar({ tipo: 'sair' });
    esconder();
}

export function alimentarRaciocinioDoChat(dados) {
    if (!dados || !dados.type || !pegar()) return;
    if (dados.turn_id && dados.turn_id !== turnoAtual) {
        turnoAtual = dados.turn_id;
        aberto = false;
        enviar({ tipo: 'historico', eventos: [] });
        enviar({ tipo: 'recolha', valor: true });
        mostrar();
    }
    if (EVENTOS_DE_FIM.has(dados.type)) {
        esconderRaciocinioDoChat();
        return;
    }
    const evento = eventoDoRaciocinio(dados);
    if (!evento) return;
    mostrar();
    enviar({ tipo: 'evento', evento });
}
