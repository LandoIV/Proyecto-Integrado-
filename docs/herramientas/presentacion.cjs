// Genera la presentación de la Evaluación 4 (docs/Presentacion_SGR.pptx) con pptxgenjs.
//   npm install pptxgenjs react-icons react react-dom sharp   (en una carpeta aparte)
//   NODE_PATH=<esa carpeta>/node_modules node docs/herramientas/presentacion.cjs [ruta/apply_theme.js]
const path = require("path");
const fs = require("fs");
const pptxgen = require("pptxgenjs");
const React = require("react");
const { renderToStaticMarkup } = require("react-dom/server");
const sharp = require("sharp");
const iconos = require("react-icons/bs");

const RAIZ = path.resolve(__dirname, "..", "..");
const CAP = path.join(RAIZ, "docs", "capturas");
const SALIDA = path.join(RAIZ, "docs", "Presentacion_SGR.pptx");
const carga = JSON.parse(fs.readFileSync(path.join(RAIZ, "pruebas", "resultados_carga.json"), "utf8"));

const THEME = {
  name: "SGR Delegaciones",
  headFontFace: "Calibri",
  bodyFontFace: "Calibri",
  colors: {
    dk1: "1F2328", lt1: "FFFFFF", dk2: "6E0B12", lt2: "F3F4F6",
    accent1: "B3121B", accent2: "257DE0", accent3: "0E3D7E",
    accent4: "0AAC23", accent5: "FBB315", accent6: "DC3C3D",
    hlink: "1B64BE", folHlink: "5C636A",
  },
};
const HEX = { gris: "5C636A", rejilla: "E3E5E8", ord1: "84B9F3", ord2: "338CED", ord3: "0E3D7E", serie: "257DE0" };

async function icono(nombre, color = "FFFFFF", px = 256) {
  const Comp = iconos[nombre];
  if (!Comp) throw new Error(`Ícono inexistente: ${nombre}`);
  const svg = renderToStaticMarkup(React.createElement(Comp, { color: `#${color}`, size: px }));
  const png = await sharp(Buffer.from(svg)).png().toBuffer();
  return "image/png;base64," + png.toString("base64");
}
async function captura(nombre, recorte) {
  let img = sharp(path.join(CAP, nombre));
  const meta = await img.metadata();
  if (recorte) img = img.extract({ left: 0, top: 0, width: meta.width, height: Math.min(meta.height, recorte) });
  const buf = await img.png().toBuffer();
  const m = await sharp(buf).metadata();
  return { data: "image/png;base64," + buf.toString("base64"), ratio: m.height / m.width };
}

(async () => {
  const pres = new pptxgen();
  pres.layout = "LAYOUT_WIDE"; // 13,333 × 7,5 in
  pres.author = "Estudiante · Proyecto Integrado";
  pres.title = "SGR · Sistema de Gestión de Resultados · Evaluación 4";
  pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
  const C = pres.SchemeColor;
  const W = 13.333, M = 0.6;

  // ------------------------------------------------------------------ layouts
  pres.defineSlideMaster({
    title: "OSCURO",
    background: { color: C.text2 },
    objects: [
      { placeholder: { options: { name: "title", type: "title", x: M, y: 2.2, w: 7.4, h: 1.9, fontSize: 40, bold: true, color: C.background1, valign: "bottom", align: "left", margin: 0 }, text: "" } },
      { placeholder: { options: { name: "body", type: "body", x: M, y: 4.3, w: 7.4, h: 1.0, fontSize: 18, color: C.background1, valign: "top", align: "left", margin: 0 }, text: "" } },
    ],
  });
  pres.defineSlideMaster({
    title: "CONTENIDO",
    background: { color: C.background1 },
    margin: [0.5, 0.6, 0.6, 0.6],
    objects: [
      { placeholder: { options: { name: "title", type: "title", x: M, y: 0.35, w: W - 2 * M, h: 0.85, fontSize: 30, bold: true, color: C.text1, valign: "middle", align: "left", margin: 0 }, text: "" } },
      { text: { text: "SGR · Sistema de Gestión de Resultados · Evaluación 4", options: { x: M, y: 7.0, w: 8, h: 0.3, fontSize: 10, color: C.text1, transparency: 35, margin: 0 } } },
    ],
    slideNumber: { x: W - M - 0.8, y: 7.0, w: 0.8, h: 0.3, fontSize: 10, color: "5C636A", align: "right" },
  });

  // ------------------------------------------------------------------ utilidades de composición
  const sombra = () => ({ type: "outer", color: "000000", opacity: 0.12, blur: 6, offset: 1.5, angle: 90 });
  const tarjeta = (s, x, y, w, h, nombre, fill = C.background2) =>
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.12, fill: { color: fill }, line: { type: "none" }, objectName: nombre });
  const circulo = async (s, nombreIcono, x, y, d, fill = C.accent1, nombre = "Ícono") => {
    s.addShape(pres.shapes.OVAL, { x, y, w: d, h: d, fill: { color: fill }, line: { type: "none" }, objectName: nombre + " (fondo)" });
    s.addImage({ data: await icono(nombreIcono), x: x + d * 0.24, y: y + d * 0.24, w: d * 0.52, h: d * 0.52, objectName: nombre, altText: nombre });
  };
  const texto = (s, t, o) => s.addText(t, { isTextBox: true, margin: 0, color: C.text1, fontSize: 14, valign: "top", ...o });
  const imagen = (s, cap, x, y, w, nombre, alt) =>
    s.addImage({ data: cap.data, x, y, w, h: w * cap.ratio, objectName: nombre, altText: alt, shadow: sombra() });
  const fuenteGraf = { catAxisLabelFontFace: "+mn-lt", valAxisLabelFontFace: "+mn-lt", dataLabelFontFace: "+mn-lt",
    legendFontFace: "+mn-lt", titleFontFace: "+mn-lt", catAxisLabelFontSize: 12, valAxisLabelFontSize: 11,
    dataLabelFontSize: 11, legendFontSize: 12, catAxisLabelColor: "1F2328", valAxisLabelColor: HEX.gris,
    dataLabelColor: "1F2328", valGridLine: { color: HEX.rejilla, size: 0.75 }, catGridLine: { style: "none" },
    catAxisLineShow: false, valAxisLineShow: false };

  const caps = {
    dashboard: await captura("02_dashboard_coordinador.png", 860),
    panel: await captura("07_panel_funcionario.png", 700),
    tubo: await captura("08_tubo.png", 640),
    movilInicio: await captura("20_movil_inicio.png"),
    movilTubo: await captura("21_movil_tubo.png"),
    movilCompromiso: await captura("22_movil_compromiso.png"),
  };

  // ================================================================== 1. Portada
  pres.addSection({ title: "Inicio" });
  let s = pres.addSlide({ masterName: "OSCURO", sectionTitle: "Inicio" });
  s.addText("SGR · Sistema de Gestión de Resultados", { placeholder: "title" });
  s.addText([
    { text: "Delegaciones Municipales · web, app móvil y base de datos", options: { breakLine: true } },
    { text: "Proyecto Integrado · Evaluación 4", options: { fontSize: 16, transparency: 25 } },
  ], { placeholder: "body" });
  texto(s, "[Nombre del estudiante]  ·  [Docente]  ·  [Sede]  ·  Diciembre de 2026",
    { x: M, y: 6.55, w: 8, h: 0.4, fontSize: 14, color: C.background1, transparency: 20, objectName: "Datos de portada" });
  const hPortada = 5.0, wPortada = hPortada / caps.movilInicio.ratio, xMarco = W - M - 0.6 - wPortada - 0.4;
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: xMarco, y: 1.1, w: wPortada + 0.4, h: hPortada + 0.4, rectRadius: 0.15, fill: { color: C.background1 }, line: { type: "none" }, objectName: "Marco de la app" });
  s.addImage({ data: caps.movilInicio.data, x: xMarco + 0.2, y: 1.3, w: wPortada, h: hPortada,
    objectName: "Captura de la app móvil", altText: "Inicio de la app móvil del SGR con el semáforo del funcionario" });
  s.addNotes(`(0:30) Buenos días. Mi nombre es [nombre] y presento el SGR, el Sistema de Gestión de Resultados que desarrollé para las Delegaciones Municipales.
Es una plataforma web con una app móvil instalable y una base de datos PostgreSQL. En los próximos minutos muestro el problema, la solución, una demostración en video de las ocho funcionalidades, los resultados de las pruebas y el plan de mantención.`);

  // ================================================================== 2. Problema
  pres.addSection({ title: "Diagnóstico y propuesta" });
  s = pres.addSlide({ masterName: "CONTENIDO", sectionTitle: "Diagnóstico y propuesta" });
  s.addText("El problema: la gestión vivía en matrices de Excel", { placeholder: "title" });
  const problemas = [
    ["BsFiles", "Datos duplicados", "Una planilla por funcionario, consolidada a mano al cierre."],
    ["BsEyeSlash", "Sin trazabilidad", "No se sabía quién cambió un registro ni cuándo."],
    ["BsCalendarX", "Compromisos dispersos", "Cuadernos y planillas personales; vencían sin aviso."],
    ["BsFileEarmarkX", "Sin evidencias", "Ninguna gestión tenía respaldo asociado."],
    ["BsHourglassSplit", "Medición tardía", "El cumplimiento se conocía cuando ya no había margen."],
  ];
  for (const [i, [ic, t, d]] of problemas.entries()) {
    const y = 1.45 + i * 1.05;
    await circulo(s, ic, M, y, 0.75, C.accent1, `Ícono: ${t}`);
    texto(s, t, { x: M + 1.0, y: y + 0.02, w: 6.4, h: 0.38, fontSize: 18, bold: true, objectName: `Problema ${i + 1}` });
    texto(s, d, { x: M + 1.0, y: y + 0.4, w: 6.4, h: 0.35, fontSize: 14, color: "5C636A", objectName: `Detalle problema ${i + 1}` });
  }
  tarjeta(s, 8.4, 1.5, 4.33, 4.9, "Tarjeta de consecuencia", C.text2);
  texto(s, "Consecuencia", { x: 8.8, y: 1.9, w: 3.6, h: 0.4, fontSize: 16, bold: true, color: C.background1, objectName: "Título consecuencia" });
  texto(s, "Las reglas del cliente se aplicaban de forma desigual y el atraso de un funcionario se detectaba al final del trimestre, sin tiempo para apoyarlo.",
    { x: 8.8, y: 2.45, w: 3.6, h: 2.6, fontSize: 18, color: C.background1, objectName: "Texto consecuencia" });
  texto(s, "Diagnóstico de las Evaluaciones 1 a 3", { x: 8.8, y: 5.7, w: 3.6, h: 0.4, fontSize: 12, italic: true, color: C.background1, transparency: 25, objectName: "Fuente consecuencia" });
  s.addNotes(`(1:00) El diagnóstico de las evaluaciones anteriores mostró cinco problemas. Cada funcionario tenía su propia matriz Excel y alguien las consolidaba a mano. No había historial de cambios, los compromisos con vecinos quedaban en cuadernos y vencían sin aviso, no había evidencias y el cumplimiento se conocía al final del período.
La consecuencia es que las reglas se aplicaban de forma desigual y el apoyo a quien iba atrasado llegaba tarde.`);

  // ================================================================== 3. Propuesta de valor
  s = pres.addSlide({ masterName: "CONTENIDO", sectionTitle: "Diagnóstico y propuesta" });
  s.addText("La propuesta: registrar una vez, medir en línea", { placeholder: "title" });
  const filas = [
    ["Consolidación manual al cierre", "Cálculo automático con una sola fórmula"],
    ["Atraso visible al final del período", "Semáforo diario ajustado por ausencias"],
    ["Compromisos en cuadernos", "Tubo compartido con alertas de vencimiento"],
    ["Cualquiera edita cualquier celda", "Validación del delegado, inmutables y auditoría"],
    ["Reglas aplicadas de palabra", "7 diarias, cierre semanal y contacto obligatorio en el sistema"],
  ];
  tarjeta(s, M, 1.45, 5.6, 5.2, "Columna antes");
  tarjeta(s, 6.9, 1.45, 5.83, 5.2, "Columna con SGR", "FBEAEB");
  texto(s, "Antes: matrices Excel", { x: M + 0.35, y: 1.65, w: 5, h: 0.45, fontSize: 18, bold: true, color: "5C636A", objectName: "Título antes" });
  texto(s, "Con el SGR", { x: 7.25, y: 1.65, w: 5, h: 0.45, fontSize: 18, bold: true, color: C.accent1, objectName: "Título después" });
  const xIco = await icono("BsXCircle", "5C636A"), okIco = await icono("BsCheckCircleFill", "B3121B");
  for (const [i, [a, b]] of filas.entries()) {
    const y = 2.35 + i * 0.85;
    s.addImage({ data: xIco, x: M + 0.35, y: y + 0.04, w: 0.3, h: 0.3, objectName: `Ícono antes ${i + 1}`, altText: "Antes" });
    texto(s, a, { x: M + 0.8, y, w: 4.6, h: 0.7, fontSize: 15, color: "5C636A", objectName: `Antes ${i + 1}` });
    s.addImage({ data: okIco, x: 7.25, y: y + 0.04, w: 0.3, h: 0.3, objectName: `Ícono después ${i + 1}`, altText: "Con SGR" });
    texto(s, b, { x: 7.7, y, w: 4.85, h: 0.7, fontSize: 15, bold: true, objectName: `Después ${i + 1}` });
  }
  s.addNotes(`(1:00) La propuesta de valor es simple: cada gestión se registra una sola vez, con su evidencia, el delegado la valida y en ese momento suma al cumplimiento.
A la izquierda está lo que existía y a la derecha cómo lo resuelve el SGR. Lo más importante para el cliente es el semáforo diario: el delegado y el coordinador pueden actuar durante el trimestre y no al final.`);

  // ================================================================== 4. Arquitectura
  pres.addSection({ title: "Solución" });
  s = pres.addSlide({ masterName: "CONTENIDO", sectionTitle: "Solución" });
  s.addText("Arquitectura: una plataforma, web y móvil, con las mismas reglas", { placeholder: "title" });
  const capas = [
    ["BsPhone", "Clientes", "Navegador de escritorio y app móvil PWA instalable, con cámara para evidencias"],
    ["BsCodeSlash", "Django 5.2 LTS", "core · metas · gestion · panel. Reglas, permisos por rol y delegación, auditoría"],
    ["BsDatabase", "PostgreSQL 16", "Integridad referencial y transacciones. Evidencias en almacenamiento privado"],
  ];
  for (const [i, [ic, t, d]] of capas.entries()) {
    const x = M + i * 4.15;
    tarjeta(s, x, 1.5, 3.75, 3.0, `Capa ${t}`);
    await circulo(s, ic, x + 0.3, 1.8, 0.75, C.accent1, `Ícono ${t}`);
    texto(s, t, { x: x + 0.3, y: 2.75, w: 3.2, h: 0.45, fontSize: 19, bold: true, objectName: `Título ${t}` });
    texto(s, d, { x: x + 0.3, y: 3.25, w: 3.2, h: 1.15, fontSize: 14, color: "5C636A", objectName: `Detalle ${t}` });
    if (i < 2) s.addImage({ data: await icono("BsArrowRight", "5C636A"), x: x + 3.79, y: 2.83, w: 0.32, h: 0.32, objectName: `Flecha ${i + 1}`, altText: "Flecha" });
  }
  tarjeta(s, M, 4.85, W - 2 * M, 1.75, "Banda de infraestructura", C.text2);
  await circulo(s, "BsCloud", M + 0.3, 5.3, 0.75, C.accent1, "Ícono nube");
  texto(s, "Producción en AWS", { x: M + 1.3, y: 5.15, w: 4, h: 0.45, fontSize: 18, bold: true, color: C.background1, objectName: "Título AWS" });
  texto(s, "Nginx con TLS → Gunicorn en EC2 → Amazon RDS PostgreSQL. Respaldos diarios cifrados en S3. Docker para entornos reproducibles. Seguridad: CSP, SRI, CSRF, HSTS.",
    { x: M + 1.3, y: 5.6, w: 10.6, h: 0.85, fontSize: 15, color: C.background1, objectName: "Detalle AWS" });
  s.addNotes(`(1:00) Elegí Django con PostgreSQL. La app móvil es una PWA: usa el mismo servidor, los mismos formularios y las mismas reglas que la web, y se instala desde el navegador. Así mantengo un solo código y la web y la app calculan exactamente lo mismo.
El sistema tiene cuatro aplicaciones: core para usuarios y seguridad, metas para períodos y cálculo, gestion para actividades y el Tubo, y panel para dashboards y la app. En producción corre en AWS con Nginx, Gunicorn, RDS y respaldos en S3.`);

  // ================================================================== 5. Las 8 funcionalidades
  s = pres.addSlide({ masterName: "CONTENIDO", sectionTitle: "Solución" });
  s.addText("Las 8 funcionalidades de la pauta, implementadas", { placeholder: "title" });
  const funciones = [
    ["BsCalendar3", "1. Metas por período", "Tope 120 %, umbral, mínimo"],
    ["BsSliders", "2. Asignación de metas", "Ponderación 100 % en vivo"],
    ["BsSpeedometer2", "3. Dashboard", "Semáforo, ranking y tendencia"],
    ["BsInboxes", "4. Tubo de compromisos", "Búsqueda por código, RUT o nombre"],
    ["BsPaperclip", "5. Evidencias", "JPG, PNG o PDF validados"],
    ["BsPersonBadge", "6. Perfil Coordinador", "Usuarios, mantenedores, auditoría"],
    ["BsPersonWorkspace", "7. Perfil Funcionario", "Panel propio y registro"],
    ["BsPhone", "8. App móvil", "Compromisos y fotos en terreno"],
  ];
  for (const [i, [ic, t, d]] of funciones.entries()) {
    const col = i % 4, fila = Math.floor(i / 4);
    const x = M + col * 3.08, y = 1.5 + fila * 2.6;
    tarjeta(s, x, y, 2.85, 2.35, `Funcionalidad ${i + 1}`);
    await circulo(s, ic, x + 0.25, y + 0.25, 0.7, C.accent1, `Ícono funcionalidad ${i + 1}`);
    texto(s, t, { x: x + 0.25, y: y + 1.1, w: 2.45, h: 0.45, fontSize: 17, bold: true, objectName: `Título funcionalidad ${i + 1}` });
    texto(s, d, { x: x + 0.25, y: y + 1.55, w: 2.45, h: 0.65, fontSize: 14, color: "5C636A", objectName: `Detalle funcionalidad ${i + 1}` });
  }
  s.addNotes(`(0:45) Estas son las ocho funcionalidades que pide la pauta. Todas están implementadas y aparecen en el video en este mismo orden de numeración, aunque lo grabé por perfil para que fuera fluido: primero el coordinador, luego el funcionario y al final la app móvil.`);

  // ================================================================== 6. Video
  s = pres.addSlide({ masterName: "CONTENIDO", sectionTitle: "Solución" });
  s.addText("Demostración del sistema real (2 minutos)", { placeholder: "title" });
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: M, y: 1.45, w: 8.6, h: 4.84, rectRadius: 0.1, fill: { color: C.text1 }, line: { type: "none" }, objectName: "Marco del video" });
  s.addImage({ data: await icono("BsPlayCircleFill", "FFFFFF"), x: M + 3.8, y: 3.37, w: 1.0, h: 1.0, objectName: "Ícono reproducir", altText: "Reproducir video" });
  texto(s, "Inserte aquí el video: Insertar › Video › Este dispositivo", { x: M + 0.4, y: 4.6, w: 7.8, h: 0.4, fontSize: 14, color: C.background1, align: "center", objectName: "Indicación del video" });
  const tiempos = [["0:00", "Ingreso"], ["0:08", "1 · Metas por período"], ["0:20", "2 · Asignación de metas"], ["0:34", "3 · Dashboard"],
    ["0:48", "6 · Perfil Coordinador"], ["0:58", "7 · Perfil Funcionario"], ["1:12", "4 · Tubo de compromisos"], ["1:26", "5 · Evidencias"], ["1:36", "8 · App móvil"], ["1:54", "Cierre"]];
  for (const [i, [t, d]] of tiempos.entries()) {
    const y = 1.5 + i * 0.47;
    texto(s, t, { x: 9.6, y, w: 0.75, h: 0.4, fontSize: 14, bold: true, color: C.accent1, objectName: `Tiempo ${i + 1}` });
    texto(s, d, { x: 10.4, y, w: 2.4, h: 0.4, fontSize: 14, objectName: `Escena ${i + 1}` });
  }
  s.addNotes(`(2:00) [Reproducir el video. Duración máxima: 2 minutos.]
Si el video no se puede reproducir, uso el sistema en vivo con los mismos pasos del guion (docs/Guion_Video_SGR.pdf).`);

  // ================================================================== 7. Reglas y semáforo
  s = pres.addSlide({ masterName: "CONTENIDO", sectionTitle: "Solución" });
  s.addText("Las reglas del cliente las aplica el sistema, no las personas", { placeholder: "title" });
  tarjeta(s, M, 1.45, 6.6, 2.45, "Tarjeta de fórmulas");
  texto(s, "Cálculo del cumplimiento", { x: M + 0.35, y: 1.65, w: 6, h: 0.4, fontSize: 18, bold: true, objectName: "Título fórmulas" });
  texto(s, [
    { text: "Ítem = mín(avance ÷ meta; 120 %)", options: { breakLine: true } },
    { text: "Total = Σ(ítem × ponderación) + felicitaciones − reclamos", options: { breakLine: true } },
    { text: "Esperado hoy = días hábiles transcurridos ÷ días del período, sin ausencias" },
  ], { x: M + 0.35, y: 2.15, w: 6, h: 1.6, fontSize: 15, paraSpaceAfter: 6, objectName: "Fórmulas" });
  const semaforo = [["BsCheckCircleFill", "0AAC23", "En meta", "Total ≥ esperado hoy"],
    ["BsExclamationTriangleFill", "FBB315", "En riesgo", "Total ≥ 60 % del esperado"],
    ["BsXOctagonFill", "DC3C3D", "Bajo lo esperado", "Bajo el 60 % del esperado"]];
  for (const [i, [ic, col, t, d]] of semaforo.entries()) {
    const y = 1.45 + i * 0.85;
    s.addImage({ data: await icono(ic, col), x: 7.6, y: y + 0.08, w: 0.55, h: 0.55, objectName: `Semáforo ${t}`, altText: t });
    texto(s, t, { x: 8.35, y: y + 0.02, w: 4.3, h: 0.38, fontSize: 17, bold: true, objectName: `Estado ${t}` });
    texto(s, d, { x: 8.35, y: y + 0.4, w: 4.3, h: 0.35, fontSize: 14, color: "5C636A", objectName: `Criterio ${t}` });
  }
  const reglas = ["Máximo 7 actividades al día", "Cierre semanal: hasta el lunes", "Sin nombre y teléfono, no suma",
    "Coordinaciones no ponderan", "Aprobados: inmutables", "Solo el responsable edita el Tubo"];
  for (const [i, r] of reglas.entries()) {
    const col = i % 3, fila = Math.floor(i / 3);
    const x = M + col * 4.1, y = 4.3 + fila * 1.15;
    tarjeta(s, x, y, 3.85, 0.9, `Regla ${i + 1}`, "FBEAEB");
    s.addImage({ data: okIco, x: x + 0.25, y: y + 0.3, w: 0.3, h: 0.3, objectName: `Ícono regla ${i + 1}`, altText: "Regla aplicada" });
    texto(s, r, { x: x + 0.7, y: y + 0.12, w: 3.0, h: 0.66, fontSize: 15, bold: true, valign: "middle", objectName: `Texto regla ${i + 1}` });
  }
  s.addNotes(`(1:00) El corazón del sistema es el cálculo. Cada ítem se mide contra su meta con un tope de 120 %, se pondera y se suman los ajustes por felicitaciones y reclamos. El esperado a la fecha descuenta las ausencias justificadas.
El semáforo compara el total con ese esperado y siempre se muestra con ícono y texto, no solo con color. Abajo están las reglas que el cliente nos dio en octubre: todas las aplica el sistema y todas tienen pruebas automatizadas.`);

  // ================================================================== 8. Seguridad
  pres.addSection({ title: "Resultados" });
  s = pres.addSlide({ masterName: "CONTENIDO", sectionTitle: "Resultados" });
  s.addText("Seguridad: los 10 riesgos OWASP con un control verificado", { placeholder: "title" });
  tarjeta(s, M, 1.45, 3.6, 5.2, "Tarjeta OWASP", C.text2);
  texto(s, "10/10", { x: M + 0.35, y: 1.9, w: 3, h: 1.3, fontSize: 66, bold: true, color: C.background1, objectName: "Cifra OWASP" });
  texto(s, "riesgos del OWASP Top 10 (2021) con control implementado y prueba", { x: M + 0.35, y: 3.25, w: 2.9, h: 1.1, fontSize: 16, color: C.background1, objectName: "Etiqueta OWASP" });
  texto(s, "Además: Ley 21.719 (datos personales) y demostración solo con datos ficticios", { x: M + 0.35, y: 5.25, w: 2.9, h: 1.1, fontSize: 13, italic: true, color: C.background1, transparency: 15, objectName: "Nota legal" });
  const owasp = [["A01", "Permisos por rol y delegación; nadie valida lo propio"], ["A02", "PBKDF2, HTTPS y HSTS"],
    ["A03", "ORM parametrizado y CSP sin scripts en línea"], ["A04", "Reglas en el servidor y concurrencia optimista"],
    ["A05", "Cabeceras de seguridad y DEBUG por variable"], ["A06", "pip-audit: 0 vulnerabilidades conocidas"],
    ["A07", "Bloqueo tras 5 intentos y cambio obligatorio"], ["A08", "CSRF, SRI y validación del contenido de archivos"],
    ["A09", "Auditoría inmutable de cada operación crítica"], ["A10", "Sin URLs externas; redirecciones solo internas"]];
  for (const [i, [cod, d]] of owasp.entries()) {
    const col = i % 2, fila = Math.floor(i / 2);
    const x = 4.55 + col * 4.15, y = 1.45 + fila * 1.06;
    texto(s, cod, { x, y: y + 0.05, w: 0.7, h: 0.5, fontSize: 18, bold: true, color: C.accent1, objectName: `Código ${cod}` });
    texto(s, d, { x: x + 0.75, y, w: 3.25, h: 0.9, fontSize: 14, objectName: `Control ${cod}` });
  }
  s.addNotes(`(1:00) La seguridad la trabajé con el OWASP Top 10. Los diez riesgos tienen un control implementado y una prueba que lo verifica. Destaco tres: el control de acceso por rol y por delegación se aplica en el servidor; los registros aprobados no se pueden modificar; y cada operación crítica queda en una auditoría que no se puede borrar.
En A06 hubo un hallazgo real: pip-audit detectó vulnerabilidades en la librería Pillow, la actualicé y repetí todas las pruebas.`);

  // ================================================================== 9. Pruebas
  s = pres.addSlide({ masterName: "CONTENIDO", sectionTitle: "Resultados" });
  s.addText("Resultados de las pruebas: todo lo automatizado pasa", { placeholder: "title" });
  const cifras = [["76/76", "pruebas automatizadas aprobadas"], ["18/18", "casos funcionales verificados"],
    ["0", "vulnerabilidades conocidas en dependencias"], ["0", "errores HTTP con 50 usuarios simultáneos"]];
  for (const [i, [n, d]] of cifras.entries()) {
    const y = 1.45 + i * 1.32;
    tarjeta(s, M, y, 4.4, 1.15, `Cifra ${i + 1}`);
    texto(s, n, { x: M + 0.3, y: y + 0.12, w: 1.75, h: 0.9, fontSize: 36, bold: true, color: C.accent1, valign: "middle", objectName: `Valor ${i + 1}` });
    texto(s, d, { x: M + 2.05, y: y + 0.12, w: 2.2, h: 0.9, fontSize: 14, valign: "middle", objectName: `Etiqueta ${i + 1}` });
  }
  s.addChart(pres.charts.BAR, [{ name: "Pruebas aprobadas", labels: ["Seguridad y acceso", "Cálculo del semáforo", "Metas y ajustes", "Reglas del cliente", "Flujos y Tubo", "Dashboards y app"],
    values: [15, 11, 9, 7, 27, 7] }], {
    x: 5.4, y: 1.45, w: 7.33, h: 5.2, barDir: "bar", chartColors: [HEX.serie], showValue: true, dataLabelPosition: "outEnd",
    showLegend: false, showTitle: true, title: "Pruebas automatizadas aprobadas por área", titleFontSize: 15, titleColor: "1F2328",
    valAxisMaxVal: 30, valAxisMajorUnit: 10, catAxisOrientation: "maxMin", barGapWidthPct: 60, ...fuenteGraf, objectName: "Gráfico de pruebas por área",
  });
  s.addNotes(`(1:00) Estos son los resultados. Las 76 pruebas automatizadas pasan; cubren seguridad, cálculo, reglas, flujos y dashboards. Además verifiqué 18 casos funcionales en el navegador, entre ellos el rechazo de una semana cerrada y la creación de un compromiso desde una actividad.
La auditoría de dependencias quedó en cero vulnerabilidades y la prueba de carga no tuvo errores HTTP.`);

  // ================================================================== 10. Rendimiento
  s = pres.addSlide({ masterName: "CONTENIDO", sectionTitle: "Resultados" });
  s.addText("Con 50 usuarios simultáneos: 0 errores y p95 de 1,6 segundos", { placeholder: "title" });
  const pantallas = Object.keys(carga[0].pantallas);
  s.addChart(pres.charts.BAR, carga.map((c) => ({ name: `${c.usuarios} usuarios`, labels: pantallas, values: pantallas.map((p) => c.pantallas[p].p95_ms) })), {
    x: M, y: 1.45, w: 7.3, h: 5.2, barDir: "bar", barGrouping: "clustered", chartColors: [HEX.ord1, HEX.ord2, HEX.ord3],
    showLegend: true, legendPos: "t", showTitle: true, title: "Tiempo de respuesta p95 por pantalla (ms)", titleFontSize: 15, titleColor: "1F2328",
    catAxisOrientation: "maxMin", valAxisMaxVal: 2000, valAxisMajorUnit: 500, barGapWidthPct: 50, ...fuenteGraf, objectName: "Gráfico de rendimiento por pantalla",
  });
  const fila = (c) => [String(c.usuarios), `${String(c.rps).replace(".", ",")}`, `${c.p50_ms}`, `${c.p95_ms.toLocaleString("es-CL")}`, `${c.errores}`];
  const enc = ["Usuarios", "Solic./s", "p50 ms", "p95 ms", "Errores"].map((t) => ({ text: t, options: { bold: true, color: C.background1, fill: { color: C.text2 } } }));
  s.addTable([enc, ...carga.map(fila)], { x: 8.2, y: 1.6, w: 4.53, colW: [1.0, 0.95, 0.85, 0.9, 0.83], fontSize: 14, color: C.text1,
    border: { type: "solid", pt: 0.75, color: "D8DBE0" }, align: "center", valign: "middle", rowH: 0.48, objectName: "Tabla de carga" });
  texto(s, "Las pantallas más costosas calculan indicadores en línea (dashboard y Tubo). Mejora planificada: caché de indicadores (v1.1).",
    { x: 8.2, y: 3.85, w: 4.53, h: 1.3, fontSize: 14, objectName: "Lectura del gráfico" });
  texto(s, "Medido en un equipo personal con SQLite. En producción se repite con PostgreSQL.", { x: 8.2, y: 5.4, w: 4.53, h: 0.9, fontSize: 12, italic: true, color: "5C636A", objectName: "Condiciones de la prueba" });
  s.addNotes(`(1:00) La prueba de carga simula usuarios que inician sesión y recorren seis pantallas. Con 10 y 25 usuarios el p95 queda bajo un segundo. Con 50, el doble de la dotación real, no hubo errores HTTP y el p95 fue de 1,6 segundos: el sistema se degrada de forma gradual, sin caerse.
Las barras más largas son el dashboard y el Tubo porque calculan indicadores en línea; por eso la primera mejora del plan es una caché. Soy transparente con las condiciones: la medí en mi equipo con SQLite y el plan incluye repetirla en producción.`);

  // ================================================================== 11. App móvil
  s = pres.addSlide({ masterName: "CONTENIDO", sectionTitle: "Resultados" });
  s.addText("La app móvil lleva el Tubo y las evidencias a terreno", { placeholder: "title" });
  const moviles = [[caps.movilInicio, "Inicio: cumplimiento y semáforo"], [caps.movilTubo, "Mi Tubo con búsqueda"], [caps.movilCompromiso, "Estado y foto con la cámara"]];
  for (const [i, [cap, t]] of moviles.entries()) {
    const h = 4.55, w = h / cap.ratio, x = M + 0.2 + i * 2.75;
    s.addImage({ data: cap.data, x, y: 1.45, w, h, objectName: `Captura móvil ${i + 1}`, altText: t, shadow: sombra() });
    texto(s, t, { x: x - 0.15, y: 6.12, w: w + 0.3, h: 0.5, fontSize: 13, align: "center", color: "5C636A", objectName: `Leyenda móvil ${i + 1}` });
  }
  const ventajas = [["BsDownload", "Se instala desde el navegador", "Android e iOS, sin tienda de aplicaciones"],
    ["BsCameraFill", "Evidencia en el momento", "La cámara se abre al adjuntar"],
    ["BsShieldCheck", "Mismas reglas y permisos", "Un solo servidor para web y app"]];
  for (const [i, [ic, t, d]] of ventajas.entries()) {
    const y = 1.6 + i * 1.6;
    await circulo(s, ic, 8.95, y, 0.7, C.accent1, `Ícono: ${t}`);
    texto(s, t, { x: 9.85, y: y - 0.02, w: 2.9, h: 0.7, fontSize: 16, bold: true, objectName: `Ventaja ${i + 1}` });
    texto(s, d, { x: 9.85, y: y + 0.68, w: 2.9, h: 0.6, fontSize: 14, color: "5C636A", objectName: `Detalle ventaja ${i + 1}` });
  }
  s.addNotes(`(0:45) La app móvil es la funcionalidad ocho. El funcionario ve su cumplimiento, revisa sus compromisos, cambia el estado con un toque y toma la foto de evidencia en el mismo lugar. Como es una PWA, se instala desde el navegador y usa las mismas reglas y permisos de la web.`);

  // ================================================================== 12. Plan de mantención
  pres.addSection({ title: "Plan de mantención" });
  s = pres.addSlide({ masterName: "CONTENIDO", sectionTitle: "Plan de mantención" });
  s.addText("Plan de mantención: proactivo, con roles, frecuencias y herramientas", { placeholder: "title" });
  const tipos = [
    ["BsBug", "Correctiva", ["SLA por prioridad: P1 responde en 1 h y resuelve en 1 día", "Prueba que reproduce la falla antes de corregir", "Análisis posterior de P1 y P2"]],
    ["BsShieldCheck", "Preventiva", ["Diaria: respaldo verificado y copia en S3", "Semanal: pip-audit y revisión de registros", "Mensual: prueba de restauración"]],
    ["BsArrowRepeat", "Adaptativa", ["Ley 21.719: derechos de titulares (T1)", "Django 6.2 LTS (T3)", "PostgreSQL 18 en RDS (T4)"]],
    ["BsGraphUpArrow", "Perfectiva", ["v1.1: feriados, caché y avisos de vencimiento", "v1.2: segundo factor e informe PDF", "v1.3: borradores sin conexión"]],
  ];
  for (const [i, [ic, t, items]] of tipos.entries()) {
    const x = M + i * 3.08;
    tarjeta(s, x, 1.45, 2.85, 3.95, `Tipo ${t}`);
    await circulo(s, ic, x + 0.25, 1.7, 0.7, C.accent1, `Ícono ${t}`);
    texto(s, t, { x: x + 1.1, y: 1.82, w: 1.65, h: 0.45, fontSize: 18, bold: true, objectName: `Título ${t}` });
    texto(s, items.map((it, j) => ({ text: it, options: { bullet: true, breakLine: j < items.length - 1 } })),
      { x: x + 0.25, y: 2.6, w: 2.45, h: 2.7, fontSize: 14, paraSpaceAfter: 6, objectName: `Detalle ${t}` });
  }
  const roles = [["RT", "Responsable técnico"], ["DF", "Dueño funcional"], ["AP", "Plataforma (Informática)"], ["N1", "Soporte nivel 1"], ["UC", "Usuarios clave"], ["SI", "Seguridad"]];
  for (const [i, [sig, nom]] of roles.entries()) {
    const x = M + i * 2.05;
    tarjeta(s, x, 5.65, 1.9, 0.95, `Rol ${sig}`, C.text2);
    texto(s, sig, { x: x + 0.15, y: 5.72, w: 1.6, h: 0.4, fontSize: 18, bold: true, color: C.background1, objectName: `Sigla ${sig}` });
    texto(s, nom, { x: x + 0.15, y: 6.1, w: 1.7, h: 0.42, fontSize: 12, color: C.background1, objectName: `Nombre ${sig}` });
  }
  s.addNotes(`(1:15) El plan de mantención sigue la norma ISO/IEC/IEEE 14764 y es proactivo: la mayor parte del esfuerzo está programada.
La correctiva tiene acuerdos de servicio por prioridad. La preventiva tiene tareas diarias, semanales, mensuales, trimestrales y anuales, todas con herramienta y responsable. La adaptativa ya tiene fechas: la Ley 21.719, que entró en vigencia este mes, y las migraciones a Django 6.2 y PostgreSQL 18 antes del fin de soporte. La perfectiva sale de los resultados de las pruebas.
Los roles están en una matriz RACI. Yo asumo el rol técnico y la municipalidad, los roles funcionales y de plataforma. La bolsa es de 40 horas al mes y los scripts de despliegue, respaldo y restauración ya están en el repositorio.`);

  // ================================================================== 13. Hoja de ruta
  s = pres.addSlide({ masterName: "CONTENIDO", sectionTitle: "Plan de mantención" });
  s.addText("Hoja de ruta 2027: versiones fuera de los cierres de período", { placeholder: "title" });
  const meses = ["E", "F", "M", "A", "M", "J", "J", "A", "S", "O", "N", "D"];
  const x0 = M + 0.2, anchoMes = (W - 2 * M - 0.4) / 12, yLinea = 3.3;
  const congelados = [0, 2, 3, 5, 6, 8, 9, 11], hitos = [1, 4, 7, 10];
  for (const [i, mes] of meses.entries()) {
    const x = x0 + i * anchoMes, esHito = hitos.includes(i);
    s.addShape(pres.shapes.RECTANGLE, { x: x + 0.03, y: yLinea - 0.32, w: anchoMes - 0.06, h: 0.64,
      fill: { color: esHito ? C.accent1 : congelados.includes(i) ? "D8DBE0" : C.background2 }, line: { type: "none" }, objectName: `Mes ${i + 1}` });
    texto(s, mes, { x, y: yLinea - 0.2, w: anchoMes, h: 0.4, fontSize: 16, bold: true, align: "center", color: esHito ? C.background1 : "5C636A", objectName: `Letra mes ${i + 1}` });
  }
  const versiones = [[1, "v1.1", "Ley 21.719, feriados, caché y avisos"], [4, "v1.2", "Segundo factor e informe PDF de cierre"],
    [7, "v1.3", "Django 6.2 LTS y borradores sin conexión"], [10, "v2.0", "PostgreSQL 18 y comparativo entre períodos"]];
  for (const [j, [mes, v, d]] of versiones.entries()) {
    const cx = x0 + mes * anchoMes + anchoMes / 2;
    const arriba = j % 2 === 0;
    s.addShape(pres.shapes.LINE, { x: cx, y: arriba ? 2.25 : yLinea + 0.32, w: 0, h: 0.73, line: { color: "B3121B", width: 1.5 }, objectName: `Conector ${v}` });
    const yT = arriba ? 1.45 : 4.1;
    tarjeta(s, cx - 1.45, yT, 2.9, 0.8, `Tarjeta ${v}`, "FBEAEB");
    texto(s, [{ text: `${v} · `, options: { bold: true, color: C.accent1 } }, { text: d }],
      { x: cx - 1.35, y: yT + 0.06, w: 2.7, h: 0.68, fontSize: 13, valign: "middle", objectName: `Versión ${v}` });
  }
  s.addShape(pres.shapes.RECTANGLE, { x: M + 0.2, y: 5.35, w: 0.45, h: 0.3, fill: { color: "D8DBE0" }, line: { type: "none" }, objectName: "Muestra congelamiento" });
  texto(s, "Congelamiento por cierre de trimestre: sin despliegues en los últimos 5 días hábiles ni en la primera semana del siguiente. Nunca se despliega un lunes (cierre semanal).",
    { x: M + 0.85, y: 5.3, w: 11.2, h: 0.7, fontSize: 14, objectName: "Leyenda congelamiento" });
  texto(s, "Todos los meses: respaldo diario, parches, pip-audit semanal, prueba de restauración y reporte mensual al dueño funcional.",
    { x: M + 0.85, y: 6.05, w: 11.2, h: 0.5, fontSize: 14, color: "5C636A", objectName: "Leyenda preventiva" });
  s.addNotes(`(0:45) Así se ve el año. Las cuatro versiones caen a mitad de cada trimestre, porque los meses en gris son de cierre de período y ahí no se despliega. Tampoco se despliega los lunes, que es el último día para ingresar la semana anterior.`);

  // ================================================================== 14. Conclusiones
  pres.addSection({ title: "Cierre" });
  s = pres.addSlide({ masterName: "CONTENIDO", sectionTitle: "Cierre" });
  s.addText("Conclusiones", { placeholder: "title" });
  const logros = [["BsBullseye", "Objetivo cumplido", "Las matrices manuales se reemplazan por un sistema único, seguro y medible, con las 8 funcionalidades."],
    ["BsClipboardCheck", "Calidad demostrada", "76/76 pruebas, OWASP Top 10 cubierto, 0 vulnerabilidades y 50 usuarios sin errores."],
    ["BsTools", "Listo para operar", "Manuales, Docker, scripts de despliegue y respaldo, y un plan de mantención con fechas."]];
  for (const [i, [ic, t, d]] of logros.entries()) {
    const y = 1.5 + i * 1.6;
    await circulo(s, ic, M, y, 0.8, C.accent1, `Ícono: ${t}`);
    texto(s, t, { x: M + 1.1, y: y - 0.02, w: 6.1, h: 0.45, fontSize: 19, bold: true, objectName: `Logro ${i + 1}` });
    texto(s, d, { x: M + 1.1, y: y + 0.45, w: 6.1, h: 0.9, fontSize: 15, color: "5C636A", objectName: `Detalle logro ${i + 1}` });
  }
  tarjeta(s, 8.1, 1.5, 4.63, 3.05, "Tarjeta de límites");
  texto(s, "Límites conocidos y siguiente paso", { x: 8.45, y: 1.75, w: 4, h: 0.5, fontSize: 17, bold: true, objectName: "Título límites" });
  const limites = ["Días hábiles sin feriados: corregido en v1.1", "La app requiere conexión para guardar: borradores en v1.3",
    "Carga medida con SQLite: repetir en producción con PostgreSQL"];
  texto(s, limites.map((t, j) => ({ text: t, options: { bullet: true, breakLine: j < limites.length - 1 } })),
    { x: 8.45, y: 2.3, w: 4.05, h: 2.1, fontSize: 15, paraSpaceAfter: 8, objectName: "Límites" });
  tarjeta(s, 8.1, 4.8, 4.63, 1.65, "Tarjeta de entregables", C.text2);
  texto(s, "Entregables", { x: 8.45, y: 4.98, w: 4, h: 0.4, fontSize: 16, bold: true, color: C.background1, objectName: "Título entregables" });
  texto(s, "Sistema con 76 pruebas · Informe final con manuales y pruebas · Plan de mantención · Presentación y video",
    { x: 8.45, y: 5.4, w: 4.05, h: 0.95, fontSize: 14, color: C.background1, objectName: "Entregables" });
  s.addNotes(`(0:45) Para cerrar: el SGR cumple el objetivo de reemplazar las matrices por un sistema único y medible, con calidad demostrada en pruebas y listo para operar con su plan de mantención.
También declaro los límites que conozco, y cada uno ya tiene su solución planificada en una versión del plan.`);

  // ================================================================== 15. Preguntas
  s = pres.addSlide({ masterName: "OSCURO", sectionTitle: "Cierre" });
  s.addText("¿Preguntas?", { placeholder: "title" });
  s.addText("Gracias. Informe final, manuales, informe de pruebas y plan de mantención disponibles en la carpeta docs/ del proyecto.", { placeholder: "body" });
  s.addImage({ data: await icono("BsChatSquareText", "FFFFFF"), x: 9.6, y: 2.4, w: 2.4, h: 2.4, objectName: "Ícono preguntas", altText: "Preguntas" });
  s.addNotes(`(0:15) Muchas gracias. Quedo atento a sus preguntas.
Respaldo para la defensa: Informe Final (secciones 3 y 6), Plan de Mantención (secciones 5, 7 y 10), resultados en pruebas/ y el sistema en ejecución.`);

  await pres.writeFile({ fileName: SALIDA });
  const tema = process.argv[2];
  if (tema) { const { applyTheme } = require(tema); await applyTheme(SALIDA, THEME); }
  console.log("Presentación generada:", SALIDA);
})().catch((e) => { console.error(e); process.exit(1); });
