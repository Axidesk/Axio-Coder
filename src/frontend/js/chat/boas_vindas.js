import { temChaveConfigurada, ativarChaveDoBoasVindas } from './settings.js';

const TEXTOS = {
    deepseek: {
        placeholder: 'sk-...',
        link: 'https://platform.deepseek.com/api_keys',
        passos: [
            ['Crie a sua chave', 'Abra o painel da DeepSeek, entre na sua conta e crie uma chave de API no menu API Keys.'],
            ['Recarregue o saldo', 'A DeepSeek cobra por uso. Carregue um pequeno saldo no painel: a chave só responde com créditos.'],
            ['Cole a chave aqui', 'Cole a chave no campo abaixo e ative. Ela fica guardada nas Configurações e a conversa já começa.'],
        ],
    },
    google: {
        placeholder: 'AQ.Ab8...',
        link: 'https://aistudio.google.com/apikey',
        passos: [
            ['Crie a sua chave', 'Abra o Google AI Studio, entre com a sua conta e crie uma chave de API.'],
            ['Veja o seu plano', 'O AI Studio tem um nível gratuito. Para mais uso, ative a faturação no Google Cloud.'],
            ['Cole a chave aqui', 'Cole a chave no campo abaixo e ative. Ela fica guardada nas Configurações e a conversa já começa.'],
        ],
    },
};

let _aoAtivar = null;
let _provedor = 'deepseek';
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

function escolherProvedor(nome) {
    _provedor = nome === 'google' ? 'google' : 'deepseek';
    document.querySelectorAll('[data-bv-provedor]').forEach((botao) => {
        botao.classList.toggle('ativa', botao.dataset.bvProvedor === _provedor);
    });
    const t = TEXTOS[_provedor];
    const campo = document.getElementById('bv-chave');
    if (campo) campo.placeholder = t.placeholder;
    const link = document.getElementById('bv-obter');
    if (link) link.href = t.link;
    document.querySelectorAll('[data-bv-passo]').forEach((bloco) => {
        const i = Number(bloco.dataset.bvPasso);
        const titulo = bloco.querySelector('.boas-vindas-passo-titulo');
        const texto = bloco.querySelector('.boas-vindas-passo-texto');
        if (titulo) titulo.textContent = t.passos[i][0];
        if (texto) texto.textContent = t.passos[i][1];
    });
}

export function abrirBoasVindas() {
    const caixa = modal();
    if (!caixa) return;
    caixa.classList.add('aberto');
    mostrarErro('');
    escolherProvedor('deepseek');
    const campo = document.getElementById('bv-chave');
    if (campo) {
        campo.value = '';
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
        mostrarErro('Cole a chave de API no campo acima.');
        return;
    }
    _ligado = true;
    const botao = document.getElementById('bv-ativar');
    if (botao) {
        botao.disabled = true;
        botao.textContent = 'A ativar\u2026';
    }
    mostrarErro('');
    const ok = await ativarChaveDoBoasVindas(_provedor, valor);
    _ligado = false;
    if (botao) {
        botao.disabled = false;
        botao.textContent = 'Ativar e come\u00e7ar';
    }
    if (!ok) {
        mostrarErro('Chave inv\u00e1lida. Confira a chave e tente de novo.');
        return;
    }
    const seguir = _aoAtivar;
    _aoAtivar = null;
    fecharBoasVindas();
    if (typeof seguir === 'function') seguir();
}

(function ligar() {
    const caixa = modal();
    if (!caixa) return;
    const fechar = document.getElementById('bv-fechar');
    if (fechar) fechar.addEventListener('click', fecharBoasVindas);
    const ativarBotao = document.getElementById('bv-ativar');
    if (ativarBotao) ativarBotao.addEventListener('click', ativar);
    const campo = document.getElementById('bv-chave');
    if (campo) {
        campo.addEventListener('keydown', (evento) => {
            if (evento.key === 'Enter') {
                evento.preventDefault();
                ativar();
            }
        });
        campo.addEventListener('input', () => mostrarErro(''));
    }
    caixa.querySelectorAll('[data-bv-provedor]').forEach((botao) => {
        botao.addEventListener('click', () => {
            mostrarErro('');
            escolherProvedor(botao.dataset.bvProvedor);
            if (campo) campo.focus();
        });
    });
    caixa.addEventListener('click', (evento) => {
        if (evento.target === caixa) fecharBoasVindas();
    });
    document.addEventListener('keydown', (evento) => {
        if (evento.key === 'Escape' && caixa.classList.contains('aberto')) fecharBoasVindas();
    });
})();
