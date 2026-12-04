// Genera capturas reales del SGR en ejecución (Edge headless + protocolo DevTools, sin dependencias).
//   node docs/herramientas/capturas.mjs http://127.0.0.1:8000
import { spawn } from "node:child_process";
import { mkdirSync, readFileSync, writeFileSync, mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, dirname } from "node:path";
import { fileURLToPath } from "node:url";

const BASE = process.argv[2] || "http://127.0.0.1:8000";
const RAIZ = join(dirname(fileURLToPath(import.meta.url)), "..", "..");
const SALIDA = join(RAIZ, "docs", "capturas");
mkdirSync(SALIDA, { recursive: true });
const env = Object.fromEntries(readFileSync(join(RAIZ, ".env"), "utf8").split(/\r?\n/)
  .filter((l) => l.includes("=") && !l.startsWith("#")).map((l) => [l.split("=")[0].trim(), l.slice(l.indexOf("=") + 1).trim()]));
const CLAVE = env.DEMO_PASSWORD;

const ESCRITORIO = { width: 1366, height: 820, mobile: false };
const MOVIL = { width: 390, height: 844, mobile: true };
const PLAN = [
  { usuario: null, capturas: [["01_login", "/ingresar/", ESCRITORIO, 700]] },
  { usuario: "12345678-5", capturas: [
    ["02_dashboard_coordinador", "/", ESCRITORIO, 1500],
    ["03_metas_periodo", "/metas/", ESCRITORIO, 1100],
    ["04_asignar_metas", "/metas/1/asignar/4/", ESCRITORIO, 820],
    ["05_usuarios", "/usuarios/", ESCRITORIO, 820],
    ["06_auditoria", "/auditoria/", ESCRITORIO, 820],
  ] },
  { usuario: "15098765-2", capturas: [
    ["07_panel_funcionario", "/", ESCRITORIO, 1300],
    ["08_tubo", "/gestion/tubo/", ESCRITORIO, 1000],
    ["09_tubo_busqueda", "/gestion/tubo/?q=luminaria", ESCRITORIO, 700],
    ["10_compromiso_detalle", "/gestion/tubo/5/", ESCRITORIO, 1100],
    ["11_actividad_nueva", "/gestion/actividades/nueva/", ESCRITORIO, 1200],
    ["12_actividades", "/gestion/actividades/", ESCRITORIO, 820],
    ["20_movil_inicio", "/m/", MOVIL, 844],
    ["21_movil_tubo", "/m/tubo/", MOVIL, 844],
    ["22_movil_compromiso", "/m/tubo/8/", MOVIL, 844],
    ["23_movil_actividad", "/m/actividad/nueva/", MOVIL, 844],
  ] },
  { usuario: "13000000-2", capturas: [
    ["13_validaciones", "/gestion/validaciones/", ESCRITORIO, 820],
    ["14_ajustes", "/metas/ajustes/", ESCRITORIO, 820],
    ["15_dashboard_delegado", "/", ESCRITORIO, 1500],
  ] },
];

const espera = (ms) => new Promise((r) => setTimeout(r, ms));
const perfil = mkdtempSync(join(tmpdir(), "sgr-edge-"));
const edge = spawn("C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
  ["--headless=new", "--remote-debugging-port=9333", `--user-data-dir=${perfil}`, "--hide-scrollbars", "--no-first-run", "about:blank"],
  { stdio: "ignore" });

let ws, sec = 0;
const pendientes = new Map(), oyentes = [];
async function conectar() {
  for (let i = 0; i < 40; i++) {
    try {
      const objetivos = await (await fetch("http://127.0.0.1:9333/json/list")).json();
      const pagina = objetivos.find((o) => o.type === "page");
      if (pagina) {
        ws = new WebSocket(pagina.webSocketDebuggerUrl);
        await new Promise((r) => ws.addEventListener("open", r));
        ws.addEventListener("message", (ev) => {
          const m = JSON.parse(ev.data);
          if (m.id && pendientes.has(m.id)) { pendientes.get(m.id)(m); pendientes.delete(m.id); }
          else oyentes.forEach((f) => f(m));
        });
        return;
      }
    } catch { /* Edge aún no está listo */ }
    await espera(250);
  }
  throw new Error("No se pudo conectar con Edge");
}
const cdp = (method, params = {}) => new Promise((r) => { const id = ++sec; pendientes.set(id, r); ws.send(JSON.stringify({ id, method, params })); });
const cargaCompleta = () => new Promise((r) => { const f = (m) => { if (m.method === "Page.loadEventFired") { oyentes.splice(oyentes.indexOf(f), 1); r(); } }; oyentes.push(f); });
async function ir(url) { const c = cargaCompleta(); await cdp("Page.navigate", { url: BASE + url }); await c; await espera(900); }
const evaluar = async (expr) => (await cdp("Runtime.evaluate", { expression: expr, returnByValue: true })).result.result.value;

await conectar();
await cdp("Page.enable");
await cdp("Network.enable");
for (const grupo of PLAN) {
  await cdp("Network.clearBrowserCookies");
  if (grupo.usuario) {
    await cdp("Emulation.setDeviceMetricsOverride", { ...ESCRITORIO, deviceScaleFactor: 1 });
    await ir("/ingresar/");
    const c = cargaCompleta();
    await evaluar(`document.querySelector('[name=username]').value=${JSON.stringify(grupo.usuario)};` +
      `document.querySelector('[name=password]').value=${JSON.stringify(CLAVE)}; document.querySelector('main form').submit();`);
    await c; await espera(500);
  }
  for (const [nombre, url, vista, alto] of grupo.capturas) {
    await cdp("Emulation.setDeviceMetricsOverride", { width: vista.width, height: vista.height, deviceScaleFactor: vista.mobile ? 2 : 1, mobile: vista.mobile });
    await cdp("Emulation.setUserAgentOverride", { userAgent: vista.mobile ? "Mozilla/5.0 (Linux; Android 14) Mobile Safari/537.36" : "Mozilla/5.0 (Windows NT 10.0) Edg/131" });
    await ir(url);
    const total = await evaluar("document.documentElement.scrollHeight");
    const h = Math.min(total, alto);
    const img = await cdp("Page.captureScreenshot", { format: "png", captureBeyondViewport: true, clip: { x: 0, y: 0, width: vista.width, height: h, scale: 1 } });
    writeFileSync(join(SALIDA, `${nombre}.png`), Buffer.from(img.result.data, "base64"));
    console.log(`✓ ${nombre} (${vista.width}×${h})`);
  }
}
// Cierra Edge con todos sus procesos hijos (en Windows, kill() solo detiene el proceso principal).
await Promise.race([cdp("Browser.close"), espera(2000)]);
ws.close();
if (process.platform === "win32") spawn("taskkill", ["/T", "/F", "/PID", String(edge.pid)], { stdio: "ignore" });
else edge.kill();
