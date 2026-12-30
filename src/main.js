process.env.ELECTRON_NO_ATTACH_CONSOLE = 'true';

const _avisoDoElectron = process.emitWarning.bind(process);
process.emitWarning = function (aviso, ...resto) {
  const texto = typeof aviso === 'string' ? aviso : (aviso && aviso.message) || '';
  if (/Failed to load URL/.test(texto)) return;
  return _avisoDoElectron(aviso, ...resto);
};

const { app, BrowserWindow, WebContentsView, ipcMain, dialog, shell, Menu, session, webContents: apiWebContents } = require('electron');
const path = require('path');
const fs = require('fs');
const { spawn, execFile, execFileSync } = require('child_process');
const http = require('http');
const { iniciarPonte, pararPonte, prepararDepurador, instalarShimDeRaf, garantirShimNoDocumento, inspecionarPreview } = require('./preview-cdp');
const overlayDosAgentes = require('./overlay');

app.commandLine.appendSwitch('log-level', '3');
app.commandLine.appendSwitch('disable-logging');
process.env.ELECTRON_DISABLE_SECURITY_WARNINGS = 'true';

app.commandLine.appendSwitch('enable-gpu-rasterization');
app.commandLine.appendSwitch('enable-zero-copy');
app.commandLine.appendSwitch('ignore-gpu-blocklist');
app.commandLine.appendSwitch('force_high_performance_gpu');
app.commandLine.appendSwitch('enable-native-gpu-memory-buffers');
app.commandLine.appendSwitch('enable-features', 'UseSkiaRenderer,CanvasOopRasterization');
app.commandLine.appendSwitch('js-flags', '--max-old-space-size=4096');
app.commandLine.appendSwitch('high-dpi-support', '1');
app.commandLine.appendSwitch('disable-renderer-backgrounding');
app.commandLine.appendSwitch('disable-background-timer-throttling');
app.commandLine.appendSwitch('disable-backgrounding-occluded-windows');
app.commandLine.appendSwitch('disable-features', 'CalculateNativeWinOcclusion');

const ENDERECO_DA_APP = 'http://127.0.0.1:5000/';
const ESPERA_MAXIMA_DO_SERVIDOR = 600000;
const PRAZO_DO_REINICIO = 45000;
const TEMPO_DO_COMANDO = 4000;
let mainWindow;
let flaskProcess;
let esperaEmCurso = false;
let temaAtual = 'dark';
let inspectAtivo = false;
let asanAtivo = false;
let plataformaDoBuild = '';
let plataformasDoBuild = [];
let quitting = false;
let flaskRestarts = 0;
let reiniciandoBackend = false;
let quedasDoDesenho = { instantes: [] };
const previewViews = new Map();
const previewAtiva = new Map();
let previewVisivel = false;
let previewFerramentas = false;
let previewLimites = null;
let previewAncora = null;
let ultimoTecladoDaPagina = 0;
let pontePorta = 0;
let ponteToken = '';
let zoomDaInterface = 1;
let raciocinioView = null;
let raciocinioRecolhido = true;
let raciocinioLargo = false;
let raciocinioBuffer = [];
let raciocinioOcioso = null;
let raciocinioSaidaEm = null;
let raciocinioAnimando = null;
let raciocinioPronto = false;
let raciocinioSaindo = false;
let raciocinioQuerido = false;
let raciocinioEmTurno = false;
let raciocinioRevelado = false;
let raciocinioArea = 'principal';
const raciocinioAreas = new Map();
const PASTA_DO_RACIOCINIO = path.join(__dirname, '..', 'data', 'raciocinio');
const ARRANQUE_DO_PROCESSO = Date.now() - Math.round(process.uptime() * 1000);
const FICHEIROS_DO_PROCESSO = [
  __filename,
  path.join(__dirname, 'preview-cdp.js'),
  path.join(__dirname, 'overlay.js'),
  path.join(__dirname, 'frontend', 'js', 'raciocinio_preload.js')
];
let raciocinioGravarEm = null;
const ALTURA_DA_BARRA_DE_TITULO = 32;
const FADE_DA_TELA_DE_ESPERA = 320;
const CAMINHO_SETTINGS = path.join(__dirname, '..', 'data', 'settings.json');
const ZOOM_MINIMO = 0.5;
const ZOOM_MAXIMO = 2;
const PASSOS_DE_ZOOM = [0.5, 0.67, 0.75, 0.8, 0.9, 1, 1.1, 1.25, 1.5, 1.75, 2];
const RACIOCINIO_LARGURA = 380;
const RACIOCINIO_ALTURA = 200;
const RACIOCINIO_LARGURA_MAX = 760;
const RACIOCINIO_ALTURA_MAX = 420;
const RACIOCINIO_JANELA_REF_LARGURA = 1400;
const RACIOCINIO_JANELA_REF_ALTURA = 900;
const RACIOCINIO_FRACAO_MAX = 0.72;
const RACIOCINIO_FRACAO_ALTA = 0.88;
const RACIOCINIO_ALTURA_LARGA = 540;
const RACIOCINIO_LARGURA_RECOLHIDA = 200;
const RACIOCINIO_ALTURA_RECOLHIDA = 38;
const RACIOCINIO_MARGEM_FUNDO = 16;
const RACIOCINIO_PAD_LATERAL = 16;
const RACIOCINIO_RAIO_JANELA = 12;
const RACIOCINIO_SAIDA_MS = 200;
const RACIOCINIO_CAIXA_MS = 250;
const RACIOCINIO_MOVIMENTO_MS = 160;
const RACIOCINIO_SALTO_PX = 40;
const RACIOCINIO_QUADRO_MS = 8;
const RACIOCINIO_FUNDO = '#1e1e1e';
const RACIOCINIO_MEMORIA = 80;
const RACIOCINIO_OCIOSO_MS = 300000;

function createWindow() {
  mainWindow = new BrowserWindow({
    width: 1400,
    height: 900,
    icon: path.join(__dirname, '..', 'data', 'icons', 'icon.ico'),
    titleBarStyle: 'hidden',
    titleBarOverlay: {
      color: '#1e1e1e',
      symbolColor: '#d6d8dc',
      height: ALTURA_DA_BARRA_DE_TITULO
    },
    webPreferences: {
      nodeIntegration: true,
      contextIsolation: false,
      backgroundThrottling: false,
      spellcheck: false
    },
    backgroundColor: '#1e1e1e'
  });

  mainWindow.setMenuBarVisibility(false);
  zoomDaInterface = lerZoomPersistido();
  mainWindow.webContents.setZoomFactor(zoomDaInterface);
  mainWindow.webContents.on('did-finish-load', () => {
    if (mainWindow && !mainWindow.isDestroyed()) mainWindow.webContents.setZoomFactor(zoomDaInterface);
    descartarRaciocinioView();
  });
  mainWindow.loadURL(paginaDeEspera());

  mainWindow.webContents.on('did-fail-load', (event, errorCode, errorDescription, validatedURL) => {
    if (errorDescription !== 'ERR_CONNECTION_REFUSED') return;
    if (typeof validatedURL === 'string' && validatedURL.indexOf('data:') === 0) return;
    if (mainWindow && !mainWindow.isDestroyed()) mainWindow.loadURL(paginaDeEspera());
    esperarServidorECarregar();
  });

  mainWindow.webContents.on('render-process-gone', (_evento, detalhes) => {
    if (!mainWindow || mainWindow.isDestroyed()) return;
    const agora = Date.now();
    quedasDoDesenho.instantes = quedasDoDesenho.instantes.filter((t) => agora - t < 60000);
    quedasDoDesenho.instantes.push(agora);
    const motivo = (detalhes && detalhes.reason) || 'desconhecido';
    if (quedasDoDesenho.instantes.length > 3) {
      console.log('[main] o desenho da janela caiu ' + quedasDoDesenho.instantes.length + ' vezes num minuto (' + motivo + ') - a parar de recarregar para nao entrar em ciclo.');
      return;
    }
    console.log('[main] o desenho da janela caiu (' + motivo + ') - a recarregar para nao ficar o ecra vazio.');
    setTimeout(() => {
      if (mainWindow && !mainWindow.isDestroyed()) mainWindow.webContents.reloadIgnoringCache();
    }, 400);
  });

  mainWindow.on('unresponsive', () => {
    if (!mainWindow || mainWindow.isDestroyed()) return;
    console.log('[main] a janela deixou de responder - a recarregar.');
    mainWindow.webContents.reloadIgnoringCache();
  });

  mainWindow.webContents.setWindowOpenHandler(({ url }) => {
    shell.openExternal(url);
    return { action: 'deny' };
  });

  const isMac = process.platform === 'darwin';
  mainWindow.webContents.on('before-input-event', (event, input) => {
    if (input.type !== 'keyDown') return;
    ultimoTecladoDaPagina = Date.now();
    const cmdOrCtrl = isMac ? input.meta : input.control;
    if (!cmdOrCtrl) return;
    if (input.shift || input.alt) return;
    if (input.key === 'v' || input.code === 'KeyV') {
      if (mainWindow && !mainWindow.isDestroyed()) {
        mainWindow.webContents.paste();
      }
      event.preventDefault();
    }
  });

  mainWindow.webContents.on('focus', () => {
    focoLegitimo = mainWindow.webContents;
  });

  mainWindow.webContents.on('blur', () => {
    if (Date.now() - ultimoTecladoDaPagina > 1500) return;
    reaverFocoDaPagina([80, 250]);
  });

  mainWindow.on('resize', () => acompanharGeometriaDaJanela());
  mainWindow.on('move', () => acompanharGeometriaDaJanela());
  mainWindow.on('resized', () => assentarGeometriaDaJanela());
  mainWindow.on('moved', () => assentarGeometriaDaJanela());
  mainWindow.on('maximize', () => assentarGeometriaDaJanela());
  mainWindow.on('unmaximize', () => assentarGeometriaDaJanela());
  mainWindow.on('restore', () => assentarGeometriaDaJanela());

  mainWindow.on('closed', function () {
    descartarPreviewView();
    descartarRaciocinioView();
    previewLimites = null;
    previewAncora = null;
    previewVisivel = false;
    mainWindow = null;
  });
}

function waitForFlask(url, cb, limite) {
  const teto = limite || ESPERA_MAXIMA_DO_SERVIDOR;
  const inicio = Date.now();
  let ultimoAviso = 0;
  const carregarNaMesma = () => {
    console.log('[main] O servidor nao ficou pronto; a carregar a janela mesmo assim.');
    cb();
  };
  const tryConnect = () => {
    const req = http.get(url, (res) => {
      res.resume();
      if (res.statusCode < 200 || res.statusCode >= 400) {
        setTimeout(tryConnect, 250);
        return;
      }
      flaskRestarts = 0;
      console.log(`[main] Servidor pronto em ${((Date.now() - inicio) / 1000).toFixed(1)}s -> ${url}`);
      cb();
    });
    req.on('error', () => {
      const decorrido = Date.now() - inicio;
      if (flaskRestarts > 5 && !flaskProcess && !reiniciandoBackend) {
        console.log('[main] O backend caiu e esgotou as reinicializacoes.');
        carregarNaMesma();
        return;
      }
      if (decorrido > teto) {
        carregarNaMesma();
        return;
      }
      if (decorrido - ultimoAviso >= 5000) {
        ultimoAviso = decorrido;
        console.log(`[main] Backend ainda a arrancar: a espera vai em ${(decorrido / 1000).toFixed(0)}s (nada e pedido ao servidor ate ele responder).`);
      }
      setTimeout(tryConnect, 250);
    });
    req.setTimeout(2000, () => {
      req.destroy();
    });
  };
  tryConnect();
}

function esperarServidorECarregar() {
  if (esperaEmCurso) return;
  esperaEmCurso = true;
  waitForFlask(ENDERECO_DA_APP, () => {
    if (!mainWindow || mainWindow.isDestroyed()) {
      esperaEmCurso = false;
      return;
    }
    mainWindow.webContents.executeJavaScript("document.documentElement.classList.add('saindo')").catch(() => {});
    setTimeout(() => {
      esperaEmCurso = false;
      if (mainWindow && !mainWindow.isDestroyed()) mainWindow.loadURL(ENDERECO_DA_APP);
    }, FADE_DA_TELA_DE_ESPERA);
  });
}

function paginaDeEspera() {
  const html = `<!doctype html>
<html lang="pt">
<head>
<meta charset="utf-8">
<style>
  html { margin: 0; height: 100%; background: #1e1e1e; overflow: hidden; }
  body { margin: 0; height: 100%; background: #1e1e1e; display: flex; align-items: center; justify-content: center; font-family: 'Segoe UI', system-ui, sans-serif; user-select: none; opacity: 1; transition: opacity ${FADE_DA_TELA_DE_ESPERA}ms ease; }
  html.saindo body { opacity: 0; }
  .caixa { display: flex; flex-direction: column; align-items: center; gap: 58px; }
  .bolha { position: relative; width: 58px; height: 58px; border-radius: 50%; }
  .bolha::before { content: ''; position: absolute; inset: -34px; border-radius: 50%; background: radial-gradient(circle at 50% 50%, rgba(202, 255, 82, .46) 0%, rgba(152, 212, 32, .28) 30%, rgba(120, 172, 18, .14) 52%, rgba(104, 148, 16, .05) 70%, rgba(104, 148, 16, 0) 84%); filter: blur(16px); animation: bolha-aura 3.4s ease-in-out infinite; }
  .bolha::after { content: ''; position: absolute; inset: -1px; border-radius: 50%; background: radial-gradient(circle at 50% 46%, rgba(226, 255, 158, .96) 0%, rgba(198, 250, 76, .93) 18%, rgba(166, 226, 38, .86) 34%, rgba(128, 184, 22, .70) 50%, rgba(106, 152, 16, .40) 68%, rgba(96, 138, 14, .13) 84%, rgba(96, 138, 14, 0) 100%); filter: blur(6px); animation: bolha-nucleo 3.4s ease-in-out infinite; }
  @keyframes bolha-nucleo { 0%, 100% { transform: scale(.97); } 50% { transform: scale(1.03); } }
  @keyframes bolha-aura { 0%, 100% { opacity: .60; transform: scale(.90); } 50% { opacity: 1; transform: scale(1.10); } }
  .texto { color: #e3e7de; font-size: 18px; font-weight: 700; letter-spacing: .5px; }
</style>
</head>
<body>
  <div class="caixa">
    <div class="bolha"></div>
    <div class="texto">A preparar o Axio...</div>
  </div>
</body>
</html>`;
  return 'data:text/html;charset=utf-8,' + encodeURIComponent(html);
}

function rodar(arquivo, argumentos, limite) {
  return new Promise((resolve) => {
    execFile(arquivo, argumentos, { timeout: limite || TEMPO_DO_COMANDO, windowsHide: true, maxBuffer: 16 * 1024 * 1024 }, (erro, stdout, stderr) => {
      resolve({ ok: !erro, saida: String(stdout || ''), recado: String(stderr || '') });
    });
  });
}

function rodarSync(arquivo, argumentos, limite) {
  try {
    const saida = execFileSync(arquivo, argumentos, { stdio: ['ignore', 'pipe', 'ignore'], timeout: limite || TEMPO_DO_COMANDO, windowsHide: true });
    return { ok: true, saida: String(saida || '') };
  } catch (e) {
    return { ok: false, saida: String((e && e.stdout) || '') };
  }
}

function pidVivo(pid) {
  return rodarSync('tasklist', ['/FI', `PID eq ${pid}`, '/FO', 'CSV', '/NH']).saida.includes(`"${pid}"`);
}

async function pidVivoAsync(pid) {
  const r = await rodar('tasklist', ['/FI', `PID eq ${pid}`, '/FO', 'CSV', '/NH']);
  return r.saida.includes(`"${pid}"`);
}

function pidsMencionados(texto) {
  const pids = new Set();
  for (const achado of String(texto).matchAll(/PID\s+(\d+)/gi)) {
    const numero = parseInt(achado[1], 10);
    if (Number.isInteger(numero) && numero > 4) pids.add(numero);
  }
  return [...pids];
}

async function pidsNaPorta(port) {
  const pids = new Set();
  const r = await rodar('netstat', ['-ano', '-p', 'TCP']);
  for (const linha of r.saida.split(/\r?\n/)) {
    const partes = linha.trim().split(/\s+/);
    if (partes.length < 5) continue;
    if (!partes[1].endsWith(':' + port)) continue;
    const pid = parseInt(partes[partes.length - 1], 10);
    if (!Number.isInteger(pid) || pid <= 4) continue;
    pids.add(pid);
  }
  return pids;
}

async function nomeDoPid(pid) {
  const r = await rodar('tasklist', ['/FI', `PID eq ${pid}`, '/FO', 'CSV', '/NH']);
  const primeira = (r.saida.split(',')[0] || '').replace(/"/g, '').trim();
  return primeira.startsWith('INFO') ? '' : primeira;
}

async function killProcessOnPort(port) {
  const comecou = Date.now();
  try {
    if (process.platform === 'win32') {
      const pids = await pidsNaPorta(port);
      if (!pids.size) {
        console.log(`[main] killProcessOnPort(${port}): nenhum processo segurando a porta.`);
        return [];
      }
      console.log(`[main] killProcessOnPort(${port}): processos na porta -> ${[...pids].join(', ')}`);
      const resistentes = [];
      for (const pid of pids) {
        const nome = await nomeDoPid(pid);
        const morte = await rodar('taskkill', ['/PID', String(pid), '/T', '/F']);
        if (morte.ok) {
          console.log(`[main] killProcessOnPort(${port}): PID ${pid} (${nome || 'desconhecido'}) finalizado.`);
          continue;
        }
        if (await pidVivoAsync(pid)) {
          resistentes.push(pid);
          console.log(`[main] killProcessOnPort(${port}): PID ${pid} (${nome || 'desconhecido'}) resistiu ao taskkill.`);
        } else {
          console.log(`[main] killProcessOnPort(${port}): PID ${pid} (${nome || 'desconhecido'}) ja tinha saido sozinho.`);
        }
      }
      console.log(`[main] killProcessOnPort(${port}): pronto em ${((Date.now() - comecou) / 1000).toFixed(1)}s.`);
      return resistentes;
    }
    const r = await rodar('lsof', ['-ti', `:${port}`]);
    for (const pid of r.saida.split(/\n/).map((s) => s.trim()).filter(Boolean)) {
      const n = parseInt(pid, 10);
      if (!Number.isInteger(n) || n <= 1) continue;
      await rodar('kill', ['-9', String(n)]);
    }
  } catch (e) {
    console.log(`[main] killProcessOnPort(${port}): desistiu (${e.message}).`);
  }
  return [];
}

function fecharProcessoForcado(pid) {
  rodarSync('taskkill', ['/PID', String(pid), '/F']);
  return !pidVivo(pid);
}

function matarPortaAgora(port) {
  const r = rodarSync('netstat', ['-ano', '-p', 'TCP'], 2000);
  for (const linha of r.saida.split(/\r?\n/)) {
    const partes = linha.trim().split(/\s+/);
    if (partes.length < 5 || !partes[1].endsWith(':' + port)) continue;
    const pid = parseInt(partes[partes.length - 1], 10);
    if (!Number.isInteger(pid) || pid <= 4) continue;
    rodarSync('taskkill', ['/PID', String(pid), '/T', '/F'], 2000);
  }
}

function encerrarArvore(pid) {
  console.log(`[main] quit: finalizando o PID ${pid} com a arvore (/T /F)...`);
  const r = rodarSync('taskkill', ['/PID', String(pid), '/T', '/F']);
  const recado = r.ok ? '' : r.saida;
  if (pidVivo(pid)) {
    console.log(`[main] quit: o PID ${pid} nao se deixou fechar - um processo dele pode estar a segurar a porta 5000.`);
    return;
  }
  const resistentes = pidsMencionados(recado).filter(alvo => pidVivo(alvo)).filter(alvo => !fecharProcessoForcado(alvo));
  if (resistentes.length) {
    console.log(`[main] quit: o(s) PID ${resistentes.join(', ')} nao se deixaram fechar - um deles pode estar a segurar a porta 5000.`);
    return;
  }
  console.log('[main] quit: arvore finalizada.');
}

function pythonDoProjeto() {
  const raiz = path.resolve(__dirname, '..');
  const candidatos = [
    path.join(raiz, '.venv', 'Scripts', 'python.exe'),
    path.join(raiz, '..', '.venv', 'Scripts', 'python.exe')
  ];
  return candidatos.find(caminho => fs.existsSync(caminho)) || 'python';
}

function startFlask() {
  const flaskEnv = Object.assign({}, process.env, {
    KMP_DUPLICATE_LIB_OK: 'TRUE',
    OMP_NUM_THREADS: '4',
    PYTHONUNBUFFERED: '1',
    PYTHONFAULTHANDLER: '1'
  });
  if (pontePorta) {
    flaskEnv.AXIO_PONTE_PORTA = String(pontePorta);
    flaskEnv.AXIO_PONTE_TOKEN = ponteToken;
  }
  flaskProcess = spawn(pythonDoProjeto(), ['app.py'], { windowsHide: true, env: flaskEnv });
  console.log(`[main] Flask iniciado. PID=${flaskProcess.pid}`);

  flaskProcess.stdout.on('data', (data) => {
    console.log(`Flask stdout: ${data}`);
  });

  flaskProcess.stderr.on('data', (data) => {
    console.error(`Flask stderr: ${data}`);
  });

  flaskProcess.on('error', (err) => {
    console.error(`[main] Erro ao spawnar Flask: ${err.message}`);
  });

  flaskProcess.on('exit', (code, signal) => {
    const exitedPid = flaskProcess ? flaskProcess.pid : '?';
    console.log(`[main] Flask saiu. PID=${exitedPid} code=${code} signal=${signal} ts=${Date.now()}`);
    flaskProcess = null;
    if (reiniciandoBackend) {
      return;
    }
    if (quitting) {
      return;
    }
    if (code === 3221225477) {
      console.log('Flask crash nativo (0xC0000005). Reiniciando...');
    }
    flaskRestarts += 1;
    if (flaskRestarts > 5) {
      console.log('Flask falhou 5 vezes consecutivas. Abortando reinicializacao.');
      return;
    }
    setTimeout(async () => {
      if (quitting || reiniciandoBackend) return;
      await killProcessOnPort(5000);
      if (quitting || reiniciandoBackend) return;
      startFlask();
      esperarServidorECarregar();
    }, 1000);
  });
}

async function restartFlask() {
  if (reiniciandoBackend) {
    console.log('[main] reinicio: ja esta em curso - pedido ignorado.');
    return;
  }
  reiniciandoBackend = true;
  console.log('[main] Reiniciando backend (Flask) a pedido do usuario...');
  flaskRestarts = 0;

  const libertar = () => {
    if (!reiniciandoBackend) return false;
    reiniciandoBackend = false;
    return true;
  };

  const prazo = setTimeout(() => {
    if (!libertar()) return;
    console.log('[main] reinicio: o servidor novo nao respondeu a tempo; o controlo foi libertado.');
    if (mainWindow && !mainWindow.isDestroyed()) mainWindow.webContents.reloadIgnoringCache();
  }, PRAZO_DO_REINICIO);

  if (flaskProcess && flaskProcess.pid) {
    console.log(`[main] reinicio: finalizando o Flask PID ${flaskProcess.pid} com a arvore (/T /F)...`);
    await rodar('taskkill', ['/PID', String(flaskProcess.pid), '/T', '/F']);
  }
  await killProcessOnPort(5000);
  if (quitting) {
    clearTimeout(prazo);
    libertar();
    return;
  }
  startFlask();
  waitForFlask(ENDERECO_DA_APP, () => {
    if (!libertar()) return;
    clearTimeout(prazo);
    if (mainWindow && !mainWindow.isDestroyed()) {
      mainWindow.webContents.reloadIgnoringCache();
    }
  }, PRAZO_DO_REINICIO);
}

function oPrincipalMudouDepoisDoArranque() {
  return FICHEIROS_DO_PROCESSO.some((ficheiro) => {
    try {
      return fs.statSync(ficheiro).mtimeMs > ARRANQUE_DO_PROCESSO + 1000;
    } catch (e) {
      return false;
    }
  });
}

function reiniciarAplicacao() {
  console.log('[main] reinicio: o codigo do processo principal e mais novo que este arranque - a reabrir a aplicacao.');
  app.relaunch();
  app.quit();
}

function veioDaJanelaPrincipal(evento) {
  return !!mainWindow && !mainWindow.isDestroyed() && evento.sender === mainWindow.webContents;
}

function enviarParaJanela(canal, ...argumentos) {
  if (!mainWindow || mainWindow.isDestroyed()) return false;
  const wc = mainWindow.webContents;
  if (!wc || wc.isDestroyed()) return false;
  try {
    wc.send(canal, ...argumentos);
    return true;
  } catch (e) {
    return false;
  }
}

function avisarPreview(canal, dados) {
  enviarParaJanela(canal, dados);
}

function estadoDoPreview(view) {
  const wc = view.webContents;
  const historico = wc.navigationHistory;
  return {
    url: wc.getURL(),
    titulo: wc.getTitle(),
    favicon: view.__axioFavicon || '',
    vista: view.__axioAlvo || '',
    carregando: wc.isLoading(),
    podeVoltar: !!historico && historico.canGoBack(),
    podeAvancar: !!historico && historico.canGoForward()
  };
}

function enviarEstadoDoPreview(view) {
  const alvo = view || previewVivo();
  if (!alvo) return;
  if (areaDaPreview(alvo.__axioArea) !== areaDaPreview(raciocinioArea)) return;
  if (!vistaAtivaDaArea(alvo)) return;
  avisarPreview('preview:estado', estadoDoPreview(alvo));
}

const RETORNO_OAUTH_INSTAGRAM = /^https:\/\/(?:www\.)?axidesk\.com\/oauth\/instagram\/?(?:[?#]|$)/i;
const RETORNO_OAUTH_LOCAL = /^http:\/\/127\.0\.0\.1:\d+\/(?:cb\/?)?\?/i;

function enderecoDoCallbackOauth(url) {
  try {
    const endereco = new URL(url);
    if (RETORNO_OAUTH_INSTAGRAM.test(url)) {
      const porta = /^p(\d+)\./.exec(endereco.searchParams.get('state') || '');
      if (!porta) return '';
      return 'http://127.0.0.1:' + porta[1] + '/cb' + endereco.search;
    }
    if (!RETORNO_OAUTH_LOCAL.test(url)) return '';
    if (!endereco.searchParams.get('code') && !endereco.searchParams.get('error')) return '';
    return url;
  } catch (e) {
    return '';
  }
}

function encaminharCallbackOauth(destino) {
  try {
    const pedido = http.get(destino, (resposta) => resposta.resume());
    pedido.on('error', () => {});
    pedido.setTimeout(20000, () => pedido.destroy());
    return true;
  } catch (e) {
    return false;
  }
}

function ligarEventosDoPreview(view, precisaNode, area) {
  const dona = areaDaPreview(area);
  const avisarDaArea = (canal, dados) => {
    if (dona !== areaDaPreview(raciocinioArea)) return;
    avisarPreview(canal, dados);
  };
  const wc = view.webContents;
  wc.setWindowOpenHandler(({ url }) => {
    if (/^https?:/i.test(url) && !precisaNode) {
      setImmediate(() => {
        if (!wc.isDestroyed()) wc.loadURL(url);
      });
      return { action: 'deny' };
    }
    shell.openExternal(url);
    return { action: 'deny' };
  });
  const desviarRetornoOAuth = (evento, url, naPrincipal) => {
    if (naPrincipal === false) return false;
    const texto = typeof url === 'string' && url ? url : ((evento && evento.url) || '');
    const destino = enderecoDoCallbackOauth(texto);
    if (!destino) return false;
    evento.preventDefault();
    encaminharCallbackOauth(destino);
    return true;
  };
  wc.on('will-navigate', (evento, url, emLugar, naPrincipal) => {
    const principal = typeof naPrincipal === 'boolean' ? naPrincipal : (evento && evento.isMainFrame);
    desviarRetornoOAuth(evento, url, principal);
  });
  wc.on('will-redirect', (evento, url, emLugar, naPrincipal) => {
    const principal = typeof naPrincipal === 'boolean' ? naPrincipal : (evento && evento.isMainFrame);
    desviarRetornoOAuth(evento, url, principal);
  });
  wc.on('focus', () => {
    if (vistasVisiveis.has(view)) focoLegitimo = wc;
    else reaverFocoDaPagina([0, 60]);
  });
  wc.on('did-start-loading', () => {
    if (!vistaAtivaDaArea(view)) return;
    avisarDaArea('preview:estado', Object.assign(estadoDoPreview(view), { carregando: true }));
  });
  wc.on('did-stop-loading', () => enviarEstadoDoPreview(view));
  wc.on('did-navigate', () => { view.__axioFavicon = ''; enviarEstadoDoPreview(view); });
  wc.on('did-navigate-in-page', () => enviarEstadoDoPreview(view));
  wc.on('page-title-updated', () => enviarEstadoDoPreview(view));
  wc.on('page-favicon-updated', (evento, favicons) => {
    const lista = Array.isArray(favicons) ? favicons.filter((endereco) => /^https?:\/\//i.test(endereco)) : [];
    view.__axioFavicon = lista[0] || '';
    enviarEstadoDoPreview(view);
  });
  wc.on('did-fail-load', (evento, codigo, descricao, url, principal) => {
    if (!principal || codigo === -3) return;
    if (!vistaAtivaDaArea(view)) return;
    avisarDaArea('preview:erro', { codigo: codigo, descricao: descricao, url: url });
  });
}

const LOCAL_NO_PREVIEW = /^(file|about|devtools|chrome):/i;
const LOOPBACK_NO_PREVIEW = /^https?:\/\/(localhost|127(?:\.\d{1,3}){3}|\[::1\])(?::\d+)?(?:[/?#]|$)/i;

function alvoPrecisaNode(url) {
  const texto = String(url || '').trim();
  return LOCAL_NO_PREVIEW.test(texto) || LOOPBACK_NO_PREVIEW.test(texto);
}

const ABA_PADRAO = 'avulsa';

function tipoDoAlvo(alvo) {
  const texto = String(alvo || '').trim();
  if (!texto) return 'web';
  const resolvido = urlDoAlvo(texto);
  return alvoPrecisaNode(resolvido ? resolvido.url : texto) ? 'node' : 'web';
}

function areaDaPreview(area) {
  return String(area || '').trim() || raciocinioArea || 'principal';
}

function vistasDaArea(area) {
  const chave = areaDaPreview(area);
  let lista = previewViews.get(chave);
  if (!lista) {
    lista = new Map();
    previewViews.set(chave, lista);
  }
  return lista;
}

function viewDaAba(abaId, area) {
  const id = String(abaId || '');
  if (!id) return null;
  const lista = previewViews.get(areaDaPreview(area));
  const view = lista ? lista.get(id) : null;
  if (!webContentsVivo(view)) return null;
  return view;
}

function ativaDaArea(area) {
  return previewAtiva.get(areaDaPreview(area)) || null;
}

function vistaAtivaDaArea(view) {
  if (!view) return false;
  const dona = areaDaPreview(view.__axioArea);
  const ativa = ativaDaArea(dona);
  if (!ativa) return true;
  return view.__axioAba === ativa;
}

function todasAsViews() {
  const lista = [];
  for (const conteudo of previewViews.values()) {
    for (const view of conteudo.values()) {
      if (webContentsVivo(view)) lista.push(view);
    }
  }
  return lista;
}

function acharAbaComAlvo(dona, url) {
  if (!url) return '';
  for (const [chave, view] of vistasDaArea(dona)) {
    if (view.__axioAnon) continue;
    if (webContentsVivo(view) && mesmoAlvoCarregado(view.webContents, url)) return chave;
  }
  return '';
}

function moverViewDaAba(dona, de, para) {
  const lista = previewViews.get(dona);
  if (!lista || !lista.has(de)) return false;
  const view = lista.get(de);
  lista.delete(de);
  lista.set(para, view);
  view.__axioAba = para;
  if (previewAtiva.get(dona) === de) previewAtiva.set(dona, para);
  return true;
}

function sincronizarAbasDaArea(area, abas, ativa) {
  const dona = areaDaPreview(area);
  const lista = Array.isArray(abas) ? abas : [];
  let mudou = false;
  for (const aba of lista) {
    const id = String((aba && aba.id) || '');
    if (!id || viewDaAba(id, dona)) continue;
    const resolvido = urlDoAlvo(String((aba && aba.alvo) || '').trim());
    const url = resolvido ? resolvido.url : '';
    const origem = acharAbaComAlvo(dona, url);
    if (origem && origem !== id && moverViewDaAba(dona, origem, id)) mudou = true;
  }
  const vivas = new Set(lista.map((aba) => String((aba && aba.id) || '')));
  const conteudo = previewViews.get(dona);
  if (conteudo) {
    for (const chave of Array.from(conteudo.keys())) {
      if (chave === ABA_PADRAO || vivas.has(chave)) continue;
      descartarPreviewView(chave, dona);
      mudou = true;
    }
  }
  const idAtiva = String(ativa || '');
  if (idAtiva && ativaDaArea(dona) !== idAtiva) {
    previewAtiva.set(dona, idAtiva);
    mudou = true;
  }
  if (mudou) reaplicarVisibilidadeDoPreview();
}

const vistasVisiveis = new Set();
let focoLegitimo = null;
let previewOcultoPor = '';

function previewVivo(area) {
  const dona = areaDaPreview(area);
  const idAtiva = ativaDaArea(dona);
  const ativa = idAtiva ? viewDaAba(idAtiva, dona) : null;
  if (ativa && vistasVisiveis.has(ativa)) return ativa;
  for (const view of vistasDaArea(dona).values()) {
    if (vistasVisiveis.has(view)) return view;
  }
  if (ativa) return ativa;
  for (const view of vistasDaArea(dona).values()) {
    if (webContentsVivo(view)) return view;
  }
  return null;
}

function webContentsVivo(view) {
  const conteudo = view && view.webContents;
  if (!conteudo) return false;
  try {
    return !conteudo.isDestroyed();
  } catch (erro) {
    return false;
  }
}

function conteudoDoPreview(wc) {
  if (!wc) return null;
  for (const view of todasAsViews()) {
    if (view.webContents === wc) return view;
  }
  return null;
}

function descartarPreviewView(abaId, area) {
  const areas = area ? [areaDaPreview(area)] : Array.from(previewViews.keys());
  for (const chaveArea of areas) {
    const lista = previewViews.get(chaveArea);
    if (!lista) continue;
    const alvos = abaId ? [String(abaId)] : Array.from(lista.keys());
    for (const chave of alvos) {
      const view = lista.get(chave);
      if (!view) continue;
      lista.delete(chave);
      vistasVisiveis.delete(view);
      if (ativaDaArea(chaveArea) === chave) previewAtiva.delete(chaveArea);
      if (mainWindow && !mainWindow.isDestroyed()) {
        try {
          mainWindow.contentView.removeChildView(view);
        } catch (e) {}
      }
      if (webContentsVivo(view)) {
        try {
          view.webContents.close();
        } catch (e) {}
      }
    }
    if (!lista.size) previewViews.delete(chaveArea);
  }
  reaverFocoDaPagina([0, 60, 250]);
}

function _ficheiroDosAnonsPorApagar() {
  return path.join(app.getPath('userData'), 'anon-por-apagar.json');
}

function _anonsPorApagar() {
  try {
    const dados = JSON.parse(fs.readFileSync(_ficheiroDosAnonsPorApagar(), 'utf8'));
    return Array.isArray(dados) ? dados.map(String).filter(Boolean) : [];
  } catch (e) {
    return [];
  }
}

function _guardarAnonsPorApagar(lista) {
  try {
    fs.writeFileSync(_ficheiroDosAnonsPorApagar(), JSON.stringify(Array.from(new Set(lista))));
  } catch (e) {}
}

function _apagarAnonsPendentes() {
  const pendentes = _anonsPorApagar();
  if (!pendentes.length) return;
  const restantes = [];
  for (const id of pendentes) {
    const pasta = path.join(app.getPath('userData'), 'Partitions', 'axio-anon-' + id);
    try {
      fs.rmSync(pasta, { recursive: true, force: true });
    } catch (e) {}
    if (fs.existsSync(pasta)) restantes.push(id);
  }
  _guardarAnonsPorApagar(restantes);
}

function limparParticaoAnonima(anon) {
  const id = String(anon || '').trim();
  if (!id) return;
  const pasta = path.join(app.getPath('userData'), 'Partitions', 'axio-anon-' + id);
  try {
    const partes = session.fromPartition('persist:axio-anon-' + id);
    partes.clearStorageData().catch(() => {});
    partes.clearCache().catch(() => {});
  } catch (e) {}
  setTimeout(() => {
    try {
      fs.rmSync(pasta, { recursive: true, force: true });
    } catch (e) {}
    if (fs.existsSync(pasta)) _guardarAnonsPorApagar(_anonsPorApagar().concat(id));
  }, 500);
}

function criarViewDaAba(abaId, tipo, area, anon) {
  const dona = areaDaPreview(area);
  const id = String(abaId || '') || ABA_PADRAO;
  const existente = viewDaAba(id, dona);
  if (existente) return existente;
  const querNode = tipo === 'node';
  const anonId = String(anon || '');
  const preferencias = querNode
    ? {
        nodeIntegration: true,
        contextIsolation: false,
        sandbox: false,
        spellcheck: false,
        backgroundThrottling: false
      }
    : {
        nodeIntegration: false,
        contextIsolation: true,
        sandbox: true,
        backgroundThrottling: false
      };
  if (anonId) preferencias.partition = 'persist:axio-anon-' + anonId;
  const view = new WebContentsView({ webPreferences: preferencias });
  vistasDaArea(dona).set(id, view);
  view.__axioAlvo = tipo;
  if (anonId) view.__axioAnon = anonId;
  view.__axioArea = dona;
  view.__axioAba = id;
  view.setBackgroundColor('#1e1e1e');
  view.setBounds(previewLimites || limitesDeArranque());
  aplicarVisibilidadeDaView(view, false);
  ligarEventosDoPreview(view, querNode, dona);
  view.webContents.on('did-finish-load', () => {
    try {
      view.webContents.setZoomFactor(zoomDaInterface);
    } catch (erro) {}
    aplicarFerramentasDaView(view);
    garantirShimNoDocumento(view);
  });
  prepararDepurador(view);
  instalarShimDeRaf(view);
  if (mainWindow && !mainWindow.isDestroyed()) {
    mainWindow.contentView.addChildView(view);
    garantirRaciocinioNoTopo();
  }
  if (dona === areaDaPreview(raciocinioArea)) avisarPreview('preview:novo', { area: dona });
  return view;
}

function aplicarVisibilidadeDaView(view, visivel) {
  if (!webContentsVivo(view)) return;
  const quero = !!visivel;
  if (view.__axioVisivel === quero && vistasVisiveis.has(view) === quero) return;
  view.setVisible(quero);
  view.webContents.setBackgroundThrottling(false);
  view.__axioVisivel = quero;
  if (visivel) vistasVisiveis.add(view);
  else {
    vistasVisiveis.delete(view);
    reaverFocoDaPagina([0, 60]);
  }
}

function reaplicarVisibilidadeDoPreview() {
  const areaAtual = areaDaPreview(raciocinioArea);
  for (const [chaveArea, conteudo] of previewViews) {
    const idAtivo = ativaDaArea(chaveArea);
    for (const [abaId, view] of conteudo) {
      if (!webContentsVivo(view)) continue;
      if (view.__axioCapturando) continue;
      const mostrar = previewVisivel && chaveArea === areaAtual && abaId === idAtivo;
      aplicarVisibilidadeDaView(view, mostrar);
      if (mostrar && mainWindow && !mainWindow.isDestroyed() && !mainWindow.contentView.children.includes(view)) {
        mainWindow.contentView.addChildView(view);
        garantirRaciocinioNoTopo();
      }
    }
  }
  devolverFocoParaJanela();
  reaverFocoDaPagina([0, 60]);
}

function mostrarSoAVista(abaId, area) {
  const dona = areaDaPreview(area);
  if (abaId) previewAtiva.set(dona, String(abaId));
  reaplicarVisibilidadeDoPreview();
}

function definirVisibilidadeDoPreview(visivel) {
  const alguma = todasAsViews().length > 0;
  if (!visivel && !alguma) return;
  previewVisivel = !!visivel;
  if (previewVisivel) {
    criarRaciocinioView();
    if (raciocinioQuerido || raciocinioEmTurno) mostrarRaciocinioView();
  } else {
    esconderRaciocinioView(raciocinioEmTurno);
  }
  reaplicarVisibilidadeDoPreview();
  garantirRaciocinioNoTopo();
}

function trazerParaFrente() {
  if (!mainWindow || mainWindow.isDestroyed()) {
    return { ok: false, erro: 'A janela principal nao esta disponivel.' };
  }
  if (mainWindow.isMinimized()) mainWindow.restore();
  if (!mainWindow.isVisible()) mainWindow.show();
  mainWindow.focus();
  return { ok: true };
}

function devolverFocoParaJanela() {
  if (!mainWindow || mainWindow.isDestroyed() || !mainWindow.isFocused()) return;
  if (vistasVisiveis.size > 0) return;
  const wc = mainWindow.webContents;
  if (wc && !wc.isDestroyed() && !wc.isFocused()) wc.focus();
}

function webContentsDeVistaVisivel(wc) {
  if (!wc) return false;
  for (const vista of vistasVisiveis) {
    if (webContentsVivo(vista) && vista.webContents === wc) return true;
  }
  return false;
}

function reaverFocoDaPagina(prazos) {
  for (const ms of prazos) {
    setTimeout(() => {
      if (!mainWindow || mainWindow.isDestroyed() || !mainWindow.isFocused()) return;
      const pagina = mainWindow.webContents;
      if (!pagina || pagina.isDestroyed() || pagina.isFocused()) return;
      const focado = apiWebContents.getFocusedWebContents();
      if (focado && focado !== pagina && webContentsDeVistaVisivel(focado)) {
        focoLegitimo = focado;
        return;
      }
      const alvo = (focoLegitimo && focoLegitimo !== pagina && focoAlvoVivo(focoLegitimo)) ? focoLegitimo : pagina;
      if (alvo !== focado) alvo.focus();
    }, ms);
  }
}

function focoAlvoVivo(wc) {
  if (!wc || wc.isDestroyed()) return false;
  if (mainWindow && !mainWindow.isDestroyed() && wc === mainWindow.webContents) return true;
  return webContentsDeVistaVisivel(wc);
}

function aplicarLimitesDoPreview(limites) {
  const caixa = escalarLimites(limites, zoomDaJanela());
  if (!caixa) return;
  if (caixa.width < RACIOCINIO_LARGURA_RECOLHIDA || caixa.height < RACIOCINIO_ALTURA_RECOLHIDA) return;
  if (!mainWindow || mainWindow.isDestroyed()) return;
  const cliente = mainWindow.getContentBounds();
  if (caixa.x + caixa.width > cliente.width + 2 || caixa.y + caixa.height > cliente.height + 2) return;
  previewLimites = caixa;
  previewAncora = ancorarLimites(caixa);
  posicionarPreview(limitesDoPreview());
  aplicarLimitesDoRaciocinio();
}

function ancorarLimites(caixa) {
  if (!mainWindow || mainWindow.isDestroyed()) return null;
  const cliente = mainWindow.getContentBounds();
  return {
    esquerda: caixa.x,
    topo: caixa.y,
    direita: Math.max(0, cliente.width - (caixa.x + caixa.width)),
    fundo: Math.max(0, cliente.height - (caixa.y + caixa.height))
  };
}

function limitesDoPreview() {
  if (!previewAncora) return previewLimites;
  if (!mainWindow || mainWindow.isDestroyed()) return previewLimites;
  const cliente = mainWindow.getContentBounds();
  const largura = Math.max(1, cliente.width - previewAncora.esquerda - previewAncora.direita);
  const altura = Math.max(1, cliente.height - previewAncora.topo - previewAncora.fundo);
  return { x: previewAncora.esquerda, y: previewAncora.topo, width: largura, height: altura };
}

function posicionarPreview(caixa) {
  if (!caixa) return;
  for (const view of todasAsViews()) {
    if (view.__axioCapturando) continue;
    if (mesmoRect(view.getBounds(), caixa)) continue;
    view.setBounds(caixa);
  }
}

function acompanharGeometriaDaJanela() {
  posicionarPreview(limitesDoPreview());
  aplicarLimitesDoRaciocinio();
}

function invalidarPainel() {
  if (!webContentsVivo(raciocinioView)) return;
  raciocinioView.webContents.invalidate();
}

function assentarGeometriaDaJanela() {
  acompanharGeometriaDaJanela();
  invalidarPainel();
}

function escalarLimites(limites, fator) {
  const escala = (Number.isFinite(fator) && fator > 0) ? fator : 1;
  const x = Math.round(Number(limites && limites.x) * escala);
  const y = Math.round(Number(limites && limites.y) * escala);
  const largura = Math.round(Number(limites && limites.width) * escala);
  const altura = Math.round(Number(limites && limites.height) * escala);
  if (!Number.isFinite(x) || !Number.isFinite(y) || !Number.isFinite(largura) || !Number.isFinite(altura)) return null;
  return { x: x, y: y, width: Math.max(1, largura), height: Math.max(1, altura) };
}

function zoomDaJanela() {
  if (!mainWindow || mainWindow.isDestroyed()) return zoomDaInterface;
  return mainWindow.webContents.getZoomFactor() || zoomDaInterface;
}

function limitesDeArranque() {
  if (!mainWindow || mainWindow.isDestroyed()) return { x: 0, y: 0, width: 1, height: 1 };
  const caixa = mainWindow.getContentBounds();
  return { x: 0, y: 0, width: Math.max(1, caixa.width), height: Math.max(1, caixa.height) };
}

function limitesDoRaciocinio() {
  const area = limitesDoPreview() || limitesDeArranque();
  const medida = medidaDoRaciocinio();
  const tetoX = area.width > 0 ? Math.round(area.width * RACIOCINIO_FRACAO_MAX) : medida.largura;
  const tetoY = area.height > 0 ? Math.round(area.height * RACIOCINIO_FRACAO_MAX) : medida.altura;
  const largura = Math.max(RACIOCINIO_LARGURA_RECOLHIDA, Math.min(medida.largura, tetoX));
  const altura = Math.max(RACIOCINIO_ALTURA_RECOLHIDA, Math.min(medida.altura, tetoY));
  return {
    x: Math.round(area.x + Math.max(0, (area.width - largura) / 2)),
    y: Math.round(area.y + Math.max(0, area.height - altura - RACIOCINIO_MARGEM_FUNDO)),
    width: largura,
    height: altura
  };
}

function medidaDoRaciocinio() {
  const base = { largura: RACIOCINIO_LARGURA, altura: RACIOCINIO_ALTURA };
  if (!mainWindow || mainWindow.isDestroyed()) return base;
  const cliente = mainWindow.getContentBounds();
  const cresceLargura = Math.max(1, cliente.width / RACIOCINIO_JANELA_REF_LARGURA);
  const cresceAltura = Math.max(1, cliente.height / RACIOCINIO_JANELA_REF_ALTURA);
  return {
    largura: Math.min(RACIOCINIO_LARGURA_MAX, Math.round(RACIOCINIO_LARGURA * cresceLargura)),
    altura: Math.min(RACIOCINIO_ALTURA_MAX, Math.round(RACIOCINIO_ALTURA * cresceAltura))
  };
}

function caixaDeToqueDoRaciocinio() {
  const cheia = limitesDoRaciocinio();
  const alvo = raciocinioLargo ? caixaLargaDoRaciocinio(cheia) : cheia;
  if (!raciocinioRecolhido) return alvo;
  const largura = Math.round(Math.min(RACIOCINIO_LARGURA_RECOLHIDA, alvo.width));
  const altura = Math.round(Math.min(RACIOCINIO_ALTURA_RECOLHIDA, alvo.height));
  return {
    x: alvo.x + Math.round((alvo.width - largura) / 2),
    y: alvo.y + alvo.height - altura,
    width: largura,
    height: altura
  };
}

function caixaLargaDoRaciocinio(cheia) {
  const area = limitesDoPreview() || limitesDeArranque();
  const largura = Math.max(cheia.width, Math.round(area.width - RACIOCINIO_PAD_LATERAL * 2));
  const teto = Math.round(area.height * RACIOCINIO_FRACAO_ALTA);
  const altura = Math.max(cheia.height, Math.min(teto, RACIOCINIO_ALTURA_LARGA));
  return {
    x: Math.round(area.x + Math.max(0, (area.width - largura) / 2)),
    y: Math.round(area.y + Math.max(0, area.height - altura - RACIOCINIO_MARGEM_FUNDO)),
    width: largura,
    height: altura
  };
}

function mesmoRect(a, b) {
  return !!a && !!b && a.x === b.x && a.y === b.y && a.width === b.width && a.height === b.height;
}

function garantirRaciocinioNoTopo() {
  if (!webContentsVivo(raciocinioView)) return;
  if (!mainWindow || mainWindow.isDestroyed()) return;
  const filhos = mainWindow.contentView.children;
  if (filhos[filhos.length - 1] === raciocinioView) return;
  mainWindow.contentView.addChildView(raciocinioView);
  reaverFocoDaPagina([0, 60]);
}

function aplicarLimitesDoRaciocinio() {
  if (!webContentsVivo(raciocinioView)) return;
  if (!mainWindow || mainWindow.isDestroyed()) return;
  const destino = caixaDeToqueDoRaciocinio();
  const atual = raciocinioView.getBounds();
  if (mesmoRect(atual, destino)) return;
  const salto = Math.max(
    Math.abs(destino.x - atual.x),
    Math.abs(destino.y - atual.y),
    Math.abs(destino.width - atual.width),
    Math.abs(destino.height - atual.height)
  );
  if (salto > RACIOCINIO_SALTO_PX) {
    definirCaixaDoRaciocinio(destino, RACIOCINIO_MOVIMENTO_MS);
    return;
  }
  if (raciocinioAnimando) {
    clearInterval(raciocinioAnimando);
    raciocinioAnimando = null;
    avisarAnimacaoDoRaciocinio(false);
  }
  raciocinioView.setBounds(destino);
}

function descartarRaciocinioView() {
  const view = raciocinioView;
  if (raciocinioSaidaEm) {
    clearTimeout(raciocinioSaidaEm);
    raciocinioSaidaEm = null;
  }
  if (raciocinioAnimando) {
    clearInterval(raciocinioAnimando);
    raciocinioAnimando = null;
  }
  raciocinioView = null;
  raciocinioRecolhido = true;
  raciocinioLargo = false;
  raciocinioBuffer = [];
  raciocinioPronto = false;
  raciocinioSaindo = false;
  raciocinioQuerido = false;
  raciocinioRevelado = false;
  if (!view) return;
  if (mainWindow && !mainWindow.isDestroyed()) {
    try {
      mainWindow.contentView.removeChildView(view);
    } catch (erro) {}
  }
  if (!webContentsVivo(view)) view.webContents.close();
}

function _estadoVazioDoRaciocinio() {
  return { buffer: [], recolhido: true, largo: false, emTurno: false };
}

function _ficheiroDoRaciocinio(chave) {
  const nome = String(chave || 'principal').replace(/[^A-Za-z0-9_-]/g, '_');
  return path.join(PASTA_DO_RACIOCINIO, nome + '.json');
}

function _gravarRaciocinioEmDisco(chave) {
  const guardado = raciocinioAreas.get(chave);
  if (!guardado || !guardado.buffer || !guardado.buffer.length) return;
  try {
    fs.mkdirSync(PASTA_DO_RACIOCINIO, { recursive: true });
    fs.writeFileSync(_ficheiroDoRaciocinio(chave), JSON.stringify({
      area: chave,
      guardado_em: new Date().toISOString(),
      recolhido: !!guardado.recolhido,
      largo: !!guardado.largo,
      buffer: guardado.buffer
    }), 'utf-8');
  } catch (erro) {}
}

function _agendarGravacaoDoRaciocinio(chave) {
  if (raciocinioGravarEm) clearTimeout(raciocinioGravarEm);
  raciocinioGravarEm = setTimeout(() => {
    raciocinioGravarEm = null;
    _gravarRaciocinioEmDisco(chave);
  }, 1500);
}

function _lerRaciocinioDoDisco(chave) {
  try {
    const bruto = fs.readFileSync(_ficheiroDoRaciocinio(chave), 'utf-8');
    const dados = JSON.parse(bruto);
    if (!dados || !Array.isArray(dados.buffer)) return null;
    return {
      buffer: dados.buffer,
      recolhido: !!dados.recolhido,
      largo: !!dados.largo,
      emTurno: false
    };
  } catch (erro) {
    return null;
  }
}

function _guardarAreaDoRaciocinio() {
  if (!raciocinioArea) return;
  raciocinioAreas.set(raciocinioArea, {
    buffer: raciocinioBuffer,
    recolhido: raciocinioRecolhido,
    largo: raciocinioLargo,
    emTurno: raciocinioEmTurno
  });
  _agendarGravacaoDoRaciocinio(raciocinioArea);
}

function _carregarAreaDoRaciocinio(chave) {
  let guardado = raciocinioAreas.get(chave);
  if (!guardado || !guardado.buffer.length) {
    const doDisco = _lerRaciocinioDoDisco(chave);
    if (doDisco && doDisco.buffer.length) guardado = doDisco;
  }
  guardado = guardado || _estadoVazioDoRaciocinio();
  if (!raciocinioAreas.has(chave) && guardado.buffer.length) raciocinioAreas.set(chave, guardado);
  raciocinioBuffer = guardado.buffer;
  raciocinioRecolhido = guardado.recolhido;
  raciocinioLargo = guardado.largo;
  raciocinioEmTurno = guardado.emTurno;
}

function _guardarEventoDeOutraArea(chave, evento) {
  const guardado = raciocinioAreas.get(chave) || _lerRaciocinioDoDisco(chave) || _estadoVazioDoRaciocinio();
  if (evento.tipo === 'inicio') {
    if (guardado.buffer && guardado.buffer.length) {
      raciocinioAreas.set(chave, guardado);
      _gravarRaciocinioEmDisco(chave);
    }
    guardado.buffer = [];
    guardado.emTurno = true;
    guardado.recolhido = true;
  } else if (evento.tipo === 'fim') {
    guardado.emTurno = false;
  } else {
    const buffer = guardado.buffer.concat([evento]);
    guardado.buffer = buffer.length > RACIOCINIO_MEMORIA ? buffer.slice(-RACIOCINIO_MEMORIA) : buffer;
  }
  raciocinioAreas.set(chave, guardado);
}

function trocarAreaDoRaciocinio(chave) {
  const alvo = String(chave || 'principal');
  if (alvo === raciocinioArea) return;
  _guardarAreaDoRaciocinio();
  raciocinioArea = alvo;
  _carregarAreaDoRaciocinio(alvo);
  reaplicarVisibilidadeDoPreview();
  if (raciocinioOcioso) {
    clearTimeout(raciocinioOcioso);
    raciocinioOcioso = null;
  }
  if (raciocinioSaidaEm) {
    clearTimeout(raciocinioSaidaEm);
    raciocinioSaidaEm = null;
  }
  raciocinioSaindo = false;
  raciocinioQuerido = false;
  if (webContentsVivo(raciocinioView)) {
    raciocinioView.setVisible(false);
    if (!raciocinioView.webContents.isLoading()) {
      raciocinioView.webContents.send('raciocinio:historico', raciocinioBuffer);
      raciocinioView.webContents.send('raciocinio:recolhido', raciocinioRecolhido);
      raciocinioView.webContents.send('raciocinio:largo', raciocinioLargo);
    }
  }
  if (previewVisivel && raciocinioEmTurno) mostrarRaciocinioView();
}

function daAreaAtiva(area) {
  const dona = String(area || '');
  return !dona || dona === raciocinioArea;
}

function criarRaciocinioView() {
  if (webContentsVivo(raciocinioView)) return raciocinioView;
  raciocinioPronto = false;
  raciocinioView = new WebContentsView({
    webPreferences: {
      preload: path.join(__dirname, 'frontend', 'js', 'raciocinio_preload.js'),
      contextIsolation: true,
      nodeIntegration: false,
      backgroundThrottling: false,
      spellcheck: false
    }
  });
  raciocinioView.setBackgroundColor(RACIOCINIO_FUNDO);
  raciocinioView.setBorderRadius(Math.round(RACIOCINIO_RAIO_JANELA * zoomDaInterface));
  raciocinioView.setBounds(caixaDeToqueDoRaciocinio());
  raciocinioView.setVisible(false);
  raciocinioView.webContents.setZoomFactor(zoomDaInterface);
  raciocinioView.webContents.on('did-fail-load', (evento, codigo, descricao, url, quadroPrincipal) => {
    if (quadroPrincipal && codigo !== -3) descartarRaciocinioView();
  });
  raciocinioView.webContents.on('did-start-loading', () => {
    raciocinioRevelado = false;
    raciocinioPronto = false;
  });
  raciocinioView.webContents.on('did-finish-load', () => {
    if (!webContentsVivo(raciocinioView)) return;
    raciocinioPronto = true;
    raciocinioView.webContents.send('raciocinio:historico', raciocinioBuffer);
    raciocinioView.webContents.send('raciocinio:recolhido', raciocinioRecolhido);
    raciocinioView.webContents.send('raciocinio:largo', raciocinioLargo);
    avisarEscalaDoRaciocinio();
    if ((raciocinioQuerido || raciocinioEmTurno) && previewVisivel) mostrarRaciocinioView();
  });
  raciocinioView.webContents.on('focus', () => {
    if (!mainWindow || mainWindow.isDestroyed() || !mainWindow.isFocused()) return;
    reaverFocoDaPagina([0, 60]);
  });
  if (mainWindow && !mainWindow.isDestroyed()) mainWindow.contentView.addChildView(raciocinioView);
  raciocinioView.webContents.loadURL('http://127.0.0.1:5000/raciocinio');
  return raciocinioView;
}

function esperarOciosidadeDoRaciocinio() {
  if (raciocinioOcioso) clearTimeout(raciocinioOcioso);
  raciocinioOcioso = setTimeout(esconderRaciocinioView, RACIOCINIO_OCIOSO_MS);
}

function esconderRaciocinioView(manterPedido) {
  if (raciocinioOcioso) {
    clearTimeout(raciocinioOcioso);
    raciocinioOcioso = null;
  }
  if (!manterPedido) raciocinioQuerido = false;
  if (!webContentsVivo(raciocinioView) || !raciocinioView.getVisible()) return;
  if (raciocinioSaindo) return;
  raciocinioSaindo = true;
  raciocinioRevelado = false;
  raciocinioView.webContents.send('raciocinio:sair');
  raciocinioSaidaEm = setTimeout(() => {
    raciocinioSaidaEm = null;
    raciocinioSaindo = false;
    if (!webContentsVivo(raciocinioView)) return;
    raciocinioView.setVisible(false);
    reaverFocoDaPagina([0, 60]);
  }, RACIOCINIO_SAIDA_MS);
}

function mostrarRaciocinioView() {
  raciocinioQuerido = true;
  if (!previewVisivel) return;
  if (!mainWindow || mainWindow.isDestroyed() || mainWindow.isMinimized()) return;
  const voltouDaSaida = !!raciocinioSaidaEm;
  if (raciocinioSaidaEm) {
    clearTimeout(raciocinioSaidaEm);
    raciocinioSaidaEm = null;
  }
  raciocinioSaindo = false;
  esperarOciosidadeDoRaciocinio();
  const view = criarRaciocinioView();
  garantirRaciocinioNoTopo();
  if (!raciocinioPronto) {
    if (!view.webContents.isLoading()) view.webContents.reload();
    reaverFocoDaPagina([0, 60]);
    return;
  }
  const apareceu = !view.getVisible() || voltouDaSaida;
  if (apareceu) definirCaixaDoRaciocinio(caixaDeToqueDoRaciocinio(), 0);
  else aplicarLimitesDoRaciocinio();
  view.setVisible(true);
  reaverFocoDaPagina([0, 60, 250]);
  if (!apareceu && raciocinioRevelado) return;
  if (apareceu) avisarEscalaDoRaciocinio();
  if (view.webContents.isLoading()) return;
  raciocinioRevelado = true;
  view.webContents.send('raciocinio:abrir');
}

function alimentarRaciocinio(evento) {
  if (!evento || typeof evento !== 'object' || !evento.tipo) return;
  const dono = String(evento.area || '');
  if (!dono) return;
  if (dono !== raciocinioArea) {
    _guardarEventoDeOutraArea(dono, evento);
    if (evento.tipo === 'fim') {
      _gravarRaciocinioEmDisco(dono);
      if (!raciocinioEmTurno) esconderRaciocinioView();
    }
    return;
  }
  if (evento.tipo === 'fim') {
    raciocinioEmTurno = false;
    _guardarAreaDoRaciocinio();
    _gravarRaciocinioEmDisco(raciocinioArea);
    esconderRaciocinioView();
  } else if (evento.tipo === 'inicio') {
    if (raciocinioBuffer.length) {
      _guardarAreaDoRaciocinio();
      _gravarRaciocinioEmDisco(raciocinioArea);
    }
    raciocinioBuffer = [];
    raciocinioEmTurno = true;
    definirRecolhaDoRaciocinio(true);
  } else {
    raciocinioBuffer.push(evento);
    if (raciocinioBuffer.length > RACIOCINIO_MEMORIA) raciocinioBuffer.shift();
    esperarOciosidadeDoRaciocinio();
  }
  _guardarAreaDoRaciocinio();
  if (webContentsVivo(raciocinioView) && !raciocinioView.webContents.isLoading()) {
    raciocinioView.webContents.send('raciocinio:evento', evento);
  }
  if (previewVisivel && raciocinioEmTurno && (!webContentsVivo(raciocinioView) || !raciocinioView.getVisible())) {
    mostrarRaciocinioView();
  }
}

(function carregarRaciocinioGuardado() {
  const guardado = _lerRaciocinioDoDisco(raciocinioArea);
  if (!guardado) return;
  raciocinioBuffer = guardado.buffer;
  raciocinioRecolhido = guardado.recolhido;
  raciocinioLargo = guardado.largo;
})();

function avisarRecolhaDoRaciocinio(recolhido) {
  if (!webContentsVivo(raciocinioView)) return;
  if (raciocinioView.webContents.isLoading()) return;
  raciocinioView.webContents.send('raciocinio:recolhido', !!recolhido);
}

function avisarLargoDoRaciocinio(largo) {
  if (!webContentsVivo(raciocinioView)) return;
  if (raciocinioView.webContents.isLoading()) return;
  raciocinioView.webContents.send('raciocinio:largo', !!largo);
}

function avisarEscalaDoRaciocinio() {
  if (!webContentsVivo(raciocinioView)) return;
  if (raciocinioView.webContents.isLoading()) return;
  const zoom = raciocinioView.webContents.getZoomFactor() || 1;
  raciocinioView.webContents.send('raciocinio:escala', zoom);
}

function avisarAnimacaoDoRaciocinio(animando) {
  if (!webContentsVivo(raciocinioView)) return;
  if (raciocinioView.webContents.isLoading()) return;
  raciocinioView.webContents.send('raciocinio:animando', !!animando);
}

function definirRecolhaDoRaciocinio(recolhido) {
  const alvo = !!recolhido;
  const mudou = alvo !== raciocinioRecolhido;
  raciocinioRecolhido = alvo;
  _guardarAreaDoRaciocinio();
  if (!webContentsVivo(raciocinioView) || raciocinioSaindo) return;
  if (!raciocinioView.getVisible()) {
    avisarRecolhaDoRaciocinio(alvo);
    return;
  }
  if (!mudou) return;
  if (alvo) {
    avisarRecolhaDoRaciocinio(true);
    definirCaixaDoRaciocinio(caixaDeToqueDoRaciocinio(), RACIOCINIO_CAIXA_MS);
    return;
  }
  definirCaixaDoRaciocinio(caixaDeToqueDoRaciocinio(), RACIOCINIO_CAIXA_MS);
}

function definirLargoDoRaciocinio(largo) {
  const alvo = !!largo;
  const mudou = alvo !== raciocinioLargo;
  raciocinioLargo = alvo;
  _guardarAreaDoRaciocinio();
  avisarLargoDoRaciocinio(alvo);
  if (!mudou) return;
  if (!webContentsVivo(raciocinioView) || raciocinioSaindo) return;
  if (!raciocinioView.getVisible()) return;
  definirCaixaDoRaciocinio(caixaDeToqueDoRaciocinio(), RACIOCINIO_CAIXA_MS);
}

function definirCaixaDoRaciocinio(destino, duracao) {
  if (!webContentsVivo(raciocinioView)) return;
  const animava = !!raciocinioAnimando;
  if (raciocinioAnimando) {
    clearInterval(raciocinioAnimando);
    raciocinioAnimando = null;
  }
  const inicio = raciocinioView.getBounds();
  if (mesmoRect(inicio, destino) || !(duracao > 0)) {
    if (!mesmoRect(inicio, destino)) raciocinioView.setBounds(destino);
    reaverFocoDaPagina([0]);
    if (animava) avisarAnimacaoDoRaciocinio(false);
    avisarRecolhaDoRaciocinio(raciocinioRecolhido);
    return;
  }
  avisarAnimacaoDoRaciocinio(true);
  const partida = Date.now();
  raciocinioAnimando = setInterval(() => {
    if (!webContentsVivo(raciocinioView)) {
      clearInterval(raciocinioAnimando);
      raciocinioAnimando = null;
      return;
    }
    const avanco = curvaDaCaixa(Math.min(1, (Date.now() - partida) / duracao));
    if (avanco >= 1) {
      clearInterval(raciocinioAnimando);
      raciocinioAnimando = null;
      if (!mesmoRect(raciocinioView.getBounds(), destino)) raciocinioView.setBounds(destino);
      reaverFocoDaPagina([0]);
      avisarAnimacaoDoRaciocinio(false);
      avisarRecolhaDoRaciocinio(raciocinioRecolhido);
      return;
    }
    const quadro = {
      x: Math.round(inicio.x + (destino.x - inicio.x) * avanco),
      y: Math.round(inicio.y + (destino.y - inicio.y) * avanco),
      width: Math.round(inicio.width + (destino.width - inicio.width) * avanco),
      height: Math.round(inicio.height + (destino.height - inicio.height) * avanco)
    };
    if (!mesmoRect(raciocinioView.getBounds(), quadro)) raciocinioView.setBounds(quadro);
  }, RACIOCINIO_QUADRO_MS);
}

function curvaDaCaixa(tempo) {
  const acharT = (x) => {
    let baixo = 0;
    let alto = 1;
    let meio = x;
    for (let passo = 0; passo < 12; passo++) {
      const atual = 3 * (1 - meio) * (1 - meio) * meio * 0.4 + 3 * (1 - meio) * meio * meio * 0.2 + meio * meio * meio;
      if (atual < x) baixo = meio;
      else alto = meio;
      meio = (baixo + alto) / 2;
    }
    return meio;
  };
  const t = Math.max(0, Math.min(1, Number(tempo) || 0));
  if (t <= 0) return 0;
  if (t >= 1) return 1;
  const s = acharT(t);
  return 3 * (1 - s) * s * s + s * s * s;
}

function urlDoAlvo(texto) {
  const temEsquema = /^[a-z][a-z0-9+.-]*:\/\//i.test(texto);
  if (temEsquema || /^(localhost|127\.0\.0\.1):/i.test(texto)) {
    return { remoto: true, url: temEsquema ? texto : 'http://' + texto, caminho: '' };
  }
  if (/^[a-z]:[\\/]/i.test(texto) || texto.startsWith('\\\\') || texto.startsWith('/')) {
    const caminho = path.resolve(texto);
    return { remoto: false, url: 'file:///' + caminho.replace(/\\/g, '/'), caminho: caminho };
  }
  return null;
}

function urlComparavel(url) {
  const texto = String(url || '').trim();
  try {
    const alvo = new URL(texto);
    if (/^file:/i.test(alvo.protocol)) return 'file://' + decodeURIComponent(alvo.pathname).toLowerCase();
    return alvo.href;
  } catch (e) {
    return texto;
  }
}

function mesmoAlvoCarregado(wc, url) {
  const atual = wc.getURL();
  if (!atual) return false;
  if (atual === url) return true;
  return urlComparavel(atual) === urlComparavel(url);
}

function carregarNoPreview(alvo, mostrarVista, area, abaId, anon) {
  const texto = String(alvo || '').trim();
  if (!texto) return { ok: false, erro: 'Endereco vazio.' };
  const destino = urlDoAlvo(texto);
  if (!destino) return { ok: false, erro: 'Endereco invalido: ' + texto };
  const tipo = tipoDoAlvo(texto);
  const dona = areaDaPreview(area);
  let id = String(abaId || '');
  if (!id) id = acharAbaComAlvo(dona, destino.url) || ABA_PADRAO;
  let view = viewDaAba(id, dona);
  if (!view) {
    const origem = acharAbaComAlvo(dona, destino.url);
    if (origem && origem !== id) moverViewDaAba(dona, origem, id);
    view = viewDaAba(id, dona);
  }
  if (!view) view = criarViewDaAba(id, tipo, dona, anon);
  if (mostrarVista !== false) mostrarSoAVista(id, dona);
  else previewAtiva.set(dona, id);
  const wc = view.webContents;
  if (mesmoAlvoCarregado(wc, destino.url)) {
    enviarEstadoDoPreview(view);
    return { ok: true, alvo: destino.url, reutilizado: true };
  }
  if (destino.remoto) wc.loadURL(destino.url);
  else wc.loadFile(destino.caminho);
  return { ok: true, alvo: destino.url };
}

const PRAZO_DA_SONDA_MS = 1500;

function mesmaPagina(atual, destino) {
  try {
    const a = new URL(atual);
    const b = new URL(destino);
    return a.origin === b.origin && a.pathname === b.pathname && a.search === b.search;
  } catch (e) {
    return false;
  }
}

function paginaResponde(view, limite) {
  if (!webContentsVivo(view)) return Promise.resolve(true);
  const sonda = view.webContents.executeJavaScript('1').then(() => true, () => true);
  const prazo = new Promise((resolve) => setTimeout(() => resolve(false), limite));
  return Promise.race([sonda, prazo]);
}

async function carregarRespeitandoPaginaPresa(alvo, area, abaId, anon) {
  const destino = String(alvo || '').trim();
  const resolvido = urlDoAlvo(destino);
  const dona = areaDaPreview(area);
  const id = String(abaId || '') || ativaDaArea(dona) || ABA_PADRAO;
  const view = viewDaAba(id, dona);
  const atual = view && resolvido ? view.webContents.getURL() : '';
  const mesma = !!atual && mesmaPagina(atual, resolvido.url);
  const repetida = mesma && mesmoAlvoCarregado(view.webContents, resolvido.url);
  if (mesma && !repetida) {
    const respondeu = await paginaResponde(view, PRAZO_DA_SONDA_MS);
    if (!respondeu) descartarPreviewView(id, dona);
  }
  return carregarNoPreview(alvo, true, area, id, anon);
}

function recarregarPreview() {
  const view = previewVivo();
  if (!view) return { ok: false, erro: 'Nenhuma pagina carregada no preview.' };
  view.webContents.reload();
  return { ok: true };
}

function navegarPreview(passo) {
  const view = previewVivo();
  if (!view) return { ok: false, erro: 'Nenhuma pagina carregada no preview.' };
  const historico = view.webContents.navigationHistory;
  if (!historico) return { ok: false, erro: 'Historico indisponivel nesta versao do Electron.' };
  if (passo < 0) {
    if (!historico.canGoBack()) return { ok: false, erro: 'Nao ha pagina anterior.' };
    historico.goBack();
  } else {
    if (!historico.canGoForward()) return { ok: false, erro: 'Nao ha pagina seguinte.' };
    historico.goForward();
  }
  return { ok: true };
}

function normalizarZoom(valor) {
  const numero = Number(valor);
  if (!Number.isFinite(numero) || numero < ZOOM_MINIMO || numero > ZOOM_MAXIMO) return null;
  return numero;
}

function lerZoomPersistido() {
  try {
    const dados = JSON.parse(fs.readFileSync(CAMINHO_SETTINGS, 'utf8'));
    return normalizarZoom((dados.interface || {}).zoom) || 1;
  } catch (erro) {
    return 1;
  }
}

function gravarZoom(valor) {
  let dados = {};
  try {
    const lido = JSON.parse(fs.readFileSync(CAMINHO_SETTINGS, 'utf8'));
    if (lido && typeof lido === 'object' && !Array.isArray(lido)) dados = lido;
  } catch (erro) {
    dados = {};
  }
  dados.interface = Object.assign({}, dados.interface, { zoom: valor });
  const temporario = CAMINHO_SETTINGS + '.tmp';
  try {
    fs.mkdirSync(path.dirname(CAMINHO_SETTINGS), { recursive: true });
    fs.writeFileSync(temporario, JSON.stringify(dados, null, 2), 'utf8');
    fs.renameSync(temporario, CAMINHO_SETTINGS);
    return true;
  } catch (erro) {
    return false;
  }
}

function aplicarZoomAoPreview() {
  for (const view of todasAsViews()) {
    try {
      view.webContents.setZoomFactor(zoomDaInterface);
    } catch (erro) {}
  }
}

function aplicarZoomAoRaciocinio() {
  if (!webContentsVivo(raciocinioView)) return;
  try {
    raciocinioView.webContents.setZoomFactor(zoomDaInterface);
    raciocinioView.setBorderRadius(Math.round(RACIOCINIO_RAIO_JANELA * zoomDaInterface));
  } catch (erro) {}
  avisarEscalaDoRaciocinio();
  aplicarLimitesDoRaciocinio();
}

function definirZoomDaInterface(valor, avisar) {
  const zoom = normalizarZoom(valor);
  if (zoom === null) return { ok: false, erro: 'Zoom fora do intervalo: ' + valor };
  zoomDaInterface = zoom;
  if (mainWindow && !mainWindow.isDestroyed()) mainWindow.webContents.setZoomFactor(zoom);
  aplicarZoomAoPreview();
  aplicarZoomAoRaciocinio();
  gravarZoom(zoom);
  if (avisar !== false) {
    enviarParaJanela('menu:set-zoom', zoom);
  }
  return { ok: true, zoom: zoom };
}

function passoDeZoom(direcao) {
  let indice = PASSOS_DE_ZOOM.findIndex((v) => Math.abs(v - zoomDaInterface) < 0.001);
  if (indice === -1) indice = PASSOS_DE_ZOOM.indexOf(1);
  const alvo = Math.min(PASSOS_DE_ZOOM.length - 1, Math.max(0, indice + direcao));
  return definirZoomDaInterface(PASSOS_DE_ZOOM[alvo]);
}

async function escolherFicheiroDoPreview(raiz) {
  const opcoes = {
    properties: ['openFile'],
    filters: [
      { name: 'Paginas web', extensions: ['html', 'htm', 'svg'] },
      { name: 'Todos os ficheiros', extensions: ['*'] }
    ]
  };
  if (raiz) opcoes.defaultPath = raiz;
  const resultado = await dialog.showOpenDialog(mainWindow, opcoes);
  if (resultado.canceled || !resultado.filePaths.length) return { ok: false, cancelado: true };
  return carregarNoPreview(resultado.filePaths[0]);
}

function abrirPreviewNoNavegador() {
  const view = previewVivo();
  const url = view ? view.webContents.getURL() : '';
  if (!url) return { ok: false, erro: 'Nada para abrir no navegador.' };
  shell.openExternal(url);
  return { ok: true, url: url };
}

function abrirDevToolsDoPreview() {
  const view = previewVivo() || criarViewDaAba(ABA_PADRAO, 'web', raciocinioArea);
  const wc = view.webContents;
  try {
    if (wc.debugger.isAttached()) wc.debugger.detach();
  } catch (e) {}
  wc.openDevTools({ mode: 'detach' });
  wc.once('devtools-closed', () => {
    prepararDepurador(view);
    instalarShimDeRaf(view);
  });
  return { ok: true };
}

const ACOES_DO_PREVIEW = {
  recarregar: () => recarregarPreview(),
  ferramentas: (valor) => definirFerramentasDoPreview(valor),
  voltar: () => navegarPreview(-1),
  avancar: () => navegarPreview(1),
  ficheiro: (valor) => escolherFicheiroDoPreview(valor),
  externo: () => abrirPreviewNoNavegador(),
  devtools: () => abrirDevToolsDoPreview()
};

function executarAcaoDoPreview(acao, valor) {
  const executar = ACOES_DO_PREVIEW[acao];
  if (!executar) return { ok: false, erro: 'Acao desconhecida: ' + acao };
  return executar(valor);
}

function aplicarFerramentasDaView(view) {
  if (!webContentsVivo(view)) return;
  const detalhe = previewFerramentas ? 'true' : 'false';
  view.webContents
    .executeJavaScript("document.dispatchEvent(new CustomEvent('axio-ferramentas', { detail: " + detalhe + " }))")
    .catch(() => {});
}

function aplicarFerramentasDoPreview() {
  for (const view of todasAsViews()) aplicarFerramentasDaView(view);
}

function definirFerramentasDoPreview(ligado) {
  previewFerramentas = !!ligado;
  aplicarFerramentasDoPreview();
  return { ok: true, ligado: previewFerramentas };
}

app.on('ready', () => {
  _apagarAnonsPendentes();
  ipcMain.handle('select-folder', async (e, pastaAtual) => {
    const opcoes = { properties: ['openDirectory'] };
    if (pastaAtual) opcoes.defaultPath = pastaAtual;
    const result = await dialog.showOpenDialog(mainWindow, opcoes);
    return result.filePaths[0];
  });

  ipcMain.handle('preview:carregar', (e, alvo, area, abaId, anon) => (
    veioDaJanelaPrincipal(e) ? carregarRespeitandoPaginaPresa(alvo, area, abaId, anon) : { ok: false, erro: 'Origem nao autorizada.' }
  ));
  ipcMain.on('preview:abas', (e, area, abas, ativa) => {
    if (veioDaJanelaPrincipal(e)) sincronizarAbasDaArea(area, abas, ativa);
  });
  ipcMain.on('preview:anon-apagar', (e, anon) => {
    if (veioDaJanelaPrincipal(e)) limparParticaoAnonima(anon);
  });
  ipcMain.on('preview:ficheiro-criado', (e, dados) => {
    if (!conteudoDoPreview(e.sender)) return;
    enviarParaJanela('explorer:atualizar', { area: String((dados && dados.area) || '') });
  });
  ipcMain.handle('preview:acao', (e, acao, valor) => (
    veioDaJanelaPrincipal(e) ? executarAcaoDoPreview(acao, valor) : { ok: false, erro: 'Origem nao autorizada.' }
  ));
  ipcMain.handle('preview:descartar', (e, area) => {
    if (!veioDaJanelaPrincipal(e)) return { ok: false, erro: 'Origem nao autorizada.' };
    descartarPreviewView(null, area);
    return { ok: true };
  });
  ipcMain.on('preview:limites', (e, limites) => {
    if (veioDaJanelaPrincipal(e)) aplicarLimitesDoPreview(limites);
  });
  ipcMain.on('preview:visivel', (e, visivel) => {
    if (veioDaJanelaPrincipal(e)) definirVisibilidadeDoPreview(!!visivel);
  });
  ipcMain.on('preview:oculto', (e, motivo) => {
    if (veioDaJanelaPrincipal(e)) previewOcultoPor = String(motivo || '');
  });
  ipcMain.on('raciocinio:evento', (e, evento) => {
    if (veioDaJanelaPrincipal(e)) alimentarRaciocinio(evento);
  });
  ipcMain.on('raciocinio:area', (e, chave) => {
    if (veioDaJanelaPrincipal(e)) trocarAreaDoRaciocinio(chave);
  });
  ipcMain.on('raciocinio:alternar', (e) => {
    if (!webContentsVivo(raciocinioView)) return;
    if (e.sender !== raciocinioView.webContents) return;
    definirRecolhaDoRaciocinio(!raciocinioRecolhido);
  });
  ipcMain.on('raciocinio:largo', (e) => {
    if (!webContentsVivo(raciocinioView)) return;
    if (e.sender !== raciocinioView.webContents) return;
    definirLargoDoRaciocinio(!raciocinioLargo);
  });
  function montarMenu() {
    const menu = Menu.buildFromTemplate([
      {
        label: 'Exibir',
        submenu: [
          {
            label: 'Tema do Dock',
            submenu: [
              { label: 'Dark', type: 'radio', checked: temaAtual === 'dark', click: () => setTema('dark') },
              { label: 'Cinza Espacial', type: 'radio', checked: temaAtual === 'espacial', click: () => setTema('espacial') }
            ]
          },
          {
            label: 'Zoom',
            submenu: [
              { label: 'Aumentar', accelerator: 'CmdOrCtrl+=', click: () => passoDeZoom(1) },
              { label: 'Diminuir', accelerator: 'CmdOrCtrl+-', click: () => passoDeZoom(-1) },
              { label: 'Repor 100%', accelerator: 'CmdOrCtrl+0', click: () => definirZoomDaInterface(1) }
            ]
          },
          { type: 'separator' },
          { role: 'reload', label: 'Recarregar' },
          { role: 'forceReload', label: 'Recarregar ignorando cache', accelerator: 'CmdOrCtrl+Shift+R' },
          { type: 'separator' },
          { label: 'Reiniciar Backend', accelerator: 'CmdOrCtrl+Shift+B', click: () => { restartFlask().catch(() => {}); } }
        ]
      },
      {
        label: 'Ferramentas',
        submenu: [
          { role: 'toggleDevTools', label: 'Dev Tools' },
          { type: 'separator' },
          { label: inspectAtivo ? 'Modo Inspecionar  ✓' : 'Modo Inspecionar', click: () => pedirInspect(!inspectAtivo) },
          {
            label: 'C++',
            submenu: [
              grupoDeCompilacaoDoMenu(),
              { type: 'separator' },
              { label: asanAtivo ? 'Depurar com AddressSanitizer  ✓' : 'Depurar com AddressSanitizer', click: () => pedirAsan(!asanAtivo) }
            ]
          }
        ]
      }
    ]);
    Menu.setApplicationMenu(menu);
  }

  function setTema(tema, enviar) {
    temaAtual = (tema === 'espacial') ? 'espacial' : 'dark';
    montarMenu();
    if (enviar !== false) {
      enviarParaJanela('menu:set-tema', temaAtual);
    }
  }

  function pedirInspect(ativo) {
    inspectAtivo = !!ativo;
    montarMenu();
    enviarParaJanela('menu:set-inspect', inspectAtivo);
    inspecionarPreview(previewVivo(), inspectAtivo).catch(() => {});
  }

  function pedirAsan(ativo) {
    asanAtivo = !!ativo;
    montarMenu();
    enviarParaJanela('menu:set-asan', asanAtivo);
  }

  function grupoDeCompilacaoDoMenu() {
    const configuracoes = (plataforma) => [
      { label: 'Debug', click: () => pedirCompilar('debug', plataforma) },
      { label: 'Release', click: () => pedirCompilar('release', plataforma) },
      { label: 'AddressSanitizer', click: () => pedirCompilar('asan', plataforma) }
    ];
    if (plataformasDoBuild.length > 1) {
      return {
        label: 'Compilar',
        submenu: plataformasDoBuild.map((p) => ({
          label: p === plataformaDoBuild ? p + ' (do projeto)' : p,
          submenu: configuracoes(p)
        }))
      };
    }
    const unica = plataformasDoBuild[0] || plataformaDoBuild;
    return { label: unica ? 'Compilar (' + unica + ')' : 'Compilar', submenu: configuracoes(unica) };
  }

  function pedirCompilar(configuracao, plataforma) {
    enviarParaJanela('menu:compilar', configuracao, plataforma || '');
  }

  function executarAcaoDoMenu(acao, valor) {
    if (!mainWindow || mainWindow.isDestroyed()) return;
    if (acao === 'tema') return setTema(valor);
    if (acao === 'reload') return mainWindow.webContents.reload();
    if (acao === 'reload-sem-cache') return mainWindow.webContents.reloadIgnoringCache();
    if (acao === 'reiniciar-backend') return restartFlask().catch(() => {});
    if (acao === 'devtools') return mainWindow.webContents.toggleDevTools();
    if (acao === 'inspect') return pedirInspect(!inspectAtivo);
    if (acao === 'asan') return pedirAsan(!asanAtivo);
    if (acao === 'zoom') return definirZoomDaInterface(valor);
  }

  ipcMain.on('menu:acao', (e, acao, valor) => {
    if (veioDaJanelaPrincipal(e)) executarAcaoDoMenu(acao, valor);
  });

  ipcMain.on('interface:reiniciar', (e) => {
    if (!veioDaJanelaPrincipal(e)) return;
    if (oPrincipalMudouDepoisDoArranque()) {
      reiniciarAplicacao();
      return;
    }
    restartFlask().catch(() => {});
  });

  ipcMain.handle('menu:zoom-atual', (e) => (
    veioDaJanelaPrincipal(e)
      ? { ok: true, zoom: zoomDaInterface, minimo: ZOOM_MINIMO, maximo: ZOOM_MAXIMO }
      : { ok: false, erro: 'Origem nao autorizada.' }
  ));

  ipcMain.on('tema:set', (e, tema) => setTema(tema, false));
  ipcMain.on('inspect:set', (e, ativo) => {
    inspectAtivo = !!ativo;
    montarMenu();
    if (e.sender && !e.sender.isDestroyed()) e.sender.send('menu:set-inspect', inspectAtivo);
    inspecionarPreview(previewVivo(), inspectAtivo).catch(() => {});
  });
  ipcMain.on('asan:set', (e, ativo) => {
    asanAtivo = !!ativo;
    montarMenu();
  });
  ipcMain.on('build:plataforma', (e, dados) => {
    if (!veioDaJanelaPrincipal(e)) return;
    const nova = String((dados || {}).plataforma || '');
    const novas = ((dados || {}).plataformas || []).map(String);
    if (nova === plataformaDoBuild && novas.join() === plataformasDoBuild.join()) return;
    plataformaDoBuild = nova;
    plataformasDoBuild = novas;
    montarMenu();
  });
  setTema('dark', false);

  iniciarPonte({
    obterPreview: (area) => previewVivo(area),
    obterJanela: () => (mainWindow && !mainWindow.isDestroyed() ? mainWindow : null),
    aoUsar: (acao, interage, area) => {
      const dona = String(area || '');
      avisarPreview('preview:uso', { acao: acao, interage: !!interage, area: dona });
      if (daAreaAtiva(dona)) mostrarRaciocinioView();
    },
    aoInspecionar: (info) => {
      if (info && info.sair) {
        if (inspectAtivo) pedirInspect(false);
        return;
      }
      enviarParaJanela('preview:inspecao', info);
    },
    revelarParaCaptura: async (view) => {
      if (!webContentsVivo(view) || vistasVisiveis.has(view)) return false;
      view.__axioCapturando = true;
      aplicarVisibilidadeDaView(view, true);
      return true;
    },
    esconderDepoisDaCaptura: (view) => {
      if (!view) return;
      delete view.__axioCapturando;
      reaplicarVisibilidadeDoPreview();
    },
    acoesDeFora: {
      carregar: (view, params) => {
        const area = String((params && params.area) || '');
        const daArea = daAreaAtiva(area);
        if (daArea) mostrarRaciocinioView();
        const resultado = carregarNoPreview(params.alvo, daArea, area);
        if (resultado && resultado.ok && resultado.alvo) {
          avisarPreview('preview:alvo', { alvo: resultado.alvo, area: areaDaPreview(area) });
          if (!daArea) resultado.aviso = 'A pagina ficou carregada na area dela e abre quando essa area estiver a frente.';
        }
        return resultado;
      },
      mostrar: async (view, params) => {
        const area = String((params && params.area) || '');
        if (!daAreaAtiva(area)) {
          return { ok: true, visivel: false, aviso: 'A janela nao foi trazida para a frente: a area que pediu nao e a que esta a vista.' };
        }
        const frente = trazerParaFrente();
        if (!frente || !frente.ok) return frente || { ok: false, erro: 'A janela principal nao esta disponivel.' };
        avisarPreview('preview:mostrar', { area: areaDaPreview(area) });
        await new Promise((resolver) => setTimeout(resolver, 500));
        const alvo = previewVivo(area);
        const visivel = !!alvo && vistasVisiveis.has(alvo);
        return { ok: true, visivel: visivel, oculto_por: visivel ? '' : previewOcultoPor };
      },
      agentes: (view, params) => overlayDosAgentes.atualizar(params)
    }
  }, async (porta, token) => {
    pontePorta = porta;
    ponteToken = token;
    if (porta) console.log(`[main] Ponte do preview a escutar em 127.0.0.1:${porta}`);
    await killProcessOnPort(5000);
    if (quitting) return;
    createWindow();
    startFlask();
    esperarServidorECarregar();
  });
});

app.on('window-all-closed', function () {
  if (process.platform !== 'darwin') {
    app.quit();
  }
});

app.on('quit', () => {
  quitting = true;
  pararPonte();
  overlayDosAgentes.destruir();
  if (flaskProcess) {
    if (process.platform === 'win32') {
      encerrarArvore(flaskProcess.pid);
    } else {
      console.log(`[main] quit: finalizando Flask PID=${flaskProcess.pid}...`);
      try { flaskProcess.kill(); } catch (e) { console.log(`[main] quit: kill falhou (${e.message})`); }
    }
  } else {
    console.log('[main] quit: nenhum Flask em execucao para finalizar.');
  }
  matarPortaAgora(5000);
});

app.on('activate', function () {
  if (mainWindow === null) {
    createWindow();
  }
});
