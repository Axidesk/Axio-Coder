export const SVG_OLHO = '<svg xmlns="http://www.w3.org/2000/svg" class="h-3.5 w-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/><circle cx="12" cy="12" r="3"/></svg>';

export const SVG_OLHO_RISCADO = '<svg xmlns="http://www.w3.org/2000/svg" class="h-3.5 w-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94"/><path d="M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19"/><path d="M14.12 14.12a3 3 0 1 1-4.24-4.24"/><line x1="1" y1="1" x2="23" y2="23"/></svg>';

export const SVG_CADEADO = '<svg xmlns="http://www.w3.org/2000/svg" class="h-3.5 w-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect width="18" height="11" x="3" y="11" rx="2" ry="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/></svg>';

export const SVG_CADEADO_ABERTO = '<svg xmlns="http://www.w3.org/2000/svg" class="h-3.5 w-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect width="18" height="11" x="3" y="11" rx="2" ry="2"/><path d="M7 11V7a5 5 0 0 1 9.9-1"/></svg>';

function icone(caminhos, classe) {
    return '<svg xmlns="http://www.w3.org/2000/svg" class="' + classe + '" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">' + caminhos + '</svg>';
}

const CAMINHOS_DO_PONTO = '<path d="M17 3a2 2 0 0 1 2 2v15a1 1 0 0 1-1.496.868l-4.512-2.578a2 2 0 0 0-1.984 0l-4.512 2.578A1 1 0 0 1 5 20V5a2 2 0 0 1 2-2z"/>';
const CAMINHOS_DO_AVIAO = '<path d="m22 2-7 20-4-9-9-4Z"/><path d="M22 2 11 13"/>';
const CAMINHOS_DO_RESTAURO = '<path d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15"/>';

export function svgDoPonto(classe) {
    return icone(CAMINHOS_DO_PONTO, classe);
}

export function svgDoAviao(classe) {
    return icone(CAMINHOS_DO_AVIAO, classe);
}

export function svgDoRestauro(classe) {
    return icone(CAMINHOS_DO_RESTAURO, classe);
}

const CAMINHOS_DA_ENERGIA = '<path d="M12 3v9"/><path d="M18.36 7.64a9 9 0 1 1-12.73 0"/>';
const CAMINHOS_DO_LAPIS = '<path d="M17 3a2.85 2.83 0 1 1 4 4L7.5 20.5 2 22l1.5-5.5Z"/><path d="m15 5 4 4"/>';
const CAMINHOS_DA_LIXEIRA = '<path d="M3 6h18"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6"/><path d="M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/><line x1="10" y1="11" x2="10" y2="17"/><line x1="14" y1="11" x2="14" y2="17"/>';
const CAMINHOS_DO_SALVAR = '<path d="M19 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11l5 5v11a2 2 0 0 1-2 2Z"/><polyline points="17 21 17 13 7 13 7 21"/><polyline points="7 3 7 8 15 8"/>';
const CAMINHOS_DO_MAIS = '<path d="M12 5v14"/><path d="M5 12h14"/>';
const CAMINHOS_DA_ENGRENAGEM = '<path d="M12.22 2h-.44a2 2 0 0 0-2 2v.18a2 2 0 0 1-1 1.73l-.43.25a2 2 0 0 1-2 0l-.15-.08a2 2 0 0 0-2.73.73l-.22.38a2 2 0 0 0 .73 2.73l.15.1a2 2 0 0 1 1 1.72v.51a2 2 0 0 1-1 1.74l-.15.09a2 2 0 0 0-.73 2.73l.22.38a2 2 0 0 0 2.73.73l.15-.08a2 2 0 0 1 2 0l.43.25a2 2 0 0 1 1 1.73V20a2 2 0 0 0 2 2h.44a2 2 0 0 0 2-2v-.18a2 2 0 0 1 1-1.73l.43-.25a2 2 0 0 1 2 0l.15.08a2 2 0 0 0 2.73-.73l.22-.39a2 2 0 0 0-.73-2.73l-.15-.08a2 2 0 0 1-1-1.74v-.5a2 2 0 0 1 1-1.74l.15-.09a2 2 0 0 0 .73-2.73l-.22-.38a2 2 0 0 0-2.73-.73l-.15.08a2 2 0 0 1-2 0l-.43-.25a2 2 0 0 1-1-1.73V4a2 2 0 0 0-2-2z"/><circle cx="12" cy="12" r="3"/>';
const CAMINHOS_DO_TESTE = '<path d="M7 4.5 19 12 7 19.5Z"/>';

export function svgDoLapis(classe) {
    return icone(CAMINHOS_DO_LAPIS, classe || 'h-3.5 w-3.5');
}

export function svgDaLixeira(classe) {
    return icone(CAMINHOS_DA_LIXEIRA, classe || 'h-3.5 w-3.5');
}

export function svgDoSalvar(classe) {
    return icone(CAMINHOS_DO_SALVAR, classe || 'h-3.5 w-3.5');
}

export function svgDaEnergia(classe) {
    return icone(CAMINHOS_DA_ENERGIA, classe || 'h-3.5 w-3.5');
}

export function svgDoMais(classe) {
    return icone(CAMINHOS_DO_MAIS, classe || 'h-3.5 w-3.5');
}

export function svgDaEngrenagem(classe) {
    return icone(CAMINHOS_DA_ENGRENAGEM, classe || 'h-3.5 w-3.5');
}

export function svgDoTeste(classe) {
    return icone(CAMINHOS_DO_TESTE, classe || 'h-3.5 w-3.5');
}
