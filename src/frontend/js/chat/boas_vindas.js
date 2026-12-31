import { temChaveConfigurada, ativarChaveDoBoasVindas } from './settings.js';

const PASSOS = [
    ['Crie a sua chave', 'Gere uma chave de API no painel da DeepSeek, no menu API Keys.'],
    ['Recarregue o saldo', 'O uso \u00e9 cobrado por token. Adicione cr\u00e9ditos \u00e0 conta para a chave responder.'],
    ['Comece a conversar', 'Insira a chave no campo abaixo e clique em Come\u00e7ar.'],
];

let _aoAtivar = null;
let _ligado = false;

function modal() {
    return document.getElementById('boas-vindas');
}

function mostrarErro(texto) {
    const erro = document.getElementById('bv-erro');
    if (!erro) return;
    erro.textContent = texto || '';
    erro.classList.toggle('hidden', !texto);
}

export function abrirBoasVindas() {
    const caixa = modal();
    if (!caixa) return;
    caixa.classList.add('aberto');
    mostrarErro('');
    const campo = document.getElementById('bv-chave');
    if (campo) {
        campo.value = '';
        atualizarBotaoDeAtivar();
        setTimeout(() => campo.focus(), 80);
    }
}

export function fecharBoasVindas() {
    const caixa = modal();
    if (caixa) caixa.classList.remove('aberto');
    _aoAtivar = null;
}

export async function garantirChaveDeApi(aoAtivar) {
    if (await temChaveConfigurada()) return true;
    _aoAtivar = typeof aoAtivar === 'function' ? aoAtivar : null;
    abrirBoasVindas();
    return false;
}

async function ativar() {
    if (_ligado) return;
    const campo = document.getElementById('bv-chave');
    const valor = (campo && campo.value ? campo.value : '').trim();
    if (!valor) {
        mostrarErro('Insira a chave de API no campo acima.');
        return;
    }
    _ligado = true;
    const botao = document.getElementById('bv-ativar');
    if (botao) {
        botao.disabled = true;
        botao.textContent = 'A come\u00e7ar\u2026';
    }
    mostrarErro('');
    const ok = await ativarChaveDoBoasVindas('deepseek', valor);
    _ligado = false;
    if (botao) {
        botao.disabled = false;
        botao.textContent = 'Come\u00e7ar';
    }
    if (!ok) {
        mostrarErro('Chave de API inv\u00e1lida. Confira a chave e tente de novo.');
        return;
    }
    const seguir = _aoAtivar;
    _aoAtivar = null;
    fecharBoasVindas();
    if (typeof seguir === 'function') seguir();
}

function atualizarBotaoDeAtivar() {
    const campo = document.getElementById('bv-chave');
    const clip = document.getElementById('bv-ativar-clip');
    if (!campo || !clip) return;
    clip.classList.toggle('aberto', Boolean(campo.value.trim()));
}

(function ligar() {
    const caixa = modal();
    if (!caixa) return;
    caixa.querySelectorAll('[data-bv-passo]').forEach((bloco) => {
        const par = PASSOS[Number(bloco.dataset.bvPasso)];
        if (!par) return;
        const titulo = bloco.querySelector('.boas-vindas-passo-titulo');
        const texto = bloco.querySelector('.boas-vindas-passo-texto');
        if (titulo) titulo.textContent = par[0];
        if (texto) texto.textContent = par[1];
    });
    const fechar = document.getElementById('bv-fechar');
    if (fechar) fechar.addEventListener('click', fecharBoasVindas);
    const ativarBotao = document.getElementById('bv-ativar');
    if (ativarBotao) ativarBotao.addEventListener('click', ativar);
    const campo = document.getElementById('bv-chave');
    if (campo) {
        campo.addEventListener('keydown', (evento) => {
            if (evento.key === 'Enter') {
                evento.preventDefault();
                if (campo.value.trim()) ativar();
            }
        });
        campo.addEventListener('input', () => {
            mostrarErro('');
            atualizarBotaoDeAtivar();
        });
    }
    caixa.addEventListener('click', (evento) => {
        if (evento.target === caixa) fecharBoasVindas();
    });
    document.addEventListener('keydown', (evento) => {
        if (evento.key === 'Escape' && caixa.classList.contains('aberto')) fecharBoasVindas();
    });
})();
