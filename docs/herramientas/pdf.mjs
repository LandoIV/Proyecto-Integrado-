// Convierte un documento HTML de docs/ en PDF A4 con número de página (Edge headless + DevTools, sin dependencias).
//   node docs/herramientas/pdf.mjs docs/informe_final.html docs/Informe_Final_SGR.pdf "Informe Final · SGR"
import { spawn } from "node:child_process";
import { mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { pathToFileURL } from "node:url";

const [entrada, salida, pie = "SGR · Sistema de Gestión de Resultados"] = process.argv.slice(2);
if (!entrada || !salida) {
  console.error("Uso: node pdf.mjs <entrada.html> <salida.pdf> [texto del pie]");
  process.exit(1);
}
const PUERTO = 9334;
const espera = (ms) => new Promise((r) => setTimeout(r, ms));
const perfil = mkdtempSync(join(tmpdir(), "sgr-pdf-"));
const edge = spawn("C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
  ["--headless=new", `--remote-debugging-port=${PUERTO}`, `--user-data-dir=${perfil}`, "--no-first-run",
   "--allow-file-access-from-files", "about:blank"], { stdio: "ignore" });

let ws, sec = 0;
const pendientes = new Map(), oyentes = [];
for (let i = 0; i < 40 && !ws; i++) {
  try {
    const pagina = (await (await fetch(`http://127.0.0.1:${PUERTO}/json/list`)).json()).find((o) => o.type === "page");
    if (pagina) {
      ws = new WebSocket(pagina.webSocketDebuggerUrl);
      await new Promise((r) => ws.addEventListener("open", r));
      ws.addEventListener("message", (ev) => {
        const m = JSON.parse(ev.data);
        if (m.id && pendientes.has(m.id)) { pendientes.get(m.id)(m); pendientes.delete(m.id); }
        else oyentes.forEach((f) => f(m));
      });
    }
  } catch { /* Edge aún no está listo */ }
  if (!ws) await espera(250);
}
if (!ws) throw new Error("No se pudo conectar con Edge");
const cdp = (method, params = {}) => new Promise((r) => { const id = ++sec; pendientes.set(id, r); ws.send(JSON.stringify({ id, method, params })); });

await cdp("Page.enable");
const cargado = new Promise((r) => oyentes.push((m) => m.method === "Page.loadEventFired" && r()));
await cdp("Page.navigate", { url: pathToFileURL(resolve(entrada)).href });
await cargado;
await espera(800);

const estilo = "font-family:Segoe UI,Arial,sans-serif;font-size:8px;color:#5c636a;width:100%;padding:0 20mm 0 22mm;display:flex;justify-content:space-between";
const r = await cdp("Page.printToPDF", {
  printBackground: true,
  preferCSSPageSize: true,
  displayHeaderFooter: true,
  headerTemplate: "<span></span>",
  footerTemplate: `<div style="${estilo}"><span>${pie}</span><span>Página <span class="pageNumber"></span> de <span class="totalPages"></span></span></div>`,
});
if (r.error) throw new Error(r.error.message);
writeFileSync(salida, Buffer.from(r.result.data, "base64"));
console.log(`PDF generado: ${salida}`);
// Cierra Edge con todos sus procesos hijos (en Windows, kill() solo detiene el proceso principal).
await Promise.race([cdp("Browser.close"), espera(2000)]);
ws.close();
if (process.platform === "win32") spawn("taskkill", ["/T", "/F", "/PID", String(edge.pid)], { stdio: "ignore" });
else edge.kill();
