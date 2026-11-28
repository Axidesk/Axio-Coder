import { EVENTOS_DE_FIM, eventoDoRaciocinio } from '/js/raciocinio_evento.js';

const ALTURA_DA_BARRA = 38;
const ALTURA_ABERTA = 212;
const LIMITE_DA_FILA = 400;

let caixa = null;
let quadro = null;
let lado = null;
let pronto = false;
let fila = [];
let aberto = true;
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
        if (visivel) caixa.style.height = (aberto ? ALTURA_ABERTA : ALTURA_DA_BARRA) + 'px';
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
    if (!caixa || !quadro) {
        caixa = null;
        quadro = null;
        return false;
    }
    lado = quadro.contentWindow;
    window.addEventListener('message', receber);
    return true;
}

function mostrar() {
    if (visivel || !pegar()) return;
    visivel = true;
    if (!quadro.getAttribute('src')) quadro.setAttribute('src', '/raciocinio?embutido=1');
    caixa.style.height = (aberto ? ALTURA_ABERTA : ALTURA_DA_BARRA) + 'px';
}

function esconder() {
    if (!caixa) return;
    visivel = false;
    caixa.style.height = '0px';
}

export function esconderRaciocinioDoChat() {
    enviar({ tipo: 'sair' });
    esconder();
}

export function alimentarRaciocinioDoChat(dados) {
    if (!dados || !dados.type || !pegar()) return;
    if (dados.turn_id && dados.turn_id !== turnoAtual) {
        turnoAtual = dados.turn_id;
        enviar({ tipo: 'historico', eventos: [] });
        enviar({ tipo: 'recolha', valor: !aberto });
        enviar({ tipo: 'abrir' });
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
