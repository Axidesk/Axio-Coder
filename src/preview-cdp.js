const http = require('http');
const crypto = require('crypto');
const fs = require('fs');

const ROTA = '/preview';
const TETO_CORPO_BYTES = 2 * 1024 * 1024;
const TETO_CONSOLA = 400;
const TETO_REDE = 200;
const TETO_PEDIDOS = 500;
const TEMPO_COMANDO_MS = 8000;
const TEMPO_COMANDO_MAX_MS = 45000;
const TEMPO_CAPTURA_ESCONDIDA_MS = 3000;
const LARGURA_MAXIMA_PX = 4000;
const ALTURA_MAXIMA_PX = 6000;
const ESPERA_MAXIMA_AVALIAR_MS = 10000;
const TETO_TEXTO_ENTRADA = 2000;
const PAUSA_CURSOR_MS = 150;
const ESPERA_VISTA_MS = 450;
const ESPERA_RECARGA_MS = 6000;
const ESPERA_EFEITO_MS = 220;
const ESPERA_REPETICAO_MS = 900;
const PASSO_DO_ARRASTO_PX = 24;
const FATIAS_MAXIMAS_DO_ARRASTO = 60;
const PASSOS_MAXIMOS_DO_ARRASTO = 400;
const NOTCHES_PADRAO_DA_RODA = -240;
const TETO_EFEITO = 6;
const MARCA_DA_INSPECAO = '__axio_inspecionar__:';
const TOKEN = crypto.randomBytes(24).toString('hex');
const VIGIA_DO_RAF_MS = 100;
const SCRIPT_RAF_ESCONDIDA = `(() => {
  if (window.__axioRafWatch) return;
  window.__axioRafWatch = true;
  const rAF = window.requestAnimationFrame.bind(window);
  const cAF = window.cancelAnimationFrame.bind(window);
  let seq = 1;
  const pendentes = new Map();
  window.requestAnimationFrame = (cb) => {
    const id = seq++;
    const reg = { feito: false, raf: 0, vigia: 0 };
    pendentes.set(id, reg);
    reg.raf = rAF((quando) => {
      if (reg.feito) return;
      reg.feito = true;
      pendentes.delete(id);
      clearTimeout(reg.vigia);
      cb(quando);
    });
    reg.vigia = setTimeout(() => {
      if (reg.feito) return;
      reg.feito = true;
      pendentes.delete(id);
      try { cAF(reg.raf); } catch (e) {}
      cb(performance.now());
    }, ${VIGIA_DO_RAF_MS});
    return id;
  };
  window.cancelAnimationFrame = (id) => {
    const reg = pendentes.get(id);
    if (!reg) { try { cAF(id); } catch (e) {} return; }
    reg.feito = true;
    pendentes.delete(id);
    clearTimeout(reg.vigia);
    try { cAF(reg.raf); } catch (e) {}
  };
})();`;

let servidor = null;
let porta = 0;
let obterPreview = () => null;
let obterJanela = () => null;
let donoDoRegisto = 0;
let acoesDeFora = {};
let revelarParaCaptura = null;
let esconderDepoisDaCaptura = null;
let aoUsar = null;
let aoInspecionar = null;
let inspecaoLigada = false;
let consola = [];
let consolaDescartada = 0;
let rede = [];
let redeDescartada = 0;
let geracaoRegistos = 0;
let ultimaNavegacao = 0;
const pedidos = new Map();
const vigiados = new WeakSet();
const escolhedores = new Map();

const SEM_PAGINA = new Set(['estado', 'consola', 'rede', 'carregar', 'mostrar', 'agentes']);
const SEM_AVISO_DE_USO = new Set(['agentes']);
const SO_PREVIEW = new Set(['carregar', 'mostrar']);
const ACOES_QUE_AGEM = new Set(['carregar', 'mostrar', 'clicar', 'escrever', 'teclar', 'arrastar', 'roda', 'recarregar', 'ficheiro']);
const ACOES_QUE_MEDEM_A_PAGINA = new Set(['avaliar', 'estilo', 'elemento', 'mapa', 'print', 'canvas', 'quadros', 'clicar', 'escrever', 'teclar', 'arrastar', 'roda']);

const TECLAS = {
  Enter: { key: 'Enter', code: 'Enter', vk: 13, texto: '\r' },
  Tab: { key: 'Tab', code: 'Tab', vk: 9 },
  Escape: { key: 'Escape', code: 'Escape', vk: 27 },
  Backspace: { key: 'Backspace', code: 'Backspace', vk: 8 },
  Delete: { key: 'Delete', code: 'Delete', vk: 46 },
  Space: { key: ' ', code: 'Space', vk: 32, texto: ' ' },
  Home: { key: 'Home', code: 'Home', vk: 36 },
  End: { key: 'End', code: 'End', vk: 35 },
  PageUp: { key: 'PageUp', code: 'PageUp', vk: 33 },
  PageDown: { key: 'PageDown', code: 'PageDown', vk: 34 },
  ArrowUp: { key: 'ArrowUp', code: 'ArrowUp', vk: 38 },
  ArrowDown: { key: 'ArrowDown', code: 'ArrowDown', vk: 40 },
  ArrowLeft: { key: 'ArrowLeft', code: 'ArrowLeft', vk: 37 },
  ArrowRight: { key: 'ArrowRight', code: 'ArrowRight', vk: 39 }
};

const SNIPPET_ALVOS = `(function (parametros) {
  var seletor = parametros.seletor || '';
  var texto = parametros.texto || '';
  var limite = parametros.limite || 20;

  function atributo(el, nome) {
    try { return el.getAttribute ? (el.getAttribute(nome) || '') : ''; } catch (e) { return ''; }
  }

  function limpo(t) {
    return String(t == null ? '' : t).replace(/\\s+/g, ' ').trim();
  }

  function semAcento(t) {
    var s = String(t == null ? '' : t).toLowerCase();
    try { s = s.normalize('NFD'); } catch (e) {}
    var saida = '';
    for (var i = 0; i < s.length; i++) {
      var c = s.charCodeAt(i);
      if (c >= 768 && c <= 879) continue;
      saida += s.charAt(i);
    }
    return saida;
  }

  function partesDoRotulo(el) {
    var fontes = [el.textContent, el.value, atributo(el, 'aria-label'), atributo(el, 'placeholder'), atributo(el, 'title'), atributo(el, 'alt'), atributo(el, 'name')];
    var juntas = [];
    for (var i = 0; i < fontes.length; i++) {
      var p = limpo(fontes[i]);
      if (p) juntas.push(p);
    }
    return juntas;
  }

  function rotulo(el) {
    var juntas = partesDoRotulo(el);
    for (var i = 0; i < juntas.length; i++) juntas[i] = juntas[i].toLowerCase();
    return juntas.join(' | ');
  }

  function caminhoDe(el) {
    var partes = [];
    var atual = el;
    while (atual && atual.nodeType === 1 && partes.length < 6) {
      var nome = atual.tagName.toLowerCase();
      if (atual.id) { partes.unshift('#' + atual.id); break; }
      var pai = atual.parentNode;
      if (pai && pai.children) {
        var iguais = [];
        for (var i = 0; i < pai.children.length; i++) {
          if (pai.children[i].tagName === atual.tagName) iguais.push(pai.children[i]);
        }
        if (iguais.length > 1) nome += ':nth-of-type(' + (iguais.indexOf(atual) + 1) + ')';
      }
      partes.unshift(nome);
      atual = atual.parentNode;
    }
    return partes.join(' > ');
  }

  function tapa(el, cx, cy) {
    if (cx < 0 || cy < 0 || cx >= window.innerWidth || cy >= window.innerHeight) {
      return { fora_da_janela: true };
    }
    var topo = null;
    try { topo = document.elementFromPoint(cx, cy); } catch (e) { topo = null; }
    if (!topo || topo === el || el.contains(topo)) return null;
    if (topo === document.body || topo === document.documentElement) return null;
    return {
      seletor: caminhoDe(topo),
      etiqueta: topo.tagName.toLowerCase(),
      id: topo.id || '',
      classes: limpo(typeof topo.className === 'string' ? topo.className : '')
    };
  }

  function resumo(el) {
    var r = el.getBoundingClientRect();
    var estilo = window.getComputedStyle(el);
    var largura = Math.round(r.width);
    var altura = Math.round(r.height);
    var pintado = largura > 0 && altura > 0 && estilo.visibility !== 'hidden' && estilo.display !== 'none' && Number(estilo.opacity) !== 0;
    return {
      seletor: caminhoDe(el),
      etiqueta: el.tagName.toLowerCase(),
      id: el.id || '',
      classes: limpo(typeof el.className === 'string' ? el.className : ''),
      rotulo: rotulo(el).slice(0, 200),
      caixa: { x: Math.round(r.left), y: Math.round(r.top), largura: largura, altura: altura },
      centro: { x: Math.round(r.left + r.width / 2), y: Math.round(r.top + r.height / 2) },
      dentro_da_janela: r.bottom > 0 && r.right > 0 && r.top < window.innerHeight && r.left < window.innerWidth,
      pintado: pintado,
      tapado_por: pintado ? tapa(el, Math.round(r.left + r.width / 2), Math.round(r.top + r.height / 2)) : null
    };
  }

  function porSeletor(lista) {
    var saida = [];
    for (var i = 0; i < lista.length && i < limite; i++) saida.push(resumo(lista[i]));
    return saida;
  }

  var INTERACTIVOS = 'a[href], button, input, textarea, select, [role="button"], [role="link"], [role="tab"], [role="menuitem"], [role="checkbox"], [role="radio"], [role="option"], [role="textbox"], [role="searchbox"], [role="combobox"], [contenteditable]:not([contenteditable="false"]), [onclick], [tabindex]:not([tabindex="-1"])';
  var ANCORAS_POR_VARREDURA = 4000;

  function rotuloCurto(el) {
    var partes = partesDoRotulo(el);
    return partes.length ? partes[0].slice(0, 60) : '';
  }

  function seletorPorDado(el) {
    var atributos = el.attributes || [];
    for (var i = 0; i < atributos.length; i++) {
      var nome = atributos[i].name || '';
      if (nome.slice(0, 5) !== 'data-') continue;
      var valor = atributos[i].value || '';
      if (!valor || valor.length > 80) continue;
      var tentativa = '[' + nome + '="' + valor + '"]';
      var quantos = 0;
      try { quantos = document.querySelectorAll(tentativa).length; } catch (e) { continue; }
      if (quantos === 1) return tentativa;
      if (quantos > 1) {
        var comTag = el.tagName.toLowerCase() + tentativa;
        try { if (document.querySelectorAll(comTag).length === 1) return comTag; } catch (e) {}
      }
    }
    return '';
  }

  function candidatosPorCursor() {
    var todos = [];
    try { todos = document.querySelectorAll('*'); } catch (e) { return []; }
    var cache = new Map();
    var cursorDe = function (no) {
      if (!no) return '';
      if (cache.has(no)) return cache.get(no);
      var c = '';
      try { c = window.getComputedStyle(no).cursor || ''; } catch (e) { c = ''; }
      cache.set(no, c);
      return c;
    };
    var saida = [];
    var fim = Math.min(todos.length, ANCORAS_POR_VARREDURA);
    for (var i = 0; i < fim; i++) {
      var no = todos[i];
      if (cursorDe(no) !== 'pointer') continue;
      if (cursorDe(no.parentElement) === 'pointer') continue;
      saida.push(no);
    }
    return saida;
  }

  function juntarCandidatos(primeiros, segundos) {
    var saida = [];
    var vistos = new Set();
    var juntar = function (lista) {
      for (var i = 0; i < lista.length; i++) {
        if (vistos.has(lista[i])) continue;
        vistos.add(lista[i]);
        saida.push(lista[i]);
      }
    };
    juntar(primeiros);
    juntar(segundos);
    return saida;
  }

  function mapaDaPagina() {
    var lista = [];
    try { lista = document.querySelectorAll(INTERACTIVOS); } catch (e) { lista = []; }
    lista = juntarCandidatos(lista, candidatosPorCursor());
    var achados = [];
    var semRotulo = 0;
    var fora = 0;
    var tapados = 0;
    for (var i = 0; i < lista.length; i++) {
      var el = lista[i];
      var rot = rotuloCurto(el);
      if (!rot) { semRotulo++; continue; }
      var r = el.getBoundingClientRect();
      var estilo = window.getComputedStyle(el);
      var pintado = r.width > 0 && r.height > 0 && estilo.visibility !== 'hidden' && estilo.display !== 'none' && Number(estilo.opacity) !== 0;
      var dentro = r.bottom > 0 && r.right > 0 && r.top < window.innerHeight && r.left < window.innerWidth;
      if (!pintado || !dentro) { fora++; continue; }
      var cx = Math.round(r.left + r.width / 2);
      var cy = Math.round(r.top + r.height / 2);
      if (tapa(el, cx, cy)) { tapados++; continue; }
      achados.push({
        seletor: seletorPorDado(el) || caminhoDe(el),
        id: el.id || '',
        etiqueta: el.tagName.toLowerCase(),
        rotulo: rot,
        centro: { x: cx, y: cy },
        caixa: { x: Math.round(r.left), y: Math.round(r.top), largura: Math.round(r.width), altura: Math.round(r.height) }
      });
    }
    achados.sort(function (a, b) {
      if (a.centro.y !== b.centro.y) return a.centro.y - b.centro.y;
      return a.centro.x - b.centro.x;
    });
    return {
      itens: achados.slice(0, limite),
      total: achados.length,
      candidatos: lista.length,
      sem_rotulo: semRotulo,
      fora: fora,
      tapados: tapados
    };
  }

  function camposDaPagina() {
    var lista = [];
    try { lista = document.querySelectorAll('input, select, textarea'); } catch (e) { lista = []; }
    var saida = [];
    var vaziosObrigatorios = [];
    for (var i = 0; i < lista.length; i++) {
      var el = lista[i];
      var tag = el.tagName.toLowerCase();
      var tipo = tag === 'input' ? String(el.type || 'text').toLowerCase() : tag;
      if (tipo === 'hidden' || tipo === 'submit' || tipo === 'button' || tipo === 'image' || tipo === 'reset' || tipo === 'file') continue;
      var r = el.getBoundingClientRect();
      var estilo = null;
      try { estilo = window.getComputedStyle(el); } catch (e) { estilo = null; }
      var visivel = !!estilo && estilo.display !== 'none' && estilo.visibility !== 'hidden'
        && Number(estilo.opacity) !== 0 && r.width > 0 && r.height > 0;
      var obrigatorio = !!(el.required || el.getAttribute('aria-required') === 'true');
      var valor = '';
      var vazio = false;
      if (tipo === 'checkbox' || tipo === 'radio') {
        valor = el.checked ? 'marcado' : 'desmarcado';
      } else if (tag === 'select') {
        var opt = el.options && el.selectedIndex >= 0 ? el.options[el.selectedIndex] : null;
        valor = opt ? String(opt.text || opt.value || '').slice(0, 40) : '';
        if (!valor || String(opt.value || '').length === 0) { valor = ''; vazio = true; }
      } else {
        valor = String(el.value || '').slice(0, 40);
        vazio = valor.length === 0;
      }
      var bloqueia = obrigatorio && vazio && visivel && !el.disabled;
      var nome = el.name || el.id || '';
      if (bloqueia) vaziosObrigatorios.push(nome || caminhoDe(el));
      saida.push({
        seletor: el.id ? ('#' + el.id) : (el.name ? (tag + '[name="' + el.name + '"]') : caminhoDe(el)),
        nome: nome,
        tipo: tipo,
        valor: valor,
        vazio: vazio,
        obrigatorio: obrigatorio,
        bloqueia: bloqueia,
        desabilitado: !!el.disabled,
        visivel: visivel,
        na_janela: r.bottom > 0 && r.right > 0 && r.top < window.innerHeight && r.left < window.innerWidth,
        rotulo: rotuloCurto(el)
      });
    }
    return { itens: saida, total: saida.length, vazios_obrigatorios: vaziosObrigatorios };
  }

  function diagnosticoDaPagina() {
    var corpo = document.body;
    var estilo = null;
    try { estilo = corpo ? window.getComputedStyle(corpo) : null; } catch (e) { estilo = null; }
    var escondido = !!estilo && (estilo.display === 'none' || estilo.visibility === 'hidden');
    var nos = 0;
    try { nos = document.querySelectorAll('*').length; } catch (e) { nos = 0; }
    return { pronto: document.readyState, nos: nos, corpo_escondido: escondido };
  }

  var elementos = [];
  var total = 0;
  var erro = '';
  if (seletor) {
    var lista = null;
    try { lista = document.querySelectorAll(seletor); } catch (e) { erro = 'seletor invalido: ' + seletor; }
    if (lista) { elementos = porSeletor(lista); total = lista.length; }
  } else if (texto) {
    var alvo = semAcento(texto);
    var todos = document.querySelectorAll('body *');
    var fundos = [];
    var rasos = [];
    for (var j = 0; j < todos.length; j++) {
      var el = todos[j];
      var rot = rotulo(el);
      if (!rot || semAcento(rot).indexOf(alvo) === -1) continue;
      var filhoCasa = false;
      for (var k = 0; k < el.children.length; k++) {
        var rotFilho = rotulo(el.children[k]);
        if (rotFilho && semAcento(rotFilho).indexOf(alvo) !== -1) { filhoCasa = true; break; }
      }
      if (filhoCasa) continue;
      fundos.push(el);
      if (fundos.length >= limite) break;
    }
    if (!fundos.length) {
      for (var m = 0; m < todos.length; m++) {
        var rot2 = rotulo(todos[m]);
        if (rot2 && semAcento(rot2).indexOf(alvo) !== -1) rasos.push(todos[m]);
      }
      rasos.sort(function (a, b) { return limpo(a.textContent).length - limpo(b.textContent).length; });
      fundos = rasos.slice(0, limite);
    }
    elementos = [];
    for (var n = 0; n < fundos.length; n++) elementos.push(resumo(fundos[n]));
    total = elementos.length;
  } else {
    erro = parametros.mapa ? '' : 'Sem seletor e sem texto para procurar.';
  }

  var resposta = {
    pagina: {
      url: location.href,
      titulo: document.title,
      rolagem: { x: Math.round(window.scrollX), y: Math.round(window.scrollY) },
      janela: { largura: window.innerWidth, altura: window.innerHeight }
    },
    elementos: elementos,
    total: total,
    erro: erro
  };

  if (parametros.mapa) {
    var indice = mapaDaPagina();
    resposta.elementos = indice.itens;
    resposta.total = indice.total;
    resposta.resumo = {
      candidatos: indice.candidatos,
      sem_rotulo: indice.sem_rotulo,
      fora: indice.fora,
      tapados: indice.tapados
    };
    var campos = camposDaPagina();
    resposta.campos = {
      total: campos.total,
      vazios_obrigatorios: campos.vazios_obrigatorios,
      itens: campos.itens.slice(0, Math.max(limite, 80))
    };
    resposta.diagnostico = diagnosticoDaPagina();
  }

  return resposta;
})`;

const SNIPPET_CAMPO_FOCADO = `(function () {
  function aceita(el) {
    if (!el) return false;
    var tag = (el.tagName || '').toLowerCase();
    if (tag === 'input') {
      var tipo = (el.type || 'text').toLowerCase();
      return ['text', 'email', 'password', 'search', 'tel', 'url', 'number', ''].indexOf(tipo) >= 0;
    }
    if (tag === 'textarea') return true;
    if (el.isContentEditable) return true;
    return false;
  }
  var el = document.activeElement;
  while (el && el.shadowRoot && el.shadowRoot.activeElement) el = el.shadowRoot.activeElement;
  if (!aceita(el)) {
    return {
      ok: false,
      erro: 'Nenhum campo de texto esta em foco (o foco esta em ' + (el ? (el.tagName || '?') : 'nada') + ').'
    };
  }
  return { ok: true, tag: el.tagName, id: el.id || '', nome: el.name || '' };
})()`;

const SNIPPET_FOCAR = `(function (parametros) {
  var el = null;
  try { el = document.querySelector(parametros.seletor); } catch (e) { return { ok: false, erro: 'seletor invalido: ' + parametros.seletor }; }
  if (!el) return { ok: false, erro: 'Nenhum elemento encontrado para ' + parametros.seletor };
  var tag = el.tagName;
  var campo = tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT';
  var superficie = document.activeElement === el || campo || el.isContentEditable === true || !!el.editContext;
  var caixa = el.getBoundingClientRect();
  if (!superficie && (caixa.width <= 0 || caixa.height <= 0)) {
    return { ok: false, erro: 'O elemento ' + parametros.seletor + ' nao esta renderizavel (' + Math.round(caixa.width) + 'x' + Math.round(caixa.height) + ') e nao e um campo de entrada: escrever agora nao teria destino. Aponte a um campo visivel.' };
  }
  el.focus();
  var selecionou = false;
  if (parametros.limpar) {
    if (el.tagName === 'INPUT' || el.tagName === 'TEXTAREA') {
      if (typeof el.select === 'function') { el.select(); selecionou = true; }
    } else if (el.isContentEditable) {
      var faixa = document.createRange();
      faixa.selectNodeContents(el);
      var selecao = window.getSelection();
      selecao.removeAllRanges();
      selecao.addRange(faixa);
      selecionou = true;
    }
  }
  caixa = el.getBoundingClientRect();
  return {
    ok: true,
    focado: document.activeElement === el,
    selecionou: selecionou,
    etiqueta: el.tagName.toLowerCase(),
    centro: { x: caixa.left + caixa.width / 2, y: caixa.top + caixa.height / 2 }
  };
})`;

const SNIPPET_CONFERIR_ESCRITA = `(function (parametros) {
  var el = null;
  try { el = document.querySelector(parametros.seletor); } catch (e) { return { ok: false, erro: 'seletor invalido' }; }
  if (!el) return { ok: false, erro: 'o elemento desapareceu depois da escrita' };
  var texto = String(parametros.texto == null ? '' : parametros.texto);
  var rico = el.isContentEditable === true;
  var valor = rico ? (el.textContent || '') : (el.value == null ? '' : String(el.value));
  var entregue = texto === '' || valor.indexOf(texto) >= 0;
  if (entregue || rico || el.value == null || valor !== '') {
    return { ok: true, entregue: entregue, via: 'teclado', valor: valor.slice(0, 120) };
  }
  var prototipo = el.tagName === 'TEXTAREA' ? window.HTMLTextAreaElement.prototype : window.HTMLInputElement.prototype;
  var definir = Object.getOwnPropertyDescriptor(prototipo, 'value').set;
  definir.call(el, texto);
  el.dispatchEvent(new Event('input', { bubbles: true }));
  el.dispatchEvent(new Event('change', { bubbles: true }));
  var depois = el.value == null ? '' : String(el.value);
  return { ok: true, entregue: depois.indexOf(texto) >= 0, via: 'valor-do-campo', valor: depois.slice(0, 120) };
})`;

const SNIPPET_CURSOR = `(function (p) {
  var ID = '__axio_cursor';
  var el = document.getElementById(ID);
  if (!el) {
    el = document.createElement('div');
    el.id = ID;
    (document.body || document.documentElement).appendChild(el);
  }
  var s = el.style;
  s.position = 'fixed';
  s.left = p.x + 'px';
  s.top = p.y + 'px';
  s.width = '14px';
  s.height = '14px';
  s.margin = '-7px 0 0 -7px';
  s.borderRadius = '50%';
  s.pointerEvents = 'none';
  s.zIndex = '2147483647';
  s.background = 'rgba(144,160,21,.5)';
  s.boxShadow = '0 0 0 2px rgba(144,160,21,.95), 0 0 14px 5px rgba(144,160,21,.45)';
  s.transition = 'opacity .12s linear, transform .12s ease-out';
  s.opacity = String(p.opacidade);
  s.transform = p.escala === 1 ? 'none' : 'scale(' + p.escala + ')';
  return true;
})`;

const SNIPPET_ASSINATURA = `(function (p) {
  function retrato(el) {
    var classe = el.getAttribute ? el.getAttribute('class') : '';
    var caixa = el.getBoundingClientRect();
    var escondido = '';
    try {
      var cs = getComputedStyle(el);
      escondido = cs.display + '/' + cs.visibility + '/' + cs.height;
    } catch (e) {}
    var valor = null;
    if ('value' in el) {
      valor = String(el.value == null ? '' : el.value).length;
    } else if (el.getAttribute && el.getAttribute('aria-expanded') != null) {
      valor = el.getAttribute('aria-expanded');
    }
    return {
      classe: String(classe == null ? '' : classe).trim(),
      oculto: (el.hasAttribute && (el.hasAttribute('hidden') || el.getAttribute('aria-hidden') === 'true')) || false,
      aberto: el.getAttribute ? el.getAttribute('aria-expanded') : null,
      escondido: escondido,
      tamanho: Math.round(caixa.width) + 'x' + Math.round(caixa.height),
      valor: valor
    };
  }
  var alvo = null;
  var existe = false;
  var meu = null;
  if (p.seletor) {
    try { alvo = document.querySelector(p.seletor); } catch (e) { alvo = null; }
    existe = !!alvo;
    if (alvo) meu = retrato(alvo);
  }
  var irmaos = [];
  if (alvo && alvo.parentElement) {
    var filhos = alvo.parentElement.children;
    for (var i = 0; i < filhos.length && i < 8; i++) {
      if (filhos[i] !== alvo) irmaos.push(retrato(filhos[i]));
    }
  }
  var doc = document.documentElement;
  var corpo = document.body || doc;
  var folhas = document.styleSheets ? document.styleSheets.length : 0;
  var regras = 0;
  try {
    for (var s = 0; s < document.styleSheets.length; s++) {
      regras += document.styleSheets[s].cssRules ? document.styleSheets[s].cssRules.length : 0;
    }
  } catch (e) {}
  var todos = document.getElementsByTagName('*');
  var semCaixa = 0;
  for (var j = 0; j < todos.length; j++) {
    if (todos[j].getClientRects().length === 0) semCaixa++;
  }
  return {
    url: String(location.href),
    titulo: String(document.title || ''),
    total: todos.length,
    sem_caixa: semCaixa,
    altura: Math.round(Math.max(doc.scrollHeight, corpo.scrollHeight)),
    folhas: folhas,
    regras: regras,
    alvo: p.seletor ? {
      existe: existe,
      classes: meu ? meu.classe : '',
      tamanho: meu ? meu.tamanho : '',
      valor: meu ? meu.valor : null,
      detalhe: meu
    } : null,
    irmaos: irmaos
  };
})`;

const SNIPPET_VIGIA_TEXTOS_INICIAR = `(function () {
  try {
    if (window.__axioTextosVigia) window.__axioTextosVigia.disconnect();
    window.__axioTextosNovos = [];
    var seletor = '[role="tooltip"], [role="alert"], [role="status"]';
    function guardar(no) {
      if (!no || no.nodeType !== 1) return;
      var alvo = null;
      try {
        alvo = (no.matches && no.matches(seletor)) ? no : (no.querySelector ? no.querySelector(seletor) : null);
      } catch (e) { alvo = null; }
      if (!alvo) return;
      var texto = String(alvo.innerText || alvo.textContent || '').trim().replace(/\\s+/g, ' ');
      if (!texto || texto.length > 300) return;
      var lista = window.__axioTextosNovos;
      if (lista.indexOf(texto) === -1 && lista.length < 12) lista.push(texto);
    }
    window.__axioTextosVigia = new MutationObserver(function (mutacoes) {
      for (var i = 0; i < mutacoes.length; i++) {
        var adicionados = mutacoes[i].addedNodes || [];
        for (var j = 0; j < adicionados.length; j++) guardar(adicionados[j]);
      }
    });
    window.__axioTextosVigia.observe(document.body, { childList: true, subtree: true });
    return true;
  } catch (e) { return false; }
})()`;

const SNIPPET_VIGIA_TEXTOS_LER = `(function () {
  try { if (window.__axioTextosVigia) window.__axioTextosVigia.disconnect(); } catch (e) {}
  window.__axioTextosVigia = null;
  var lista = window.__axioTextosNovos || [];
  window.__axioTextosNovos = [];
  return lista.slice(0, 6);
})()`;

const SNIPPET_ENQUADRA = `(function (p) {
  var alvo = null;
  var erro = '';
  if (p.seletor) {
    try { alvo = document.querySelector(p.seletor); } catch (e) { erro = String((e && e.message) || e); }
    if (!alvo && !erro) erro = 'Nenhum elemento encontrado para ' + p.seletor;
    if (alvo) {
      try { alvo.scrollIntoView({ block: 'center', inline: 'center', behavior: 'instant' }); } catch (e) {}
    }
  }
  var doc = document.documentElement;
  var corpo = document.body || doc;
  var pagina = {
    largura: Math.max(doc.scrollWidth, corpo.scrollWidth),
    altura: Math.max(doc.scrollHeight, corpo.scrollHeight),
    vista_largura: window.innerWidth,
    vista_altura: window.innerHeight,
    scroll_x: Math.round(window.scrollX),
    scroll_y: Math.round(window.scrollY)
  };
  var caixa = null;
  if (alvo) {
    var r = alvo.getBoundingClientRect();
    caixa = {
      x: Math.round(r.left),
      y: Math.round(r.top),
      largura: Math.max(1, Math.round(r.width)),
      altura: Math.max(1, Math.round(r.height)),
      documento_x: Math.round(r.left + window.scrollX),
      documento_y: Math.round(r.top + window.scrollY),
      cabe_na_vista: r.top >= -1 && r.bottom <= window.innerHeight + 1 && r.width <= window.innerWidth + 1
    };
  }
  return { ok: !erro, erro: erro, caixa: caixa, pagina: pagina };
})`;

const JS_RESUMO_ESTILO = `
  function _seletorDe(el) {
    if (!el || el.nodeType !== 1) return '';
    if (el.id) return '#' + el.id;
    var classes = String(el.getAttribute('class') == null ? '' : el.getAttribute('class')).trim();
    if (classes) return el.tagName.toLowerCase() + '.' + classes.split(/\\s+/).slice(0, 2).join('.');
    return el.tagName.toLowerCase();
  }

  function _opacidadeEfetiva(el) {
    var total = 1;
    var no = el;
    while (no && no.nodeType === 1) {
      var valor = parseFloat(getComputedStyle(no).opacity);
      if (!isNaN(valor)) total *= valor;
      no = no.parentElement;
    }
    return Math.round(total * 100) / 100;
  }

  function _resumoDeEstilo(el) {
    var cs = getComputedStyle(el);
    var r = el.getBoundingClientRect();
    var display = cs.display;
    var layout = display;
    if (display.indexOf('flex') >= 0) {
      layout = 'flex ' + cs.flexDirection + (cs.flexWrap === 'nowrap' ? '' : ' ' + cs.flexWrap) + ' gap ' + cs.gap;
    } else if (display.indexOf('grid') >= 0) {
      layout = 'grid [' + cs.gridTemplateColumns + '] gap ' + cs.gap;
    }
    var alinhamento = (display.indexOf('flex') >= 0 || display.indexOf('grid') >= 0)
      ? (cs.alignItems + ' / ' + cs.justifyContent) : '';
    var semBorda = cs.borderTopStyle === 'none' || cs.borderTopWidth === '0px';
    return {
      seletor: _seletorDe(el),
      etiqueta: el.tagName.toLowerCase(),
      classes: String(el.getAttribute('class') == null ? '' : el.getAttribute('class')).trim(),
      texto: String(el.textContent == null ? '' : el.textContent).replace(/\\s+/g, ' ').trim().slice(0, 60),
      caixa: { x: Math.round(r.left), y: Math.round(r.top), largura: Math.round(r.width), altura: Math.round(r.height) },
      sem_area: r.width === 0 || r.height === 0,
      layout: layout,
      alinhamento: alinhamento,
      espacamento: { padding: cs.padding, margin: cs.margin, gap: cs.gap },
      arredondamento: cs.borderTopLeftRadius,
      fundo: cs.backgroundColor === 'rgba(0, 0, 0, 0)' ? '' : cs.backgroundColor,
      fundo_imagem: cs.backgroundImage === 'none' ? '' : cs.backgroundImage.slice(0, 80),
      cor: cs.color,
      borda: semBorda ? '' : (cs.borderTopWidth + ' ' + cs.borderTopStyle + ' ' + cs.borderTopColor),
      sombra: cs.boxShadow === 'none' ? '' : cs.boxShadow,
      fonte: cs.fontFamily.split(',')[0].replace(/["']/g, '').trim() + ' ' + cs.fontSize + ' / ' + cs.lineHeight + ' ' + cs.fontWeight,
      transicao: cs.transitionDuration === '0s' ? '' : cs.transition,
      opacidade: cs.opacity,
      opacidade_efetiva: _opacidadeEfetiva(el),
      cursor: cs.cursor
    };
  }
`;

const SNIPPET_ESTILO = `(function (parametros) {
${JS_RESUMO_ESTILO}
  var seletor = parametros.seletor || '';
  var limite = parametros.limite || 40;

  function _ordenar(mapa) {
    var lista = [];
    for (var chave in mapa) {
      if (Object.prototype.hasOwnProperty.call(mapa, chave)) lista.push({ valor: chave, vezes: mapa[chave] });
    }
    lista.sort(function (a, b) { return b.vezes - a.vezes; });
    return lista;
  }

  function _tokens() {
    var todos = document.querySelectorAll('body *');
    var fundos = {};
    var raios = {};
    var fontes = {};
    var grandes = [];
    for (var i = 0; i < todos.length; i++) {
      var el = todos[i];
      var r = el.getBoundingClientRect();
      if (r.width < 4 || r.height < 4) continue;
      var cs = getComputedStyle(el);
      if (cs.backgroundColor !== 'rgba(0, 0, 0, 0)') fundos[cs.backgroundColor] = (fundos[cs.backgroundColor] || 0) + 1;
      if (cs.borderTopLeftRadius !== '0px') raios[cs.borderTopLeftRadius] = (raios[cs.borderTopLeftRadius] || 0) + 1;
      var fonte = cs.fontFamily.split(',')[0].replace(/["']/g, '').trim() + ' ' + cs.fontSize + ' ' + cs.fontWeight;
      fontes[fonte] = (fontes[fonte] || 0) + 1;
      if (r.width * r.height > 900) grandes.push({ area: Math.round(r.width * r.height), el: el });
    }
    grandes.sort(function (a, b) { return b.area - a.area; });
    var principais = [];
    var vistos = {};
    for (var j = 0; j < grandes.length && principais.length < limite; j++) {
      var nome = _seletorDe(grandes[j].el);
      if (vistos[nome]) continue;
      vistos[nome] = true;
      principais.push(_resumoDeEstilo(grandes[j].el));
    }
    return {
      ok: true,
      sem_seletor: true,
      url: String(location.href),
      titulo: String(document.title || ''),
      janela: { largura: window.innerWidth, altura: window.innerHeight },
      total_de_elementos: todos.length,
      cores_de_fundo: _ordenar(fundos).slice(0, 8),
      arredondamentos: _ordenar(raios).slice(0, 6),
      fontes: _ordenar(fontes).slice(0, 8),
      principais: principais
    };
  }

  if (!seletor) return _tokens();
  var alvo = null;
  try { alvo = document.querySelector(seletor); } catch (e) { return { ok: false, erro: 'seletor invalido: ' + seletor }; }
  if (!alvo) return { ok: false, erro: 'Nenhum elemento encontrado para ' + seletor };
  var filhos = [];
  for (var k = 0; k < alvo.children.length && k < 12; k++) filhos.push(_resumoDeEstilo(alvo.children[k]));
  return {
    ok: true,
    sem_seletor: false,
    elemento: _resumoDeEstilo(alvo),
    pai: alvo.parentElement ? _resumoDeEstilo(alvo.parentElement) : null,
    filhos: filhos
  };
})`;

const SNIPPET_CANVAS = `(function (parametros) {
  var seletor = String(parametros.seletor || '');
  var colunas = Math.max(8, Math.min(Number(parametros.grelha) || 48, 160));
  var espera = Math.max(60, Math.min(Number(parametros.espera) || 300, 2000));
  var LADO_MINI = 160;

  function _escolher() {
    if (seletor) {
      try { return document.querySelector(seletor); } catch (e) { return null; }
    }
    var todos = document.querySelectorAll('canvas');
    var melhor = null;
    for (var i = 0; i < todos.length; i++) {
      if (!melhor || todos[i].width * todos[i].height > melhor.width * melhor.height) melhor = todos[i];
    }
    return melhor;
  }

  function _rotulo(el) {
    if (!el) return '';
    var id = el.id ? '#' + el.id : '';
    var classe = String(el.getAttribute('class') || '').trim().split(/\\s+/)[0];
    return el.tagName.toLowerCase() + id + (classe ? '.' + classe : '');
  }

  function _ler() {
    var c2d = null;
    try { c2d = canvas.getContext('2d'); } catch (e) { c2d = null; }
    if (c2d && c2d.getImageData) {
      return { dados: c2d.getImageData(0, 0, canvas.width, canvas.height).data, motor: '2d' };
    }
    var tipos = ['webgl2', 'webgl', 'experimental-webgl'];
    var gl = null;
    for (var i = 0; i < tipos.length && !gl; i++) {
      try { gl = canvas.getContext(tipos[i]); } catch (e) { gl = null; }
    }
    if (!gl || !gl.readPixels) return null;
    var buf = new Uint8Array(canvas.width * canvas.height * 4);
    gl.readPixels(0, 0, canvas.width, canvas.height, gl.RGBA, gl.UNSIGNED_BYTE, buf);
    return { dados: buf, motor: 'webgl' };
  }

  function _esperarFrame() {
    return new Promise(function (resolve) {
      var feito = false;
      function concluir(via) { if (!feito) { feito = true; resolve(via); } }
      try { requestAnimationFrame(function () { concluir('rAF'); }); } catch (e) {}
      setTimeout(function () { concluir('espera'); }, espera);
    });
  }

  var canvas = _escolher();
  if (!canvas) {
    return Promise.resolve({
      ok: false,
      erro: seletor ? 'Nenhum elemento encontrado para ' + seletor : 'A pagina nao tem nenhum canvas.'
    });
  }
  if (String(canvas.tagName || '').toLowerCase() !== 'canvas') {
    return Promise.resolve({ ok: false, erro: _rotulo(canvas) + ' nao e um canvas.' });
  }
  if (!canvas.width || !canvas.height) {
    return Promise.resolve({ ok: false, erro: 'O canvas ' + _rotulo(canvas) + ' tem 0x0 pixeis de desenho.' });
  }

  return _esperarFrame().then(function (via) {
    var leitura = _ler();
    if (!leitura) {
      return { ok: false, erro: 'O canvas ' + _rotulo(canvas) + ' nao tem contexto 2d nem WebGL legivel.' };
    }
    var dados = leitura.dados;
    var w = canvas.width;
    var h = canvas.height;
    var linhas = Math.max(4, Math.round(colunas * h / w));
    var soma = [];
    var somaCor = [];
    var contagem = [];
    for (var i = 0; i < colunas * linhas; i++) { soma.push(0); contagem.push(0); somaCor.push([0, 0, 0, 0]); }
    for (var y = 0; y < h; y++) {
      var linha = Math.min(linhas - 1, Math.floor(y * linhas / h));
      for (var x = 0; x < w; x++) {
        var p = (y * w + x) * 4;
        var r = dados[p], g = dados[p + 1], b = dados[p + 2], a = dados[p + 3];
        var alfa = a / 255;
        var luz = (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255 * alfa;
        var celula = linha * colunas + Math.min(colunas - 1, Math.floor(x * colunas / w));
        soma[celula] += luz;
        contagem[celula] += 1;
        somaCor[celula][0] += r * alfa;
        somaCor[celula][1] += g * alfa;
        somaCor[celula][2] += b * alfa;
        somaCor[celula][3] += a;
      }
    }
    var valores = [];
    var total = 0;
    var maximo = 0;
    var acesas = 0;
    var cor = [0, 0, 0, 0];
    for (var l = 0; l < linhas; l++) {
      var linhaValores = [];
      for (var c = 0; c < colunas; c++) {
        var indice = l * colunas + c;
        var n = contagem[indice] || 1;
        var valor = soma[indice] / n;
        linhaValores.push(Math.round(valor * 1000) / 1000);
        total += valor;
        if (valor > maximo) maximo = valor;
        if (valor > 0.05) acesas += 1;
        cor[0] += somaCor[indice][0] / n;
        cor[1] += somaCor[indice][1] / n;
        cor[2] += somaCor[indice][2] / n;
        cor[3] += somaCor[indice][3] / n;
      }
      valores.push(linhaValores);
    }
    var celulas = colunas * linhas;
    var mini = null;
    try {
      var lado = Math.max(16, Math.min(LADO_MINI, colunas));
      var alturaMini = Math.max(8, Math.round(lado * linhas / colunas));
      var alvoMini = document.createElement('canvas');
      alvoMini.width = lado;
      alvoMini.height = alturaMini;
      var ctx = alvoMini.getContext('2d');
      var imagem = ctx.createImageData(lado, alturaMini);
      for (var lm = 0; lm < alturaMini; lm++) {
        for (var cm = 0; cm < lado; cm++) {
          var origem = valores[Math.min(linhas - 1, Math.floor(lm * linhas / alturaMini))][Math.min(colunas - 1, Math.floor(cm * colunas / lado))];
          var destino = (lm * lado + cm) * 4;
          var escala = maximo > 0 ? Math.min(1, origem / maximo) : 0;
          imagem.data[destino] = Math.round(255 * escala);
          imagem.data[destino + 1] = Math.round(255 * escala);
          imagem.data[destino + 2] = Math.round(255 * escala);
          imagem.data[destino + 3] = 255;
        }
      }
      ctx.putImageData(imagem, 0, 0);
      mini = String(alvoMini.toDataURL('image/png')).split(',')[1] || null;
    } catch (e) { mini = null; }
    var caixa = canvas.getBoundingClientRect();
    return {
      ok: true,
      elemento: _rotulo(canvas),
      motor: leitura.motor,
      via: via,
      largura: w,
      altura: h,
      caixa: { x: Math.round(caixa.left), y: Math.round(caixa.top), largura: Math.round(caixa.width), altura: Math.round(caixa.height) },
      colunas: colunas,
      linhas: linhas,
      valores: valores,
      media: Math.round(total / celulas * 1000) / 1000,
      maximo: Math.round(maximo * 1000) / 1000,
      fracao_acesa: Math.round(acesas / celulas * 1000) / 1000,
      cor: {
        r: Math.round(cor[0] / celulas),
        g: Math.round(cor[1] / celulas),
        b: Math.round(cor[2] / celulas),
        a: Math.round(cor[3] / celulas)
      },
      zerado: maximo <= 0.004,
      mini: mini
    };
  });
})`;

const SNIPPET_INSPECIONAR = `(function (parametros) {
${JS_RESUMO_ESTILO}
  var MARCA = '${MARCA_DA_INSPECAO}';
  var anterior = window.__axioInspecionar;
  if (anterior && anterior.desligar) { try { anterior.desligar(); } catch (e) {} }
  window.__axioInspecionar = null;
  if (!parametros.ligado) return { ok: true, ligado: false };

  var caixa = document.createElement('div');
  var etiqueta = document.createElement('div');
  var painel = document.createElement('div');
  caixa.id = '__axio_inspect_box';
  etiqueta.id = '__axio_inspect_tag';
  painel.id = '__axio_inspect_painel';
  caixa.style.cssText = 'position:fixed;left:0;top:0;width:0;height:0;pointer-events:none;z-index:2147483646;border:1px solid rgba(144,160,21,.95);background:rgba(144,160,21,.12);transition:left .08s linear,top .08s linear,width .08s linear,height .08s linear;display:none';
  etiqueta.style.cssText = 'position:fixed;left:0;top:0;pointer-events:none;z-index:2147483647;background:rgba(20,20,20,.94);color:#c3dc44;font:11px/1.4 ui-monospace,Consolas,monospace;padding:2px 7px;border-radius:6px;display:none;white-space:nowrap';
  painel.style.cssText = 'position:fixed;right:12px;bottom:12px;max-width:440px;max-height:48vh;overflow:auto;z-index:2147483647;background:rgba(20,20,20,.96);color:#e5e7eb;font:11.5px/1.55 ui-monospace,Consolas,monospace;padding:10px 12px;border-radius:10px;box-shadow:0 10px 30px rgba(0,0,0,.55);display:none;white-space:pre-wrap';
  document.documentElement.appendChild(caixa);
  document.documentElement.appendChild(etiqueta);
  document.documentElement.appendChild(painel);

  function alvoDe(alvo) {
    if (alvo && alvo.nodeType === 3) alvo = alvo.parentElement;
    return alvo;
  }

  function pintar(el) {
    if (!el || el.nodeType !== 1 || el === caixa || el === etiqueta || el === painel) {
      caixa.style.display = 'none';
      etiqueta.style.display = 'none';
      return;
    }
    var r = el.getBoundingClientRect();
    caixa.style.display = 'block';
    caixa.style.left = r.left + 'px';
    caixa.style.top = r.top + 'px';
    caixa.style.width = r.width + 'px';
    caixa.style.height = r.height + 'px';
    etiqueta.style.display = 'block';
    etiqueta.textContent = _seletorDe(el) + '  ' + Math.round(r.width) + 'x' + Math.round(r.height);
    var acima = r.top - 20;
    etiqueta.style.top = (acima < 2 ? r.top + 2 : acima) + 'px';
    etiqueta.style.left = Math.max(2, r.left) + 'px';
  }

  function linhas(info) {
    var l = [];
    l.push(info.seletor + '  <' + info.etiqueta + '>');
    if (info.texto) l.push('texto: ' + info.texto);
    l.push('caixa: ' + info.caixa.largura + 'x' + info.caixa.altura + ' em (' + info.caixa.x + ',' + info.caixa.y + ')');
    l.push('layout: ' + info.layout + (info.alinhamento ? ' - ' + info.alinhamento : ''));
    l.push('padding: ' + info.espacamento.padding);
    if (info.espacamento.gap && info.espacamento.gap !== 'normal') l.push('gap: ' + info.espacamento.gap);
    if (info.fundo) l.push('fundo: ' + info.fundo);
    l.push('cor: ' + info.cor);
    if (info.arredondamento !== '0px') l.push('radius: ' + info.arredondamento);
    if (info.borda) l.push('borda: ' + info.borda);
    if (info.sombra) l.push('sombra: ' + info.sombra);
    l.push('fonte: ' + info.fonte);
    if (info.transicao) l.push('transicao: ' + info.transicao);
    return l;
  }

  function recolher(el) {
    var info = _resumoDeEstilo(el);
    var partes = [];
    var no = el;
    while (no && no.nodeType === 1 && partes.length < 8) {
      partes.unshift(_seletorDe(no));
      no = no.parentElement;
    }
    info.caminho = partes.join(' > ');
    return info;
  }

  function mostrar(info) {
    painel.style.display = 'block';
    painel.textContent = '';
    var titulo = document.createElement('div');
    titulo.textContent = 'Inspecionar no preview - Esc sai - Shift+clique interage';
    titulo.style.cssText = 'color:#9ca3af;margin-bottom:6px';
    painel.appendChild(titulo);
    var corpo = document.createElement('div');
    corpo.textContent = linhas(info).join('\\n');
    painel.appendChild(corpo);
  }

  function aoMover(e) {
    pintar(alvoDe(e.target));
  }

  function aoClicar(e) {
    if (e.shiftKey) return;
    var el = alvoDe(e.target);
    if (painel.contains(el)) return;
    e.preventDefault();
    e.stopPropagation();
    var info = recolher(el);
    mostrar(info);
    try { console.log(MARCA + JSON.stringify(info)); } catch (x) {}
  }

  function aoTeclar(e) {
    if (e.key !== 'Escape') return;
    e.preventDefault();
    e.stopPropagation();
    desligar();
    try { console.log(MARCA + JSON.stringify({ sair: true })); } catch (x) {}
  }

  function desligar() {
    document.removeEventListener('mousemove', aoMover, true);
    document.removeEventListener('click', aoClicar, true);
    document.removeEventListener('keydown', aoTeclar, true);
    if (caixa.parentNode) caixa.parentNode.removeChild(caixa);
    if (etiqueta.parentNode) etiqueta.parentNode.removeChild(etiqueta);
    if (painel.parentNode) painel.parentNode.removeChild(painel);
    window.__axioInspecionar = null;
  }

  document.addEventListener('mousemove', aoMover, true);
  document.addEventListener('click', aoClicar, true);
  document.addEventListener('keydown', aoTeclar, true);
  window.__axioInspecionar = { desligar: desligar };
  return { ok: true, ligado: true };
})`;

function nivelDaConsola(tipo) {
  const t = String(tipo || 'log').toLowerCase();
  if (t === 'error') return 'erro';
  if (t === 'warning' || t === 'warn') return 'aviso';
  if (t === 'debug' || t === 'verbose') return 'depuracao';
  return 'log';
}

function nivelDoLog(nivel) {
  const n = String(nivel || 'info').toLowerCase();
  if (n === 'error') return 'erro';
  if (n === 'warning') return 'aviso';
  if (n === 'verbose') return 'depuracao';
  return 'log';
}

function textoDoArgumento(arg) {
  if (!arg) return '';
  if (arg.type === 'string') return String(arg.value == null ? '' : arg.value);
  if (arg.unserializableValue != null) return String(arg.unserializableValue);
  if ('value' in arg) {
    if (arg.value === undefined) return 'undefined';
    if (typeof arg.value === 'string') return arg.value;
    try { return JSON.stringify(arg.value); } catch (e) { return String(arg.value); }
  }
  return String(arg.description || arg.type || '');
}

function descreverExcecao(detalhes) {
  if (!detalhes) return 'A pagina devolveu um erro sem descricao.';
  const texto = textoDaExcecao(detalhes) || 'Erro na pagina.';
  const linha = Number(detalhes.lineNumber);
  const onde = detalhes.url ? ` (${detalhes.url}${Number.isFinite(linha) && linha >= 0 ? ':' + (linha + 1) : ''})` : '';
  return texto + onde;
}

function textoDaExcecao(detalhes) {
  const excecao = (detalhes && detalhes.exception) || {};
  const candidatos = [excecao.description, excecao.value, detalhes && detalhes.text]
    .map(function (t) { return String(t == null ? '' : t).trim(); })
    .filter(Boolean);
  const escolhido = candidatos.find(function (t) { return !/^uncaught\.?$/i.test(t); });
  return (escolhido || candidatos[0] || '').split('\n')[0];
}

function guardarNaLista(lista, entrada, teto) {
  lista.push(entrada);
  if (lista.length <= teto) return 0;
  lista.shift();
  return 1;
}

function registarEntrada(entrada) {
  consolaDescartada += guardarNaLista(consola, Object.assign({ dono: donoDoRegisto }, entrada), TETO_CONSOLA);
}

function registarRede(entrada) {
  redeDescartada += guardarNaLista(rede, Object.assign({ dono: donoDoRegisto }, entrada), TETO_REDE);
}

function limparConsola() {
  consola = [];
  consolaDescartada = 0;
}

function limparRede() {
  rede = [];
  redeDescartada = 0;
  pedidos.clear();
}

function limparRegistos() {
  geracaoRegistos += 1;
  limparConsola();
  limparRede();
}

function novosRegistos(marca) {
  const intacta = marca.geracao === geracaoRegistos
    && consola.length >= marca.consola && rede.length >= marca.rede;
  const novasConsola = intacta ? consola.slice(marca.consola) : consola.slice(-TETO_EFEITO);
  const novaRede = intacta ? rede.slice(marca.rede) : rede.slice(-TETO_EFEITO);
  return {
    navegou: marca.geracao !== geracaoRegistos,
    consola: novasConsola.slice(-TETO_EFEITO),
    rede: novaRede.slice(-TETO_EFEITO)
  };
}

function aoMensagemDoDepurador(depurador, metodo, params, wc) {
  if (metodo === 'Page.javascriptDialogOpening') {
    registarEntrada({
      nivel: 'aviso',
      origem: 'dialogo',
      texto: 'A pagina abriu um dialogo (' + String(params.type || '') + '): "' + String(params.message || '').slice(0, 300) + '". Fechei-o - ficava a bloquear tudo ate alguem responder.',
      ficheiro: '',
      linha: 0,
      quando: Date.now()
    });
    enviarComando(depurador, 'Page.handleJavaScriptDialog', { accept: true }).catch(() => {});
    return;
  }
  if (metodo === 'Page.fileChooserOpened') {
    if (wc && params.backendNodeId) escolhedores.set(wc, params.backendNodeId);
    registarEntrada({
      nivel: 'aviso',
      origem: 'ficheiro',
      texto: 'A pagina abriu o escolhedor de ficheiros. Nao deixei sair a janela do Windows: use tool_operar_preview com acao="ficheiro" e o caminho, que o ficheiro entra no campo diretamente.',
      ficheiro: '',
      linha: 0,
      quando: Date.now()
    });
    return;
  }
  if (metodo === 'Runtime.consoleAPICalled') {
    const partes = (params.args || []).map(textoDoArgumento).filter((p) => p !== '');
    const junto = partes.join(' ');
    if (junto.startsWith(MARCA_DA_INSPECAO)) {
      if (aoInspecionar) {
        try { aoInspecionar(JSON.parse(junto.slice(MARCA_DA_INSPECAO.length))); } catch (e) {}
      }
      return;
    }
    const quadros = (params.stackTrace && params.stackTrace.callFrames) || [];
    const quadro = quadros[0] || null;
    registarEntrada({
      nivel: nivelDaConsola(params.type),
      origem: 'console.' + String(params.type || 'log'),
      texto: partes.join(' ').slice(0, TETO_TEXTO_ENTRADA),
      ficheiro: quadro ? String(quadro.url || '') : '',
      linha: quadro ? Number(quadro.lineNumber) + 1 : 0,
      quando: Date.now()
    });
    return;
  }
  if (metodo === 'Runtime.exceptionThrown') {
    const detalhes = params.exceptionDetails || {};
    const excecao = detalhes.exception || {};
    const linha = Number(detalhes.lineNumber != null ? detalhes.lineNumber : excecao.lineNumber);
    registarEntrada({
      nivel: 'erro',
      origem: 'excecao',
      texto: textoDaExcecao(detalhes).slice(0, TETO_TEXTO_ENTRADA),
      ficheiro: String(detalhes.url || excecao.fileName || ''),
      linha: Number.isFinite(linha) && linha >= 0 ? linha + 1 : 0,
      quando: Date.now()
    });
    return;
  }
  if (metodo === 'Network.requestWillBeSent') {
    const id = String(params.requestId || '');
    if (!id) return;
    const pedido = params.request || {};
    pedidos.set(id, { url: String(pedido.url || ''), tipo: String(params.type || '') });
    if (pedidos.size > TETO_PEDIDOS) pedidos.delete(pedidos.keys().next().value);
    return;
  }
  if (metodo === 'Network.responseReceived') {
    const resposta = params.response || {};
    const status = Number(resposta.status);
    const dono = pedidos.get(String(params.requestId || '')) || {};
    if (!(status >= 400)) return;
    registarRede({
      nivel: status >= 500 ? 'erro' : 'aviso',
      status: status,
      motivo: String(resposta.statusText || ''),
      url: String(resposta.url || dono.url || ''),
      tipo: String(params.type || dono.tipo || ''),
      quando: Date.now()
    });
    return;
  }
  if (metodo === 'Network.loadingFinished' || metodo === 'Network.loadingFailed') {
    pedidos.delete(String(params.requestId || ''));
    if (metodo === 'Network.loadingFinished') return;
    if (params.canceled) return;
    const dono = pedidos.get(String(params.requestId || '')) || {};
    registarRede({
      nivel: 'erro',
      status: 0,
      motivo: String(params.errorText || 'pedido falhado'),
      url: dono.url || '',
      tipo: dono.tipo || '',
      quando: Date.now()
    });
    return;
  }
  if (metodo === 'Log.entryAdded') {
    const entrada = params.entry || {};
    registarEntrada({
      nivel: nivelDoLog(entrada.level),
      origem: String(entrada.source || 'log'),
      texto: String(entrada.text || '').slice(0, TETO_TEXTO_ENTRADA),
      ficheiro: String(entrada.url || ''),
      linha: Number(entrada.lineNumber) >= 0 ? Number(entrada.lineNumber) + 1 : 0,
      quando: Date.now()
    });
  }
}

function depuradorDe(view) {
  if (!view) return null;
  const wc = view.webContents;
  if (!wc || wc.isDestroyed()) return null;
  const depurador = wc.debugger;
  if (!depurador) return null;
  try {
    if (!depurador.isAttached()) depurador.attach('1.3');
  } catch (e) {
    return null;
  }
  return depurador;
}

function depuradorDisponivel(view) {
  if (!view) return false;
  const wc = view.webContents;
  return !!(wc && !wc.isDestroyed() && wc.debugger);
}

function prepararDepurador(view, leve) {
  const depurador = depuradorDe(view);
  if (!depurador) return false;
  const wc = view.webContents;
  donoDoRegisto = wc.id;
  if (!vigiados.has(wc)) {
    vigiados.add(wc);
    depurador.on('message', (evento, metodo, params) => {
      donoDoRegisto = wc.id;
      aoMensagemDoDepurador(depurador, metodo, params, wc);
    });
    depurador.on('detach', () => registarEntrada({
      nivel: 'aviso',
      origem: 'depurador',
      texto: 'O canal com a pagina foi desligado (o DevTools do preview ficou com ele).',
      ficheiro: '',
      linha: 0,
      quando: Date.now()
    }));
    wc.on('did-navigate', () => { ultimaNavegacao = Date.now(); limparRegistos(); reinjetarInspecaoAposNavegar(view); });
    wc.on('did-navigate-in-page', () => { ultimaNavegacao = Date.now(); limparRegistos(); reinjetarInspecaoAposNavegar(view); });
  }
  const dominios = leve
    ? ['Runtime.enable', 'Log.enable']
    : ['Runtime.enable', 'Log.enable', 'Page.enable', 'Network.enable', 'DOM.enable'];
  for (const dominio of dominios) {
    enviarComando(depurador, dominio).catch(() => {});
  }
  if (!leve) enviarComando(depurador, 'Page.setInterceptFileChooserDialog', { enabled: true }).catch(() => {});
  return true;
}

function instalarShimDeRaf(view) {
  const depurador = depuradorDe(view);
  if (!depurador) return Promise.resolve(false);
  return enviarComando(depurador, 'Page.addScriptToEvaluateOnNewDocument', { source: SCRIPT_RAF_ESCONDIDA })
    .then(() => garantirShimNoDocumento(view), () => false);
}

function garantirShimNoDocumento(view) {
  const depurador = depuradorDe(view);
  if (!depurador) return Promise.resolve(false);
  return enviarComando(depurador, 'Runtime.evaluate', {
    expression: SCRIPT_RAF_ESCONDIDA,
    returnByValue: false,
    awaitPromise: false,
    userGesture: false
  }).then(() => true, () => false);
}

function enviarComando(depurador, metodo, params, tempoMs) {
  const limite = Math.max(1000, Math.min(Number(tempoMs) || TEMPO_COMANDO_MS, TEMPO_COMANDO_MAX_MS));
  return new Promise((resolve, reject) => {
    let terminado = false;
    const relogio = setTimeout(() => {
      if (terminado) return;
      terminado = true;
      reject(new Error('a pagina nao respondeu em ' + Math.round(limite / 1000) + 's ao comando '
        + metodo + ': a linha principal esta ocupada (codigo sincrono a correr) ou a janela esta bloqueada.'
        + ' Enquanto nao responder, nenhum gesto nem troca de aba desta pagina acontece. Se a pagina'
        + ' estiver mesmo a trabalhar, repita com tempo maior (ate '
        + Math.round(TEMPO_COMANDO_MAX_MS / 1000) + 's).'));
    }, limite);
    depurador.sendCommand(metodo, params || {})
      .then((resposta) => {
        if (terminado) return;
        terminado = true;
        clearTimeout(relogio);
        resolve(resposta);
      })
      .catch((erro) => {
        if (terminado) return;
        terminado = true;
        clearTimeout(relogio);
        reject(erro);
      });
  });
}

async function avaliarNaPagina(depurador, expressao) {
  const resposta = await enviarComando(depurador, 'Runtime.evaluate', {
    expression: expressao,
    returnByValue: true,
    awaitPromise: false,
    userGesture: false
  });
  if (resposta && resposta.exceptionDetails) {
    return { erro: descreverExcecao(resposta.exceptionDetails), valor: null };
  }
  const resultado = (resposta && resposta.result) || {};
  if ('value' in resultado) return { erro: '', valor: resultado.value };
  return { erro: '', valor: resultado.description != null ? resultado.description : null };
}

async function elementosDe(depurador, pedido) {
  const expressao = SNIPPET_ALVOS + '(' + JSON.stringify({
    seletor: String(pedido.seletor || ''),
    texto: String(pedido.texto || ''),
    mapa: !!pedido.mapa,
    limite: Math.max(1, Math.min(Number(pedido.limite) || 20, 300))
  }) + ')';
  const resposta = await avaliarNaPagina(depurador, expressao);
  if (resposta.erro) return { erro: resposta.erro };
  if (!resposta.valor || typeof resposta.valor !== 'object') {
    return { erro: 'A pagina nao devolveu elementos (ainda a carregar?).' };
  }
  if (resposta.valor.erro) return { erro: resposta.valor.erro };
  return resposta.valor;
}

async function caixaDoPedido(depurador, params) {
  const seletor = String(params.seletor || '').trim();
  if (seletor) {
    const achado = await elementosDe(depurador, { seletor: seletor, limite: 20 });
    if (achado.erro) return { erro: achado.erro };
    const lista = achado.elementos || [];
    if (!lista.length) return { erro: 'Nenhum elemento encontrado para ' + seletor };
    const primeiro = lista.find((e) => e.pintado) || lista[0];
    return {
      caixa: primeiro.caixa,
      centro: primeiro.centro,
      onde: primeiro.seletor,
      pintado: primeiro.pintado,
      dentro_da_janela: primeiro.dentro_da_janela,
      tapado_por: primeiro.tapado_por,
      candidatos: lista.length
    };
  }
  const regiao = String(params.regiao || '').trim();
  if (/^(tudo|toda|pagina|tela|janela|full)$/i.test(regiao)) {
    return { caixa: null, centro: null, onde: regiao };
  }
  if (regiao) {
    const partes = regiao.split(',').map((p) => Number(String(p).trim()));
    if (partes.length !== 4 || partes.some((n) => !Number.isFinite(n))) {
      return { erro: 'Regiao invalida: use x,y,largura,altura.' };
    }
    if (partes[2] <= 0 || partes[3] <= 0) return { erro: 'Regiao com largura ou altura igual a zero.' };
    return {
      caixa: { x: partes[0], y: partes[1], largura: partes[2], altura: partes[3] },
      centro: { x: partes[0] + partes[2] / 2, y: partes[1] + partes[3] / 2 },
      onde: regiao
    };
  }
  const x = Number(params.x);
  const y = Number(params.y);
  if (Number.isFinite(x) && Number.isFinite(y)) {
    return { caixa: null, centro: { x: x, y: y }, onde: x + ',' + y };
  }
  return { caixa: null, centro: null, onde: '' };
}

function viewportPedido(params) {
  const largura = Math.round(Number(params.largura) || 0);
  if (!(largura > 0)) return null;
  const altura = Math.round(Number(params.altura) || 0);
  return {
    largura: Math.max(120, Math.min(largura, LARGURA_MAXIMA_PX)),
    altura: Math.max(120, Math.min(altura > 0 ? altura : 844, ALTURA_MAXIMA_PX))
  };
}

async function aplicarViewport(depurador, params, fator) {
  const medida = viewportPedido(params);
  if (!medida) return null;
  const bruto = Number(fator);
  const zoom = (bruto > 0.05 && bruto <= 10) ? bruto : 1;
  const largura = Math.max(120, Math.round(medida.largura * zoom));
  const altura = Math.max(120, Math.round(medida.altura * zoom));
  await enviarComando(depurador, 'Emulation.setDeviceMetricsOverride', {
    width: largura,
    height: altura,
    deviceScaleFactor: Math.max(0.1, Math.min(Number(params.escala) || 1, 4)),
    mobile: !!params.mobile,
    screenWidth: largura,
    screenHeight: altura,
    dontSetVisibleSize: true
  });
  return medida;
}

async function medidaDisposta(depurador) {
  const resposta = await avaliarNaPagina(depurador,
    "JSON.stringify({ l: window.innerWidth, a: window.innerHeight })"
  ).catch(() => null);
  if (!resposta || resposta.erro || typeof resposta.valor !== 'string') return null;
  try {
    const dados = JSON.parse(resposta.valor);
    if (!(Number(dados.l) > 0)) return null;
    return { largura: Math.round(Number(dados.l)), altura: Math.round(Number(dados.a) || 0) };
  } catch (e) {
    return null;
  }
}

async function limparViewport(depurador) {
  await enviarComando(depurador, 'Emulation.clearDeviceMetricsOverride').catch(() => {});
}

async function ligarViewport(view, naJanela, acao, params) {
  if (!view || naJanela) return null;
  if (!ACOES_QUE_MEDEM_A_PAGINA.has(acao)) return null;
  const medida = viewportPedido(params);
  if (!medida) return null;
  const depurador = depuradorDe(view);
  if (!depurador) return null;

  let fator = zoomDaView(view);
  let disposta = null;
  for (let tentativa = 0; tentativa < 3; tentativa++) {
    try {
      await aplicarViewport(depurador, params, fator);
    } catch (e) {
      return null;
    }
    disposta = await medidaDisposta(depurador);
    if (!disposta) break;
    if (Math.abs(medida.largura - disposta.largura) <= 2) break;
    const correcao = fator * (medida.largura / disposta.largura);
    if (!(correcao > 0.05 && correcao <= 10)) break;
    if (Math.abs(correcao - fator) < 0.005) break;
    fator = correcao;
  }

  return {
    depurador: depurador,
    largura: disposta ? disposta.largura : medida.largura,
    altura: disposta ? disposta.altura : medida.altura,
    pedida: medida.largura,
    exata: disposta ? Math.abs(disposta.largura - medida.largura) <= 2 : false,
    mobile: !!params.mobile
  };
}

async function desligarViewport(emulacao) {
  if (!emulacao) return;
  await limparViewport(emulacao.depurador);
}

async function retratoDaPagina(depurador, seletor, tempoMs) {
  const expressao = "(function (p) {"
    + " var d = document; var doc = d.documentElement; var corpo = d.body || doc;"
    + " var regras = 0; var folhas = d.styleSheets ? d.styleSheets.length : 0;"
    + " try { for (var i = 0; i < d.styleSheets.length; i++) { regras += d.styleSheets[i].cssRules ? d.styleSheets[i].cssRules.length : 0; } } catch (e) {}"
    + " var alvo = null;"
    + " if (p.seletor) { try { alvo = d.querySelector(p.seletor); } catch (e) { alvo = null; } }"
    + " return { ready_state: String(d.readyState), url: String(location.href), titulo: String(d.title || ''),"
    + " folhas: folhas, regras: regras, altura: Math.round(Math.max(doc.scrollHeight, corpo.scrollHeight)),"
    + " alvo_existe: p.seletor ? !!alvo : null };"
    + "})(" + JSON.stringify({ seletor: String(seletor || '') }) + ")";
  let dados = null;
  try {
    const resposta = await enviarComando(depurador, 'Runtime.evaluate', {
      expression: expressao,
      returnByValue: true,
      awaitPromise: false,
      userGesture: false
    }, tempoMs || 2500);
    if (resposta && !resposta.exceptionDetails && resposta.result && resposta.result.value) {
      dados = resposta.result.value;
    }
  } catch (e) {
    dados = null;
  }
  return Object.assign({
    respondeu: !!dados,
    ready_state: '',
    url: '',
    titulo: '',
    folhas: 0,
    regras: 0,
    altura: 0,
    alvo_existe: null
  }, dados || {}, {
    pedidos_abertos: pedidos.size,
    desde_navegacao_ms: ultimaNavegacao ? Date.now() - ultimaNavegacao : null
  });
}

function descreverRetrato(retrato) {
  if (!retrato) return 'sem leitura da pagina.';
  if (!retrato.respondeu) {
    return 'a pagina nao respondeu nem a uma leitura simples da propria estrutura:'
      + ' a linha principal esta bloqueada por codigo sincrono.';
  }
  const partes = ['readyState=' + (retrato.ready_state || '?')];
  if (retrato.pedidos_abertos) partes.push(retrato.pedidos_abertos + ' pedido(s) em curso');
  if (retrato.desde_navegacao_ms !== null) {
    partes.push('ultima navegacao ha ' + retrato.desde_navegacao_ms + ' ms');
  }
  if (retrato.folhas && !retrato.regras) {
    partes.push(retrato.folhas + ' folha(s) de estilo sem regras legiveis');
  }
  return partes.join(', ') + '.';
}

function resultadoVazio(valor) {
  if (Array.isArray(valor)) return valor.length === 0;
  if (valor && typeof valor === 'object') return Object.keys(valor).length === 0;
  return false;
}

function avisoDoRetrato(retrato, contexto) {
  if (!retrato) return '';
  const partes = [];
  if (retrato.folhas > 0 && retrato.regras === 0) {
    partes.push('a pagina tem ' + retrato.folhas + ' folha(s) de estilo e ZERO regras legiveis:'
      + ' o CSS pode nao ter carregado (procure 404 em acao=\'rede\') e a geometria que medir aqui NAO e a do produto.');
  }
  if (retrato.ready_state && retrato.ready_state !== 'complete') {
    partes.push('a pagina ainda esta a carregar (readyState=' + retrato.ready_state + ')'
      + (retrato.pedidos_abertos ? ' com ' + retrato.pedidos_abertos + ' pedido(s) em curso' : '') + '.');
  }
  if (contexto && contexto.vazio && retrato.pedidos_abertos > 0) {
    partes.push('o resultado veio VAZIO e havia ' + retrato.pedidos_abertos
      + ' pedido(s) em curso - o mais provavel e a pagina ainda nao ter o que procurou, e nao que nao exista.');
  }
  if (contexto && contexto.erro && retrato.desde_navegacao_ms !== null && retrato.desde_navegacao_ms < 1500) {
    partes.push('a expressao falhou ' + retrato.desde_navegacao_ms + ' ms depois de uma navegacao:'
      + ' o erro pode ser do MOMENTO (a pagina ainda a montar), e nao da expressao.');
  }
  return partes.length ? 'AVISO: ' + partes.join(' ') : '';
}

function mensagemTapado(alvo, topo) {
  if (!topo) return 'O alvo ' + alvo + ' nao esta acessivel no ponto onde o gesto cairia.';
  if (topo.fora_da_janela) {
    return 'O centro do alvo ' + alvo + ' cai fora da area visivel da pagina: nao ha onde clicar. Role ate ele ou aproxime a vista.';
  }
  const quem = topo.id ? '#' + topo.id : (topo.seletor || topo.etiqueta || 'outro elemento');
  return 'O alvo ' + alvo + ' esta tapado por ' + quem + ' no ponto onde o gesto cairia, logo o clique iria para esse elemento. Feche, mova ou role o que esta por cima e repita.';
}

function mensagemInvisivel(alvo) {
  return 'O alvo ' + alvo + ' nao esta pintado (sem caixa ou escondido): nao ha onde clicar, e um clique as cegas cairia no canto da pagina. Abra ou torne visivel o painel que o contem e repita.';
}

async function assinarPagina(depurador, seletor) {
  const expressao = SNIPPET_ASSINATURA + '(' + JSON.stringify({ seletor: String(seletor || '') }) + ')';
  const resposta = await avaliarNaPagina(depurador, expressao).catch(() => null);
  if (!resposta || resposta.erro || !resposta.valor || typeof resposta.valor !== 'object') return null;
  return resposta.valor;
}

async function textosNovosDaPagina(depurador) {
  const resposta = await avaliarNaPagina(depurador, SNIPPET_VIGIA_TEXTOS_LER).catch(() => null);
  const valor = resposta && !resposta.erro ? resposta.valor : null;
  return Array.isArray(valor) ? valor.filter((t) => typeof t === 'string' && t.trim()).slice(0, 6) : [];
}

async function marcarGesto(depurador, seletor) {
  await avaliarNaPagina(depurador, SNIPPET_VIGIA_TEXTOS_INICIAR).catch(() => null);
  return {
    geracao: geracaoRegistos,
    consola: consola.length,
    rede: rede.length,
    pagina: await assinarPagina(depurador, seletor)
  };
}

async function efeitoDoGesto(depurador, marca, seletor) {
  await aguardar(ESPERA_EFEITO_MS);
  const registos = novosRegistos(marca);
  return {
    antes: marca.pagina,
    depois: await assinarPagina(depurador, seletor),
    navegou: registos.navegou,
    consola: registos.consola,
    rede: registos.rede,
    textos: await textosNovosDaPagina(depurador)
  };
}

function identidadeDaView(view) {
  if (!view) return null;
  const wc = view.webContents;
  let visivel = null;
  let url = '';
  let titulo = '';
  visivel = visibilidadeDe(view);
  try { url = wc.getURL(); } catch (e) { url = ''; }
  try { titulo = wc.getTitle(); } catch (e) { titulo = ''; }
  return { aba: view.__axioAlvo || '', area: view.__axioArea || '', id: wc.id, url: url, titulo: titulo, visivel: visivel };
}

function idDaView(view) {
  const wc = view && view.webContents;
  return wc && !wc.isDestroyed() ? wc.id : 0;
}

function visibilidadeDe(view) {
  if (!view) return null;
  if (typeof view.getVisible === 'function') return view.getVisible();
  if (typeof view.isVisible === 'function') return view.isVisible() && !view.isMinimized();
  return null;
}

function zoomDaView(view) {
  const wc = view && view.webContents;
  if (!wc || typeof wc.getZoomFactor !== 'function') return 1;
  try {
    const fator = Number(wc.getZoomFactor());
    return (fator > 0.05 && fator <= 10) ? fator : 1;
  } catch (e) {
    return 1;
  }
}

const SNIPPET_MIDIA = `(async function () {
  var lista = Array.prototype.slice.call(document.querySelectorAll('video, audio'));
  if (!lista.length) return null;
  var primeiro = lista[0];
  var alvo = primeiro.currentSrc || primeiro.src || '';
  if (!alvo) {
    var fonte = primeiro.querySelector('source');
    alvo = fonte ? (fonte.src || '') : '';
  }
  if (!alvo) return { elementos: lista.length, sem_endereco: true };
  try {
    var resposta = await fetch(alvo, { method: 'HEAD', cache: 'no-store' });
    return {
      elementos: lista.length,
      endereco: alvo,
      status: resposta.status,
      acceptRanges: resposta.headers.get('Accept-Ranges'),
      comprimento: resposta.headers.get('Content-Length')
    };
  } catch (e) {
    return { elementos: lista.length, endereco: alvo, erro: String(e) };
  }
})()`;

async function acaoEstado(view) {
  if (!view) return { ok: true, tem_pagina: false };
  const wc = view.webContents;
  const visivel = visibilidadeDe(view);
  const saida = {
    ok: true,
    tem_pagina: true,
    url: wc.getURL(),
    titulo: wc.getTitle(),
    carregando: wc.isLoading(),
    visivel: visivel,
    depurador: depuradorDisponivel(view)
  };
  const depurador = depuradorDe(view);
  if (depurador) {
    try {
      const ambiente = await avaliarNaPagina(
        depurador,
        '({ crossOriginIsolated: !!window.crossOriginIsolated,'
          + ' sharedArrayBuffer: typeof SharedArrayBuffer !== "undefined",'
          + ' origem: location.origin, canvas: document.querySelectorAll("canvas").length })'
      );
      if (!ambiente.erro && ambiente.valor && typeof ambiente.valor === 'object') {
        saida.ambiente = ambiente.valor;
      }
    } catch (e) {}
    try {
      const midia = await enviarComando(depurador, 'Runtime.evaluate', {
        expression: SNIPPET_MIDIA,
        returnByValue: true,
        awaitPromise: true
      }, 8000);
      const valor = midia && midia.result ? midia.result.value : null;
      if (valor && typeof valor === 'object') saida.midia = valor;
    } catch (e) {}
  }
  return saida;
}

function lerBuffer(lista, descartadas, params, teto, dono) {
  const nivel = String(params.nivel || '').trim().toLowerCase();
  const limite = Math.max(1, Math.min(Number(params.limite) || 100, teto));
  const minha = dono ? lista.filter((e) => e.dono === dono) : lista;
  const base = nivel ? minha.filter((e) => e.nivel === nivel) : minha;
  return {
    ok: true,
    entradas: base.slice(-limite),
    total: base.length,
    descartadas: descartadas
  };
}

function acaoConsola(view, params) {
  const resposta = lerBuffer(consola, consolaDescartada, params, TETO_CONSOLA, idDaView(view));
  if (params.limpar) limparConsola();
  return resposta;
}

function acaoRede(view, params) {
  const resposta = lerBuffer(rede, redeDescartada, params, TETO_REDE, idDaView(view));
  if (params.limpar) limparRede();
  return resposta;
}

async function acaoElemento(view, params) {
  const depurador = depuradorDe(view);
  if (!depurador) return { ok: false, erro: 'A pagina do preview nao esta a falar com o depurador.' };
  const achado = await elementosDe(depurador, params);
  if (achado.erro) return { ok: false, erro: achado.erro };
  return {
    ok: true,
    pagina: achado.pagina,
    elementos: achado.elementos || [],
    total: achado.total || 0
  };
}

async function acaoMapa(view, params) {
  const depurador = depuradorDe(view);
  if (!depurador) return { ok: false, erro: 'A pagina do preview nao esta a falar com o depurador.' };
  const achado = await elementosDe(depurador, { mapa: true, limite: params.limite || 120 });
  if (achado.erro) return { ok: false, erro: achado.erro };
  return {
    ok: true,
    pagina: achado.pagina,
    elementos: achado.elementos || [],
    total: achado.total || 0,
    resumo: achado.resumo || null
  };
}

function expressaoDeAmostras(js, params) {
  const total = Math.max(0, Math.min(Number(params.durante) || 0, 20000));
  if (!total) return '';
  const passo = Math.max(10, Math.min(Number(params.intervalo) || 50, 2000));
  return '(async function(){'
    + 'var t0=performance.now(),fim=t0+' + total + ',s=[];'
    + 'while(true){s.push([Math.round(performance.now()-t0),(' + js + ')]);'
    + 'if(performance.now()-t0>=' + total + ')break;'
    + 'await new Promise(function(r){setTimeout(r,' + passo + ')});}'
    + 'return s;})()';
}

async function acaoAvaliar(view, params) {
  const js = String(params.js || '').trim();
  if (!js) return { ok: false, erro: 'Sem expressao para avaliar.' };
  const depurador = depuradorDe(view);
  if (!depurador) return { ok: false, erro: 'A pagina do preview nao esta a falar com o depurador.' };
  const espera = Math.max(0, Math.min(Number(params.espera) || 0, ESPERA_MAXIMA_AVALIAR_MS));
  if (espera) await aguardar(espera);
  const tempo = Number(params.tempo) > 0 ? Math.round(Number(params.tempo) * 1000) : TEMPO_COMANDO_MS;
  if (js.startsWith('[')) {
    let lista = null;
    try {
      const bruto = JSON.parse(js);
      if (Array.isArray(bruto) && bruto.length && bruto.every((x) => typeof x === 'string')) lista = bruto;
    } catch (e) { lista = null; }
    if (lista) {
      const saidas = [];
      for (const uma of lista) {
        const r = await acaoAvaliar(view, Object.assign({}, params, { js: uma, durante: 0 }));
        saidas.push(r && r.ok ? r.resultado : ('ERRO: ' + ((r && r.erro) || 'sem resposta')));
      }
      const retratoLista = await retratoDaPagina(depurador, '');
      return { ok: true, resultado: saidas, tipo: 'array', pagina: retratoLista };
    }
  }
  let resposta;
  try {
    resposta = await enviarComando(depurador, 'Runtime.evaluate', {
      expression: expressaoDeAmostras(js, params) || js,
      returnByValue: true,
      awaitPromise: true,
      userGesture: true
    }, tempo);
  } catch (e) {
    const texto = (e && e.message) ? e.message : String(e);
    const retrato = await retratoDaPagina(depurador, '');
    if (/navigat|target.*clos/i.test(texto)) {
      return {
        ok: false,
        navegou: true,
        erro: 'A expressao correu e a PAGINA NAVEGOU a meio da avaliacao: o resultado perdeu-se com'
          + ' a pagina antiga (o pedido em si nao falhou).',
        pagina: retrato,
        aviso: 'A pagina esta agora em ' + (retrato.url || '(sem endereco)')
          + '. Para ler o estado depois de navegar, avalie outra vez - ja na pagina nova.'
      };
    }
    return {
      ok: false,
      erro: texto,
      pagina: retrato,
      aviso: 'Estado da pagina no momento da falha: ' + descreverRetrato(retrato)
    };
  }
  if (resposta && resposta.exceptionDetails
      && JSON.stringify(resposta.exceptionDetails || {}).toLowerCase().includes('illegal return')) {
    try {
      resposta = await enviarComando(depurador, 'Runtime.evaluate', {
        expression: '(async function(){\n' + js + '\n})()',
        returnByValue: true,
        awaitPromise: true,
        userGesture: true
      }, tempo);
    } catch (e) { /* fica a resposta original, tratada abaixo */ }
  }
  if (resposta && resposta.exceptionDetails) {
    const retrato = await retratoDaPagina(depurador, '');
    const aviso = avisoDoRetrato(retrato, { erro: true });
    const saida = { ok: false, erro: descreverExcecao(resposta.exceptionDetails), pagina: retrato };
    if (aviso) saida.aviso = aviso;
    return saida;
  }
  const resultado = (resposta && resposta.result) || {};
  const valor = 'value' in resultado
    ? resultado.value
    : (resultado.description != null ? resultado.description : null);
  const retrato = await retratoDaPagina(depurador, '');
  const aviso = avisoDoRetrato(retrato, { vazio: resultadoVazio(valor) });
  const saida = { ok: true, pagina: retrato };
  if (aviso) saida.aviso = aviso;
  if (resultado.type === 'undefined') return Object.assign(saida, { resultado: null, tipo: 'undefined' });
  return Object.assign(saida, { resultado: valor, tipo: resultado.type });
}

async function acaoEstilo(view, params) {
  const depurador = depuradorDe(view);
  if (!depurador) return { ok: false, erro: 'A pagina do preview nao esta a falar com o depurador.' };
  const expressao = SNIPPET_ESTILO + '(' + JSON.stringify({
    seletor: String(params.seletor || ''),
    limite: Math.max(1, Math.min(Number(params.limite) || 40, 200))
  }) + ')';
  const resposta = await avaliarNaPagina(depurador, expressao);
  if (resposta.erro) return { ok: false, erro: resposta.erro };
  const dados = resposta.valor;
  if (!dados || typeof dados !== 'object') {
    return { ok: false, erro: 'A pagina nao devolveu o estilo (ainda a carregar?).' };
  }
  if (dados.erro) return { ok: false, erro: dados.erro };
  const retrato = await retratoDaPagina(depurador, String(params.seletor || ''), 2500);
  const aviso = avisoDoRetrato(retrato, {});
  dados.pagina = retrato;
  if (aviso) dados.aviso = aviso;
  return dados;
}

async function acaoCanvas(view, params) {
  const depurador = depuradorDe(view);
  if (!depurador) return { ok: false, erro: 'A pagina do preview nao esta a falar com o depurador.' };
  try {
    await enviarComando(depurador, 'Page.setWebLifecycleState', { state: 'active' });
  } catch (e) {}
  const expressao = SNIPPET_CANVAS + '(' + JSON.stringify({
    seletor: String(params.seletor || ''),
    grelha: Number(params.grelha) || 48,
    espera: Number(params.espera) || 300
  }) + ')';
  const resposta = await enviarComando(depurador, 'Runtime.evaluate', {
    expression: expressao,
    returnByValue: true,
    awaitPromise: true,
    userGesture: false
  });
  if (resposta && resposta.exceptionDetails) {
    return { ok: false, erro: descreverExcecao(resposta.exceptionDetails) };
  }
  const resultado = (resposta && resposta.result && resposta.result.value) || null;
  if (!resultado || typeof resultado !== 'object') {
    return { ok: false, erro: 'A pagina nao devolveu o quadro do canvas.' };
  }
  return resultado;
}

async function acaoQuadros(view, params) {
  const depurador = depuradorDe(view);
  if (!depurador) return { ok: false, erro: 'A pagina nao esta a falar com o depurador.' };
  const ms = Math.max(300, Math.min(Number(params.durante) || 2000, 10000));
  const expressao = '(async function(){'
    + 'var t0=performance.now(),fim=t0+' + ms + ',d=[],ultimo=null,longos=0,pior=0;'
    + 'await new Promise(function(r){'
    + 'function passo(t){'
    + 'if(ultimo!==null){var dt=t-ultimo;d.push(dt);if(dt>pior)pior=dt;if(dt>32)longos++;}'
    + 'ultimo=t;'
    + 'if(t>=fim){r();return;}'
    + 'requestAnimationFrame(passo);}'
    + 'requestAnimationFrame(passo);});'
    + 'var n=d.length;if(!n)return {quadros:0,ms:Math.round(performance.now()-t0)};'
    + 'if(n>1)d.shift();'
    + 'var ord=d.slice().sort(function(a,b){return a-b}),soma=0;'
    + 'for(var i=0;i<d.length;i++)soma+=d[i];'
    + 'var gasto=performance.now()-t0;'
    + 'return {quadros:d.length,ms:Math.round(gasto),'
    + 'fps:Math.round(d.length*1000/gasto*10)/10,'
    + 'medio:Math.round(soma/d.length*100)/100,'
    + 'mediano:Math.round(ord[Math.floor(ord.length/2)]*100)/100,'
    + 'p95:Math.round(ord[Math.min(ord.length-1,Math.floor(ord.length*0.95))]*100)/100,'
    + 'pior:Math.round(pior*100)/100,longos:longos};})()';
  const resposta = await enviarComando(depurador, 'Runtime.evaluate', {
    expression: expressao,
    returnByValue: true,
    awaitPromise: true,
    userGesture: false
  });
  if (resposta && resposta.exceptionDetails) {
    return { ok: false, erro: descreverExcecao(resposta.exceptionDetails) };
  }
  const resultado = (resposta && resposta.result) || {};
  const valor = resultado.value || {};
  if (!valor.quadros) {
    return {
      ok: false,
      erro: 'A pagina nao desenhou um unico quadro em ' + ms + ' ms: a linha principal esta bloqueada por'
        + ' codigo sincrono, ou a janela esta minimizada e o Chromium parou o desenho dela.'
    };
  }
  return Object.assign({ ok: true }, valor);
}

async function prepararAlvo(view, params) {
  const depurador = depuradorDe(view);
  if (!depurador) return { erro: 'A pagina do preview nao esta a falar com o depurador.' };
  const alvo = await caixaDoPedido(depurador, params);
  if (alvo.erro) return { erro: alvo.erro };
  return { depurador: depurador, alvo: alvo };
}

async function enquadrarAlvo(depurador, seletor) {
  const expressao = SNIPPET_ENQUADRA + '(' + JSON.stringify({ seletor: seletor }) + ')';
  const resposta = await avaliarNaPagina(depurador, expressao).catch(() => null);
  return resposta && !resposta.erro && resposta.valor && typeof resposta.valor === 'object' ? resposta.valor : null;
}

async function acaoPrint(view, params) {
  const pronto = await prepararAlvo(view, params);
  if (pronto.erro) return { ok: false, erro: pronto.erro };
  const depurador = pronto.depurador;
  const alvo = pronto.alvo;
  const seletor = String(params.seletor || '').trim();
  let caixa = null;
  let referencia = 'vista';
  let nota = '';

  if (seletor) {
    const antes = await enquadrarAlvo(depurador, seletor);
    if (!antes || !antes.ok || !antes.caixa) {
      return {
        ok: false,
        erro: (antes && antes.erro) || 'Nao consegui enquadrar o elemento antes de imprimir.'
      };
    }
    await aguardar(140);
    const depois = await enquadrarAlvo(depurador, seletor);
    caixa = (depois && depois.caixa) || antes.caixa;
  } else if (alvo.caixa) {
    caixa = alvo.caixa;
  }

  if (caixa && caixa.documento_x === undefined) {
    const rolagem = await avaliarNaPagina(depurador,
      "JSON.stringify({ x: window.scrollX, y: window.scrollY })"
    ).catch(() => null);
    let desvioX = 0;
    let desvioY = 0;
    if (rolagem && typeof rolagem.valor === 'string') {
      try {
        const lido = JSON.parse(rolagem.valor);
        desvioX = Number(lido.x) || 0;
        desvioY = Number(lido.y) || 0;
      } catch (erro) {
        desvioX = 0;
        desvioY = 0;
      }
    }
    caixa.documento_x = caixa.x + desvioX;
    caixa.documento_y = caixa.y + desvioY;
  }

  const vista = await medidaDisposta(depurador).catch(() => null);

  const veioEscondida = !!(view && view.__axioVisivel === false);
  let mostreiParaCaptura = false;
  let useiRevelacao = false;
  const revelarAgora = async () => {
    if (mostreiParaCaptura || !veioEscondida || typeof revelarParaCaptura !== 'function') return;
    try { mostreiParaCaptura = !!(await revelarParaCaptura(view)); } catch (e) { mostreiParaCaptura = false; }
    if (mostreiParaCaptura) {
      useiRevelacao = true;
      await aguardar(350);
    }
  };
  const terminarCaptura = () => {
    if (!mostreiParaCaptura) return;
    mostreiParaCaptura = false;
    try { if (typeof esconderDepoisDaCaptura === 'function') esconderDepoisDaCaptura(view); } catch (e) {}
  };
  const capturar = async (pedido, tempoMs) => {
    try {
      const resposta = await enviarComando(depurador, 'Page.captureScreenshot', pedido, tempoMs);
      return resposta && resposta.data
        ? { dados: resposta.data }
        : { erro: 'o Chromium respondeu ao pedido sem imagem' };
    } catch (erro) {
      return { erro: (erro && erro.message) ? erro.message : String(erro || 'sem resposta') };
    }
  };
  const capturaUtil = (tentativa) => !!(tentativa && tentativa.dados)
    && uniformidadeDaCaptura(tentativa.dados) !== true;
  const capturarDaVista = async (pedido) => {
    if (veioEscondida) {
      const escondida = await capturarPeloElectron(view, pedido);
      if (capturaUtil(escondida)) return escondida;
      await revelarAgora();
      if (!mostreiParaCaptura) return escondida || await capturar(pedido);
      const segunda = await capturar(pedido, 10000);
      if (segunda.dados) return segunda;
      await aguardar(500);
      const terceira = await capturar(pedido, 8000);
      return terceira.dados ? terceira : (terceira.erro ? terceira : (segunda.erro ? segunda : escondida));
    }
    return capturar(pedido);
  };
  const textoSemImagem = (tentativa) => {
    let texto = useiRevelacao
      ? 'A pagina nao devolveu imagem: a vista estava escondida, foi mostrada so para a captura e o Chromium nao desenhou um quadro a tempo'
      : 'A pagina nao devolveu imagem';
    if (tentativa && tentativa.erro) texto += ' (' + tentativa.erro + ')';
    return texto + '.';
  };

  let dados = null;
  let erroDaCaptura = '';
  let regiao = null;

  if (caixa) {
    const tela = await capturarDaVista({ format: 'png', fromSurface: true, captureBeyondViewport: false });
    if (!tela.dados) { terminarCaptura(); return { ok: false, erro: textoSemImagem(tela) }; }
    const corte = recortarCaptura(tela.dados, caixa, vista);
    if (corte.erro) {
      terminarCaptura();
      return { ok: false, erro: 'A captura saiu, mas nao consegui recortar a area pedida: ' + corte.erro };
    }
    dados = corte.base64;
    regiao = { x: caixa.x, y: caixa.y, largura: corte.largura, altura: corte.altura };
    referencia = 'vista';
    if (Math.abs(corte.escala - 1) > 0.01) {
      nota = (nota ? nota + ' ' : '') + 'A tela desenha a ' + corte.escala.toFixed(2)
        + 'x: o recorte foi multiplicado por esse valor para o conteudo encher a imagem.';
    }
    const apanhado = Math.round(corte.altura / corte.escala);
    if (apanhado + 4 < Math.round(caixa.altura)) {
      nota = 'O elemento e maior do que a area visivel: capturei a parte que cabe no ecra ('
        + apanhado + ' de ' + Math.round(caixa.altura) + ' px).';
    }
  } else {
    const paginaInteira = String(params.regiao || '').trim().toLowerCase() === 'pagina';
    const captura = await capturarDaVista({ format: 'png', fromSurface: true, captureBeyondViewport: paginaInteira });
    dados = captura.dados || null;
    erroDaCaptura = captura.erro || '';
    referencia = paginaInteira ? 'pagina' : 'janela';
    nota = paginaInteira
      ? 'Sem alvo indicado: a captura e da PAGINA INTEIRA (a altura toda, e nao so o que esta no ecra).'
      : 'Sem alvo indicado: a captura e da JANELA - so o que esta no ecra, sem a faixa vazia que a pagina '
        + 'continua para la do viewport. Para a pagina inteira, repita com regiao="pagina".';
  }

  terminarCaptura();
  if (useiRevelacao) {
    nota = (nota ? nota + ' ' : '') + 'A vista estava escondida: mostrei-a so durante a captura e voltei a esconde-la.';
  } else if (veioEscondida) {
    nota = (nota ? nota + ' ' : '') + 'A vista estava escondida e foi capturada sem ser mostrada.';
  }
  if (dados && uniformidadeDaCaptura(dados) === true) {
    nota = (nota ? nota + ' ' : '') + 'A imagem saiu praticamente de uma cor so:'
      + ' confirme com acao=estado e traga a vista a frente com acao=mostrar.';
  }

  if (!dados) return { ok: false, erro: textoSemImagem({ erro: erroDaCaptura }) };
  return {
    ok: true,
    base64: dados,
    mime: 'image/png',
    regiao: regiao,
    referencia: referencia,
    nota: nota,
    onde: alvo.onde
  };
}

async function capturarPeloElectron(view, pedido) {
  try {
    const wc = view && view.webContents;
    if (!wc || wc.isDestroyed() || typeof wc.capturePage !== 'function') return null;
    if (pedido && pedido.captureBeyondViewport) return null;
    const imagem = await Promise.race([
      wc.capturePage(undefined, { stayHidden: true, stayAwake: true }),
      new Promise((_, rejeitar) => setTimeout(() => rejeitar(new Error('tempo esgotado')), TEMPO_CAPTURA_ESCONDIDA_MS))
    ]);
    if (!imagem || imagem.isEmpty()) return null;
    const tamanho = imagem.getSize();
    if (!tamanho || !tamanho.width || !tamanho.height) return null;
    return { dados: imagem.toPNG().toString('base64') };
  } catch (erro) {
    return null;
  }
}

function uniformidadeDaCaptura(base64) {
  try {
    const { nativeImage } = require('electron');
    const imagem = nativeImage.createFromBuffer(Buffer.from(base64, 'base64'));
    const tamanho = imagem.getSize();
    if (!tamanho || !tamanho.width || !tamanho.height) return null;
    const pequena = imagem.resize({ width: Math.min(tamanho.width, 64), quality: 'good' });
    const bytes = pequena.toBitmap();
    if (!bytes || bytes.length < 8) return null;
    let primeira = null;
    let iguais = 0;
    let total = 0;
    for (let i = 0; i + 3 < bytes.length; i += 4) {
      const cor = (bytes[i] << 16) | (bytes[i + 1] << 8) | bytes[i + 2];
      if (primeira === null) primeira = cor;
      total++;
      if (cor === primeira) iguais++;
    }
    if (!total) return null;
    return (iguais / total) > 0.99;
  } catch (e) {
    return null;
  }
}

function recortarCaptura(base64, caixa, vista) {
  try {
    const { nativeImage } = require('electron');
    const imagem = nativeImage.createFromBuffer(Buffer.from(base64, 'base64'));
    const tamanho = imagem.getSize();
    if (!tamanho || !tamanho.width || !tamanho.height) return { erro: 'a imagem veio sem tamanho' };
    const escala = vista && vista.largura ? tamanho.width / vista.largura : 1;
    const x = Math.max(0, Math.round(caixa.x * escala));
    const y = Math.max(0, Math.round(caixa.y * escala));
    const largura = Math.min(Math.round(caixa.largura * escala), tamanho.width - x);
    const altura = Math.min(Math.round(caixa.altura * escala), tamanho.height - y);
    if (!(largura > 4) || !(altura > 4)) {
      return { erro: 'a area pedida esta fora do que a tela desenhou' };
    }
    const recortada = imagem.crop({ x: x, y: y, width: largura, height: altura });
    return {
      base64: recortada.toPNG().toString('base64'),
      largura: largura,
      altura: altura,
      escala: escala
    };
  } catch (e) {
    return { erro: String((e && e.message) || e) };
  }
}

async function injetarInspecao(view, ligado) {
  const depurador = view ? depuradorDe(view) : null;
  if (!depurador) return { ok: false, erro: 'A pagina do preview nao esta a falar com o depurador.' };
  const expressao = SNIPPET_INSPECIONAR + '(' + JSON.stringify({ ligado: !!ligado }) + ')';
  const resposta = await avaliarNaPagina(depurador, expressao);
  if (resposta.erro) return { ok: false, erro: resposta.erro };
  return resposta.valor || { ok: false, erro: 'A pagina nao respondeu a injecao.' };
}

function reinjetarInspecaoAposNavegar(view) {
  if (!inspecaoLigada) return;
  setTimeout(() => { injetarInspecao(view, true).catch(() => {}); }, 400);
}

async function inspecionarPreview(view, ligado) {
  inspecaoLigada = !!ligado;
  if (!view) return { ok: true, sem_pagina: true, ligado: false };
  try {
    return await injetarInspecao(view, inspecaoLigada);
  } catch (e) {
    return { ok: false, erro: e && e.message ? e.message : String(e) };
  }
}

function aguardar(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function cursorAVista(view) {
  try { return !!view.getVisible(); } catch (e) { return false; }
}

async function esperarAVista(view, ms) {
  const limite = Date.now() + (ms || 0);
  while (Date.now() < limite) {
    if (cursorAVista(view)) return true;
    await aguardar(25);
  }
  return cursorAVista(view);
}

async function desenharCursor(depurador, x, y, opacidade, escala) {
  const expressao = SNIPPET_CURSOR + '(' + JSON.stringify({
    x: Math.round(x),
    y: Math.round(y),
    opacidade: String(opacidade),
    escala: Number(escala)
  }) + ')';
  return avaliarNaPagina(depurador, expressao).catch(() => null);
}

function apagarCursor(depurador, x, y) {
  setTimeout(() => { desenharCursor(depurador, x, y, 0, 1); }, 240);
}

async function dispararClique(depurador, x, y, botao) {
  await enviarComando(depurador, 'Input.dispatchMouseEvent', {
    type: 'mouseMoved', x: x, y: y, button: 'none', buttons: 0
  });
  for (const tipo of ['mousePressed', 'mouseReleased']) {
    await enviarComando(depurador, 'Input.dispatchMouseEvent', {
      type: tipo, x: x, y: y, button: botao, buttons: 1, clickCount: 1
    });
  }
}

async function cliquePorJs(depurador, seletor, x, y) {
  const texto = JSON.stringify(String(seletor || ''));
  const expr = `(function () {
    var el = null;
    if (${texto}) { try { el = document.querySelector(${texto}); } catch (e) { el = null; } }
    if (!el) el = document.elementFromPoint(${Math.round(x)}, ${Math.round(y)});
    if (!el) return { ok: false, erro: 'elemento nao encontrado' };
    try { el.scrollIntoView({ block: 'center', inline: 'center' }); } catch (e) {}
    try {
      el.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true, cancelable: true }));
      el.dispatchEvent(new MouseEvent('mousedown', { bubbles: true, cancelable: true }));
      el.dispatchEvent(new PointerEvent('pointerup', { bubbles: true, cancelable: true }));
      el.dispatchEvent(new MouseEvent('mouseup', { bubbles: true, cancelable: true }));
    } catch (e) {}
    if (typeof el.click === 'function') el.click();
    else el.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true }));
    return { ok: true, tag: el.tagName || '', texto: String(el.textContent || '').trim().slice(0, 60) };
  })()`;
  const resposta = await avaliarNaPagina(depurador, expr).catch(() => null);
  if (!resposta || resposta.erro) return { ok: false, erro: (resposta && resposta.erro) || 'falhou' };
  return (resposta.valor && typeof resposta.valor === 'object') ? resposta.valor : { ok: false };
}

function pontosDoArrasto(params) {
  const bruto = params.pontos || params.ponto;
  const lista = Array.isArray(bruto) ? bruto : String(bruto || '').trim().split(/\s+/);
  const pontos = [];
  for (const item of lista) {
    const par = Array.isArray(item) ? item : String(item).split(',');
    if (!par || par.length !== 2) return null;
    const x = Number(par[0]);
    const y = Number(par[1]);
    if (!Number.isFinite(x) || !Number.isFinite(y)) return null;
    pontos.push([Math.round(x), Math.round(y)]);
  }
  return pontos.length >= 2 ? pontos : null;
}

const PASSOS_DO_HUMANO = 34;
const PAUSA_DO_HUMANO_MIN = 6;
const PAUSA_DO_HUMANO_MAX = 26;

function caminhoHumano(a, b) {
  const dx = b[0] - a[0];
  const dy = b[1] - a[1];
  const n = PASSOS_DO_HUMANO + Math.floor(Math.random() * 12);
  const sinal = dx >= 0 ? 1 : -1;
  const pontos = [[a[0], a[1]]];
  for (let i = 1; i <= n; i++) {
    const t = i / n;
    const e = 1 - Math.pow(1 - t, 3);
    pontos.push([
      Math.round(a[0] + dx * e + (Math.random() - 0.5)),
      Math.round(a[1] + dy * e + (Math.random() - 0.5) * 2.2)
    ]);
  }
  pontos.push([Math.round(b[0] + sinal * 1.4), Math.round(b[1] + (Math.random() - 0.5) * 1.6)]);
  pontos.push([b[0], b[1]]);
  return pontos;
}

async function dispararArrasto(depurador, pontos, botao, aoAndar, humano) {
  const primeiro = pontos[0];
  await enviarComando(depurador, 'Input.dispatchMouseEvent', {
    type: 'mouseMoved', x: primeiro[0], y: primeiro[1], button: 'none', buttons: 0
  });
  if (humano) await aguardar(PAUSA_DO_HUMANO_MIN + Math.random() * 80);
  await enviarComando(depurador, 'Input.dispatchMouseEvent', {
    type: 'mousePressed', x: primeiro[0], y: primeiro[1], button: botao, buttons: 1, clickCount: 1
  });
  let atual = primeiro;
  let ultimo = primeiro;
  let andados = 0;
  for (let i = 1; i < pontos.length && andados < PASSOS_MAXIMOS_DO_ARRASTO; i++) {
    const alvo = pontos[i];
    if (humano) {
      await enviarComando(depurador, 'Input.dispatchMouseEvent', {
        type: 'mouseMoved', x: alvo[0], y: alvo[1], button: 'none', buttons: 1
      });
      ultimo = alvo;
      atual = alvo;
      andados++;
      if (aoAndar) await aoAndar(ultimo);
      await aguardar(PAUSA_DO_HUMANO_MIN + Math.random() * (PAUSA_DO_HUMANO_MAX - PAUSA_DO_HUMANO_MIN));
      continue;
    }
    const dx = alvo[0] - atual[0];
    const dy = alvo[1] - atual[1];
    const fatias = Math.max(1, Math.min(FATIAS_MAXIMAS_DO_ARRASTO, Math.ceil(Math.hypot(dx, dy) / PASSO_DO_ARRASTO_PX)));
    for (let f = 1; f <= fatias && andados < PASSOS_MAXIMOS_DO_ARRASTO; f++) {
      const x = Math.round(atual[0] + (dx * f) / fatias);
      const y = Math.round(atual[1] + (dy * f) / fatias);
      await enviarComando(depurador, 'Input.dispatchMouseEvent', {
        type: 'mouseMoved', x: x, y: y, button: 'none', buttons: 1
      });
      ultimo = [x, y];
      andados++;
    }
    atual = alvo;
    if (aoAndar && andados) await aoAndar(ultimo);
  }
  if (humano) await aguardar(PAUSA_DO_HUMANO_MIN + Math.random() * (PAUSA_DO_HUMANO_MAX - PAUSA_DO_HUMANO_MIN));
  await enviarComando(depurador, 'Input.dispatchMouseEvent', {
    type: 'mouseReleased', x: ultimo[0], y: ultimo[1], button: botao, buttons: 0, clickCount: 1
  });
  return { x: ultimo[0], y: ultimo[1], passos: andados };
}

async function dispararRoda(depurador, x, y, delta) {
  await enviarComando(depurador, 'Input.dispatchMouseEvent', {
    type: 'mouseMoved', x: x, y: y, button: 'none', buttons: 0
  });
  await enviarComando(depurador, 'Input.dispatchMouseEvent', {
    type: 'mouseWheel', x: x, y: y, deltaX: 0, deltaY: delta, button: 'none', buttons: 0
  });
}

function semReacao(efeito) {
  if (!efeito || !efeito.depois) return false;
  if (efeito.navegou) return false;
  if ((efeito.consola || []).length) return false;
  if ((efeito.rede || []).length) return false;
  return JSON.stringify(efeito.antes) === JSON.stringify(efeito.depois);
}

async function acaoClicar(view, params) {
  await esperarAVista(view, ESPERA_VISTA_MS);
  const pronto = await prepararAlvo(view, params);
  if (pronto.erro) return { ok: false, erro: pronto.erro };
  const depurador = pronto.depurador;
  const alvo = pronto.alvo;
  if (!alvo.centro) return { ok: false, erro: 'Indique um seletor ou uma regiao x,y,largura,altura para clicar.' };
  const seletor = String(params.seletor || '').trim();
  const marca = await marcarGesto(depurador, seletor);
  const botao = String(params.botao || 'left').toLowerCase();
  const aVista = cursorAVista(view);
  let x = Math.round(alvo.centro.x);
  let y = Math.round(alvo.centro.y);
  let onde = alvo.onde;
  if (aVista) {
    await desenharCursor(depurador, x, y, 1, 1);
    await aguardar(PAUSA_CURSOR_MS);
  }
  const agora = await caixaDoPedido(depurador, params);
  if (!agora.erro && agora.centro) {
    const novoX = Math.round(agora.centro.x);
    const novoY = Math.round(agora.centro.y);
    onde = agora.onde || onde;
    if (novoX !== x || novoY !== y) {
      x = novoX;
      y = novoY;
      if (aVista) await desenharCursor(depurador, x, y, 1, 1);
    }
    if (seletor && agora.tapado_por && agora.tapado_por.fora_da_janela) {
      await enquadrarAlvo(depurador, seletor);
      await aguardar(140);
      const deNovo = await caixaDoPedido(depurador, params);
      if (!deNovo.erro && deNovo.centro) {
        const nx = Math.round(deNovo.centro.x);
        const ny = Math.round(deNovo.centro.y);
        onde = deNovo.onde || onde;
        if (nx !== x || ny !== y) {
          x = nx;
          y = ny;
          if (aVista) await desenharCursor(depurador, x, y, 1, 1);
        }
        agora.pintado = deNovo.pintado;
        agora.tapado_por = deNovo.tapado_por;
      }
    }
    if (seletor && agora.pintado === false) {
      return { ok: false, erro: mensagemInvisivel(onde), x: x, y: y, onde: onde };
    }
    if (seletor && agora.tapado_por) {
      if (aVista) {
        await desenharCursor(depurador, x, y, 1, 0.55);
        apagarCursor(depurador, x, y);
      }
      return {
        ok: false,
        erro: mensagemTapado(onde, agora.tapado_por),
        x: x,
        y: y,
        onde: onde,
        tapado_por: agora.tapado_por
      };
    }
  }
  await dispararClique(depurador, x, y, botao);
  if (aVista) {
    await desenharCursor(depurador, x, y, 1, 0.55);
    apagarCursor(depurador, x, y);
  }
  let efeito = await efeitoDoGesto(depurador, marca, seletor);
  let via = 'real';
  if (seletor && semReacao(efeito)) {
    await aguardar(ESPERA_REPETICAO_MS);
    efeito = await efeitoDoGesto(depurador, marca, seletor);
    if (semReacao(efeito)) {
      const porJs = await cliquePorJs(depurador, seletor, x, y);
      if (porJs && porJs.ok) {
        via = 'js';
        await aguardar(ESPERA_EFEITO_MS);
        efeito = await efeitoDoGesto(depurador, marca, seletor);
        efeito.js = true;
      }
    }
    if (semReacao(efeito) && params.repetir === true) {
      await dispararClique(depurador, x, y, botao);
      efeito = await efeitoDoGesto(depurador, marca, seletor);
      efeito.repetido = true;
    } else if (semReacao(efeito)) {
      efeito.esperou = true;
    }
  }
  return {
    ok: true, x: x, y: y, onde: onde, cursor: aVista, via: via,
    efeito: Object.assign(efeito, { repetido: Boolean(efeito.repetido) })
  };
}

async function acaoArrastar(view, params) {
  await esperarAVista(view, ESPERA_VISTA_MS);
  const pontos = pontosDoArrasto(params);
  if (!pontos) {
    return {
      ok: false,
      erro: 'Indique dois ou mais pontos em "ponto" ("x1,y1 x2,y2 ...") nas coordenadas da janela do preview.'
    };
  }
  const depurador = depuradorDe(view);
  if (!depurador) return { ok: false, erro: 'A pagina do preview nao esta a falar com o depurador.' };
  const botao = String(params.botao || 'left').toLowerCase();
  const aVista = cursorAVista(view);
  const marca = await marcarGesto(depurador, '');
  if (aVista) {
    await desenharCursor(depurador, pontos[0][0], pontos[0][1], 1, 1);
    await aguardar(PAUSA_CURSOR_MS);
  }
  const humano = params.humano === true || params.humano === 'true';
  const caminho = humano && pontos.length === 2 ? caminhoHumano(pontos[0], pontos[1]) : pontos;
  const fim = await dispararArrasto(
    depurador,
    caminho,
    botao,
    aVista ? (ponto) => desenharCursor(depurador, ponto[0], ponto[1], 1, 1) : null,
    humano
  );
  if (aVista) {
    await desenharCursor(depurador, fim.x, fim.y, 1, 0.55);
    apagarCursor(depurador, fim.x, fim.y);
  }
  return {
    ok: true, x: fim.x, y: fim.y, de: caminho[0], pontos: caminho.length, movimentos: fim.passos,
    humano: humano, cursor: aVista, efeito: await efeitoDoGesto(depurador, marca, '')
  };
}

async function acaoRoda(view, params) {
  await esperarAVista(view, ESPERA_VISTA_MS);
  const pronto = await prepararAlvo(view, params);
  if (pronto.erro) return { ok: false, erro: pronto.erro };
  const depurador = pronto.depurador;
  const alvo = pronto.alvo;
  if (!alvo.centro) {
    return { ok: false, erro: 'Indique "ponto" x,y (ou um "seletor") por cima de onde a roda deve girar.' };
  }
  const pedido = Number(params.delta);
  const delta = Number.isFinite(pedido) && pedido !== 0 ? Math.round(pedido) : NOTCHES_PADRAO_DA_RODA;
  const x = Math.round(alvo.centro.x);
  const y = Math.round(alvo.centro.y);
  const seletor = String(params.seletor || '').trim();
  const aVista = cursorAVista(view);
  const marca = await marcarGesto(depurador, seletor);
  if (aVista) {
    await desenharCursor(depurador, x, y, 1, 1);
    await aguardar(PAUSA_CURSOR_MS);
  }
  await dispararRoda(depurador, x, y, delta);
  if (aVista) {
    await desenharCursor(depurador, x, y, 1, 0.55);
    apagarCursor(depurador, x, y);
  }
  return {
    ok: true, x: x, y: y, onde: alvo.onde, delta: delta, cursor: aVista,
    efeito: await efeitoDoGesto(depurador, marca, seletor)
  };
}

async function acaoEscrever(view, params) {
  await esperarAVista(view, ESPERA_VISTA_MS);
  const depurador = depuradorDe(view);
  if (!depurador) return { ok: false, erro: 'A pagina do preview nao esta a falar com o depurador.' };
  const seletor = String(params.seletor || '').trim();
  const marca = await marcarGesto(depurador, seletor);
  const aVista = cursorAVista(view);
  let pontoDoCursor = null;
  let jaSelecionado = false;
  if (seletor) {
    const expressao = SNIPPET_FOCAR + '(' + JSON.stringify({ seletor: seletor, limpar: !!params.limpar }) + ')';
    const foco = await avaliarNaPagina(depurador, expressao);
    if (foco.erro) return { ok: false, erro: foco.erro };
    if (!foco.valor || !foco.valor.ok) {
      return { ok: false, erro: (foco.valor && foco.valor.erro) || 'Nao consegui focar o campo.' };
    }
    if (foco.valor.focado === false) {
      return { ok: false, erro: 'O alvo ' + seletor + ' existe mas recusou o foco; escrever agora iria para o elemento em foco. Aponte a um campo visivel.' };
    }
    const vizinho = await caixaDoPedido(depurador, params);
    if (!vizinho.erro && vizinho.tapado_por) {
      return {
        ok: false,
        erro: mensagemTapado(vizinho.onde || seletor, vizinho.tapado_por),
        escrito: 0,
        onde: vizinho.onde || seletor,
        tapado_por: vizinho.tapado_por
      };
    }
    jaSelecionado = foco.valor.selecionou === true;
    const centro = foco.valor.centro || null;
    if (aVista && centro) {
      pontoDoCursor = centro;
      await desenharCursor(depurador, centro.x, centro.y, 1, 1);
      await aguardar(PAUSA_CURSOR_MS);
    }
  }
  if (!seletor) {
    const alvo = await avaliarNaPagina(depurador, SNIPPET_CAMPO_FOCADO);
    if (!alvo.erro && alvo.valor && !alvo.valor.ok) {
      return {
        ok: false,
        erro: (alvo.valor.erro || 'Nao ha nenhum campo de texto em foco.') +
          ' Passe o campo em "seletor" (ou clique nele antes) - escrever agora ia para o vazio.',
        escrito: 0
      };
    }
  }
  const texto = String(params.texto == null ? '' : params.texto);
  if (params.limpar && !jaSelecionado) await selecionarTudo(depurador);
  if (texto) {
    await enviarComando(depurador, 'Input.insertText', { text: texto });
  } else if (seletor && params.limpar) {
    await premirTecla(depurador, 'Delete');
  }
  let conferencia = null;
  if (texto && seletor) {
    const expressaoConferir = SNIPPET_CONFERIR_ESCRITA + '(' + JSON.stringify({ seletor: seletor, texto: texto }) + ')';
    const lido = await avaliarNaPagina(depurador, expressaoConferir);
    if (!lido.erro && lido.valor) conferencia = lido.valor;
  }
  if (pontoDoCursor) {
    setTimeout(() => { desenharCursor(depurador, pontoDoCursor.x, pontoDoCursor.y, 0, 1); }, 240);
  }
  return { ok: true, escrito: texto.length, onde: seletor, cursor: aVista, conferencia: conferencia, efeito: await efeitoDoGesto(depurador, marca, seletor) };
}

function baseDaTecla(nome) {
  const espec = TECLAS[nome];
  return {
    espec,
    base: {
      key: espec.key,
      code: espec.code,
      windowsVirtualKeyCode: espec.vk,
      nativeVirtualKeyCode: espec.vk
    }
  };
}

async function premirTecla(depurador, nome, manter) {
  const { espec, base } = baseDaTecla(nome);
  await enviarComando(depurador, 'Input.dispatchKeyEvent', Object.assign({ type: 'rawKeyDown' }, base));
  if (espec.texto && !manter) {
    await enviarComando(depurador, 'Input.dispatchKeyEvent', Object.assign({ type: 'char' }, base, { text: espec.texto, unmodifiedText: espec.texto }));
  }
  if (manter) return true;
  await enviarComando(depurador, 'Input.dispatchKeyEvent', Object.assign({ type: 'keyUp' }, base));
  return true;
}

async function soltarTecla(depurador, nome) {
  const { base } = baseDaTecla(nome);
  await enviarComando(depurador, 'Input.dispatchKeyEvent', Object.assign({ type: 'keyUp' }, base));
  return true;
}

async function selecionarTudo(depurador) {
  const base = {
    key: 'a',
    code: 'KeyA',
    windowsVirtualKeyCode: 65,
    nativeVirtualKeyCode: 65,
    modifiers: 2
  };
  await enviarComando(depurador, 'Input.dispatchKeyEvent', Object.assign({ type: 'rawKeyDown', commands: ['selectAll'] }, base));
  await enviarComando(depurador, 'Input.dispatchKeyEvent', Object.assign({ type: 'keyUp' }, base));
  return true;
}

async function acaoTeclar(view, params) {
  await esperarAVista(view, ESPERA_VISTA_MS);
  const depurador = depuradorDe(view);
  if (!depurador) return { ok: false, erro: 'A pagina do preview nao esta a falar com o depurador.' };
  const pedido = String(params.tecla || '').trim();
  const nome = Object.keys(TECLAS).find((t) => t.toLowerCase() === pedido.toLowerCase());
  if (!nome) {
    return { ok: false, erro: 'Tecla nao suportada: ' + pedido + '. Disponiveis: ' + Object.keys(TECLAS).join(', ') + '.' };
  }
  const marca = await marcarGesto(depurador, '');
  const manter = params.manter === true || params.manter === '1' || params.manter === 'true';
  await premirTecla(depurador, nome, manter);
  return {
    ok: true,
    tecla: nome,
    mantida: manter,
    efeito: manter ? {} : await efeitoDoGesto(depurador, marca, '')
  };
}

async function acaoLargar(view, params) {
  await esperarAVista(view, ESPERA_VISTA_MS);
  const depurador = depuradorDe(view);
  if (!depurador) return { ok: false, erro: 'A pagina do preview nao esta a falar com o depurador.' };
  const pedido = String(params.tecla || '').trim();
  const nome = Object.keys(TECLAS).find((t) => t.toLowerCase() === pedido.toLowerCase());
  if (!nome) {
    return { ok: false, erro: 'Tecla nao suportada: ' + pedido + '. Disponiveis: ' + Object.keys(TECLAS).join(', ') + '.' };
  }
  const marca = await marcarGesto(depurador, '');
  await soltarTecla(depurador, nome);
  return { ok: true, tecla: nome, efeito: await efeitoDoGesto(depurador, marca, '') };
}

async function modulosDaPagina(depurador) {
  const resposta = await avaliarNaPagina(depurador,
    "(function () {"
    + " var saida = [];"
    + " var registos = performance.getEntriesByType('resource') || [];"
    + " for (var i = 0; i < registos.length; i++) {"
    + "  var nome = String(registos[i].name || '');"
    + "  if (!/\\.(js|mjs|css)(\\?|#|$)/i.test(nome)) continue;"
    + "  saida.push({"
    + "   ficheiro: nome.split('/').pop(),"
    + "   do_cache: registos[i].transferSize === 0 && registos[i].decodedBodySize > 0,"
    + "   bytes: registos[i].decodedBodySize || 0"
    + "  });"
    + " }"
    + " return saida;"
    + "})()"
  ).catch(() => null);
  if (!resposta || resposta.erro || !Array.isArray(resposta.valor)) return null;
  return resposta.valor;
}

async function acaoRecarregar(view) {
  const depurador = depuradorDe(view);
  if (!depurador) return { ok: false, erro: 'A pagina do preview nao esta a falar com o depurador.' };
  const url = view.webContents.getURL();
  await enviarComando(depurador, 'Network.setCacheDisabled', { cacheDisabled: true }).catch(() => {});
  await enviarComando(depurador, 'Page.reload', { ignoreCache: true });
  const limite = Date.now() + ESPERA_RECARGA_MS;
  let pronto = false;
  while (Date.now() < limite) {
    await aguardar(120);
    let completo = false;
    try {
      completo = await avaliarNaPagina(depurador, "document.readyState === 'complete'");
    } catch (e) {
      completo = false;
    }
    if (completo === true) {
      pronto = true;
      break;
    }
  }
  await aguardar(160);
  const modulos = await modulosDaPagina(depurador);
  await enviarComando(depurador, 'Network.setCacheDisabled', { cacheDisabled: false }).catch(() => {});
  return { ok: true, url: url, pronto: pronto, modulos: modulos };
}

const SNIPPET_ESCOLHER_CAMPO_DE_FICHEIRO = `(function (seletor, ext) {
  var lista = Array.prototype.slice.call(document.querySelectorAll(seletor));
  if (!lista.length) { window.__axioCampoDeFicheiro = null; return { total: 0 }; }
  var info = lista.map(function (el, i) {
    var r = el.getBoundingClientRect();
    var estilo = getComputedStyle(el);
    var visivel = r.width > 0 && r.height > 0 && estilo.visibility !== 'hidden' && estilo.display !== 'none';
    var caixa = el.closest ? el.closest('[role="dialog"], dialog, [aria-modal="true"]') : null;
    var aceita = String(el.getAttribute('accept') || '').toLowerCase();
    var nota = 0;
    if (caixa) nota += 8;
    if (visivel) nota += 2;
    if (!el.disabled) nota += 1;
    if (aceita && ext && aceita.indexOf(ext) >= 0) nota += 6;
    else if (!aceita) nota += 1;
    nota += i / 1000;
    return { el: el, i: i, aceita: aceita, visivel: visivel, dialogo: !!caixa, nota: nota };
  });
  info.sort(function (a, b) { return b.nota - a.nota; });
  window.__axioCampoDeFicheiro = info[0].el;
  return {
    total: info.length,
    indice: info[0].i,
    aceita: info[0].aceita,
    visivel: info[0].visivel,
    dialogo: info[0].dialogo,
    outros: info.slice(1, 6).map(function (x) { return { i: x.i, aceita: x.aceita, visivel: x.visivel, dialogo: x.dialogo }; })
  };
})`;

async function acaoFicheiro(view, params) {
  const caminho = String(params.caminho || '').trim();
  if (!caminho) return { ok: false, erro: 'Indique o caminho do ficheiro a colocar no campo.' };
  if (!fs.existsSync(caminho)) return { ok: false, erro: 'Nao existe nenhum ficheiro em ' + caminho };
  const depurador = depuradorDe(view);
  if (!depurador) return { ok: false, erro: 'A pagina do preview nao esta a falar com o depurador.' };
  const seletor = String(params.seletor || '').trim() || 'input[type=file]';
  const wc = view.webContents;
  const pendente = escolhedores.get(wc);
  escolhedores.delete(wc);
  let campo = null;
  try {
    if (pendente) {
      await enviarComando(depurador, 'DOM.setFileInputFiles', { files: [caminho], backendNodeId: pendente });
    } else {
      const ultimo = String(caminho).split(/[\\/]/).pop() || '';
      const ponto = ultimo.lastIndexOf('.');
      const ext = ponto > 0 ? ultimo.slice(ponto + 1).toLowerCase() : '';
      const escolha = await enviarComando(depurador, 'Runtime.evaluate', {
        expression: SNIPPET_ESCOLHER_CAMPO_DE_FICHEIRO + '(' + JSON.stringify(seletor) + ', ' + JSON.stringify(ext) + ')',
        returnByValue: true
      });
      campo = escolha && escolha.result && escolha.result.value;
      if (!campo || !campo.total) {
        return { ok: false, erro: 'Nao ha nenhum campo de ficheiro na pagina com o seletor ' + seletor + '.' };
      }
      const alvo = await enviarComando(depurador, 'Runtime.evaluate', {
        expression: 'window.__axioCampoDeFicheiro',
        returnByValue: false
      });
      const objectId = alvo && alvo.result && alvo.result.objectId;
      if (!objectId) {
        return { ok: false, erro: 'Nao consegui pegar o campo de ficheiro ' + seletor + ' da pagina.' };
      }
      await enviarComando(depurador, 'DOM.setFileInputFiles', { files: [caminho], objectId: objectId });
    }
  } catch (e) {
    return { ok: false, erro: 'O campo recusou o ficheiro: ' + String(e && e.message ? e.message : e) };
  }
  return { ok: true, ficheiro: caminho, seletor: seletor, do_escolhedor: !!pendente, campo: campo };
}

const SNIPPET_CENA3D = `(function (p) {
  var saida = {
    crossOriginIsolated: !!window.crossOriginIsolated,
    sharedArrayBuffer: typeof SharedArrayBuffer !== 'undefined',
    origem: location.origin,
    three: typeof window.__THREE__ !== 'undefined' ? window.__THREE__ : '',
    canvases: [], renderer: null, camera: null, cena: null
  };
  var vistos = new Set();
  var fila = [[window, 0]];
  var passos = 0;
  var renderer = null, cena = null, camera = null;
  while (fila.length && passos < 9000) {
    var par = fila.shift();
    var obj = par[0];
    var prof = par[1];
    passos += 1;
    if (!obj || typeof obj !== 'object' || vistos.has(obj) || prof > 3) continue;
    vistos.add(obj);
    try {
      if (!renderer && obj.domElement && obj.info && obj.info.render && typeof obj.render === 'function') renderer = obj;
      if (!cena && obj.isScene && Array.isArray(obj.children)) cena = obj;
      if (!camera && obj.isCamera) camera = obj;
    } catch (e) {}
    var chaves = [];
    try { chaves = Object.keys(obj); } catch (e) { chaves = []; }
    for (var i = 0; i < chaves.length; i += 1) {
      var k = chaves[i];
      if (k === 'window' || k === 'self' || k === 'document' || k === 'parent' || k === 'top') continue;
      var v = null;
      try { v = obj[k]; } catch (e) { continue; }
      if (v && typeof v === 'object') fila.push([v, prof + 1]);
    }
  }
  var lista = document.querySelectorAll('canvas');
  for (var c = 0; c < lista.length; c += 1) {
    var tela = lista[c];
    var gl = null;
    try { gl = tela.getContext('webgl2') || tela.getContext('webgl'); } catch (e) { gl = null; }
    saida.canvases.push({
      largura: tela.width,
      altura: tela.height,
      css: [tela.clientWidth, tela.clientHeight],
      contexto: gl ? (typeof WebGL2RenderingContext !== 'undefined' && gl instanceof WebGL2RenderingContext ? 'webgl2' : 'webgl') : 'nenhum',
      perdido: gl ? gl.isContextLost() : null
    });
  }
  if (renderer) {
    var info = renderer.info || {};
    var render = info.render || {};
    var memoria = info.memory || {};
    var medida = { width: 0, height: 0, set: function (w, h) { this.width = w; this.height = h; return this; } };
    try { if (renderer.getSize) renderer.getSize(medida); } catch (e) {}
    saida.renderer = {
      chamadas: render.calls || 0,
      triangulos: render.triangles || 0,
      pontos: render.points || 0,
      linhas: render.lines || 0,
      geometrias: memoria.geometries || 0,
      texturas: memoria.textures || 0,
      pixelRatio: renderer.getPixelRatio ? renderer.getPixelRatio() : null,
      tamanho: [Math.round(medida.width), Math.round(medida.height)]
    };
  }
  if (camera) {
    saida.camera = { tipo: camera.type, near: camera.near, far: camera.far, fov: camera.fov || null };
  }
  if (cena) {
    var malhas = [];
    var andar = function (no) {
      if (!no) return;
      if (no.isMesh || no.isPoints || no.isLine) {
        var g = no.geometry || {};
        var dr = g.drawRange || {};
        var atributos = [];
        if (g.attributes) {
          Object.keys(g.attributes).forEach(function (n) {
            var a = g.attributes[n];
            atributos.push(n + ' ' + a.count + 'x' + a.itemSize);
          });
        }
        var caixa = null;
        try {
          if (!g.boundingBox && g.computeBoundingBox) g.computeBoundingBox();
          if (g.boundingBox) {
            caixa = [
              g.boundingBox.min.toArray().map(function (n) { return +n.toFixed(3); }),
              g.boundingBox.max.toArray().map(function (n) { return +n.toFixed(3); })
            ];
          }
        } catch (e) {}
        malhas.push({
          nome: no.name || '',
          tipo: no.type,
          visivel: no.visible !== false,
          drawRange: { inicio: dr.start || 0, contagem: dr.count === undefined || dr.count === Infinity ? 'tudo' : dr.count },
          indices: g.index ? g.index.count : null,
          atributos: atributos,
          caixa: caixa,
          material: no.material ? (no.material.type || '') : '',
          frustum: no.frustumCulled !== false
        });
        return;
      }
      var filhos = no.children || [];
      for (var f = 0; f < filhos.length; f += 1) andar(filhos[f]);
    };
    andar(cena);
    saida.cena = {
      nome: cena.name || '',
      filhos: (cena.children || []).length,
      totalMalhas: malhas.length,
      malhas: malhas.slice(0, Math.max(1, Math.min(Number(p.limite) || 20, 80)))
    };
  }
  if (!renderer && !cena) {
    saida.aviso = 'Nenhum renderer nem cena three.js alcancavel a partir de window - a aplicacao guarda-os dentro de um modulo ES. Os canvases a frente continuam medidos; para o resto exponha-os em window (ex: window.__axioCena = { renderer, scene, camera }).';
  }
  return saida;
})`;

async function acaoCena3d(view, params) {
  const depurador = depuradorDe(view);
  if (!depurador) return { ok: false, erro: 'A pagina do preview nao esta a falar com o depurador.' };
  const resposta = await avaliarNaPagina(
    depurador,
    SNIPPET_CENA3D + '(' + JSON.stringify({ limite: Number(params.limite) || 20 }) + ')'
  );
  if (resposta.erro) return { ok: false, erro: resposta.erro };
  const valor = resposta.valor;
  if (!valor || typeof valor !== 'object') {
    return { ok: false, erro: 'A pagina nao devolveu um retrato da cena.' };
  }
  return Object.assign({ ok: true }, valor);
}

const ACOES = {
  estado: (view) => acaoEstado(view),
  cena3d: (view, params) => acaoCena3d(view, params),
  consola: (view, params) => acaoConsola(view, params),
  rede: (view, params) => acaoRede(view, params),
  elemento: (view, params) => acaoElemento(view, params),
  mapa: (view, params) => acaoMapa(view, params),
  avaliar: (view, params) => acaoAvaliar(view, params),
  estilo: (view, params) => acaoEstilo(view, params),
  canvas: (view, params) => acaoCanvas(view, params),
  quadros: (view, params) => acaoQuadros(view, params),
  print: (view, params) => acaoPrint(view, params),
  clicar: (view, params) => acaoClicar(view, params),
  arrastar: (view, params) => acaoArrastar(view, params),
  roda: (view, params) => acaoRoda(view, params),
  escrever: (view, params) => acaoEscrever(view, params),
  teclar: (view, params) => acaoTeclar(view, params),
  largar: (view, params) => acaoLargar(view, params),
  recarregar: (view) => acaoRecarregar(view),
  ficheiro: (view, params) => acaoFicheiro(view, params)
};

function responder(res, status, dados) {
  const corpo = Buffer.from(JSON.stringify(dados), 'utf8');
  res.writeHead(status, {
    'Content-Type': 'application/json; charset=utf-8',
    'Content-Length': corpo.length,
    'Cache-Control': 'no-store'
  });
  res.end(corpo);
}

function tratarPedido(req, res) {
  const remoto = (req.socket && req.socket.remoteAddress) || '';
  const deCasa = remoto === '127.0.0.1' || remoto === '::1' || remoto === '::ffff:127.0.0.1';
  if (!deCasa) return responder(res, 403, { ok: false, erro: 'Origem nao permitida.' });
  if (req.method !== 'POST' || !String(req.url || '').startsWith(ROTA)) {
    return responder(res, 404, { ok: false, erro: 'Rota desconhecida.' });
  }
  if (req.headers['x-axio-token'] !== TOKEN) {
    return responder(res, 401, { ok: false, erro: 'Token invalido.' });
  }
  let corpo = '';
  let excedeu = false;
  req.on('data', (pedaco) => {
    if (excedeu) return;
    corpo += pedaco;
    if (corpo.length > TETO_CORPO_BYTES) {
      excedeu = true;
      corpo = '';
    }
  });
  req.on('error', () => responder(res, 400, { ok: false, erro: 'Pedido interrompido.' }));
  req.on('end', async () => {
    if (excedeu) return responder(res, 413, { ok: false, erro: 'Pedido grande demais.' });
    let dados = null;
    try {
      dados = JSON.parse(corpo || '{}');
    } catch (e) {
      return responder(res, 400, { ok: false, erro: 'JSON invalido no corpo do pedido.' });
    }
    const resultado = await executar(dados);
    responder(res, 200, resultado);
  });
}

async function executar(dados) {
  const acao = String((dados && dados.acao) || '').trim();
  const params = (dados && dados.params) || {};
  const naJanela = String((dados && dados.tela) || '').trim().toLowerCase() === 'janela';
  const tabela = Object.assign({}, ACOES, acoesDeFora);
  const escolhida = tabela[acao];
  if (!escolhida) {
    return { ok: false, erro: 'Acao desconhecida: ' + acao, acoes: Object.keys(tabela) };
  }
  if (naJanela && SO_PREVIEW.has(acao)) {
    return { ok: false, erro: 'A acao ' + acao + ' so existe no preview - na janela do Axio nao se aplica.' };
  }
  try {
    const view = naJanela ? obterJanela() : obterPreview(params.area);
    if (!view && !SEM_PAGINA.has(acao)) {
      return {
        ok: false,
        sem_pagina: true,
        erro: naJanela
          ? 'A janela do Axio nao esta a responder (fechada, minimizada ou a recarregar).'
          : 'Nao ha pagina no preview. Carregue um endereco ou um ficheiro primeiro.'
      };
    }
    if (aoUsar && !naJanela && !SEM_AVISO_DE_USO.has(acao)) {
      try { aoUsar(acao, ACOES_QUE_AGEM.has(acao), String(params.area || '')); } catch (e) {}
    }
    if (naJanela && view) prepararDepurador(view, acao !== 'ficheiro');
    const emulacao = await ligarViewport(view, naJanela, acao, params);
    try {
      const resultado = await escolhida(view, params);
      if (resultado && typeof resultado === 'object') {
        if (!resultado.alvo) {
          resultado.alvo = identidadeDaView(view);
          if (naJanela && resultado.alvo) resultado.alvo.aba = 'janela do Axio';
        }
        if (emulacao) {
          resultado.viewport = {
            largura: emulacao.largura,
            altura: emulacao.altura,
            pedida: emulacao.pedida,
            mobile: emulacao.mobile
          };
        }
      }
      return resultado;
    } finally {
      await desligarViewport(emulacao);
    }
  } catch (e) {
    return { ok: false, erro: 'Falha na acao ' + acao + ': ' + (e && e.message ? e.message : String(e)) };
  }
}

function iniciarPonte(opcoes, aoPronto) {
  obterPreview = (opcoes && opcoes.obterPreview) || (() => null);
  obterJanela = (opcoes && opcoes.obterJanela) || (() => null);
  acoesDeFora = (opcoes && opcoes.acoesDeFora) || {};
  revelarParaCaptura = (opcoes && opcoes.revelarParaCaptura) || null;
  esconderDepoisDaCaptura = (opcoes && opcoes.esconderDepoisDaCaptura) || null;
  aoUsar = (opcoes && opcoes.aoUsar) || null;
  aoInspecionar = (opcoes && opcoes.aoInspecionar) || null;
  servidor = http.createServer(tratarPedido);
  servidor.on('error', () => {
    porta = 0;
    if (aoPronto) aoPronto(0, '');
  });
  servidor.listen(0, '127.0.0.1', () => {
    porta = servidor.address().port;
    if (aoPronto) aoPronto(porta, TOKEN);
  });
}

function pararPonte() {
  if (!servidor) return;
  try { servidor.close(); } catch (e) {}
  servidor = null;
  porta = 0;
}

module.exports = {
  iniciarPonte,
  pararPonte,
  prepararDepurador,
  instalarShimDeRaf,
  garantirShimNoDocumento,
  depuradorDe,
  inspecionarPreview,
  limparConsola,
  TECLAS,
  ACOES
};
