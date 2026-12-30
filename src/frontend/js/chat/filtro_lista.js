import { SVG_OLHO, SVG_OLHO_RISCADO } from './icones.js';

export function abaAtiva(atributo, padrao) {
    const ativa = document.querySelector('[' + atributo + '].active, [' + atributo + '].ativa');
    return ativa ? ativa.getAttribute(atributo) : padrao;
}

export function criarFiltro({ chave, idBotao, idLista, seletorItem, classeOculta, tituloLigado, tituloDesligado }) {
    let ligado = ler();

    function ler() {
        try {
            return localStorage.getItem(chave) === '1';
        } catch (e) {
            return false;
        }
    }

    function gravar(valor) {
        try {
            localStorage.setItem(chave, valor ? '1' : '0');
        } catch (e) {
            return;
        }
    }

    function pintar() {
        const botao = document.getElementById(idBotao);
        if (!botao) return;
        botao.classList.toggle('aceso', ligado);
        botao.setAttribute('aria-pressed', ligado ? 'true' : 'false');
        botao.title = ligado ? tituloLigado : tituloDesligado;
        botao.innerHTML = ligado ? SVG_OLHO_RISCADO : SVG_OLHO;
    }

    function aplicar() {
        const lista = document.getElementById(idLista);
        if (!lista) return;
        lista.querySelectorAll(seletorItem).forEach((item) => {
            item.classList.toggle('filtrada', ligado && item.classList.contains(classeOculta));
        });
    }

    function alternar() {
        ligado = !ligado;
        gravar(ligado);
        pintar();
        aplicar();
    }

    return {
        alternar,
        pintar,
        aplicar,
        estaLigado: () => ligado,
    };
}
