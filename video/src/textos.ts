// Todos los textos visibles del video están acá.
// Nombre del producto: si queda vacío, no se muestra en el cierre.
export const PRODUCT_NAME = "";
export const TEAM_NAME = "Y Separator";

export const FRASE = {
  linea1: "Sabé dónde se rompió,",
  linea2: "no solo qué pasó.",
};

export const T = {
  gancho: {
    a: "Tu dashboard dice 300 ventas.",
    b: "Fueron 200.",
    tarjeta: "Récord: 300 ventas",
  },
  problema: {
    a: "Las empresas ya encadenan agentes que se pasan datos.",
    aAgentes: ["ventas", "finanzas", "reportes", "compras"],
    a2: "El resultado final está mal. ¿Qué agente lo rompió?",
    b: "Las herramientas de hoy muestran conversaciones.",
    bHerramientas: ["LangSmith", "Langfuse", "AgentOps"],
    b2: "Te dicen qué pasó, no dónde se rompió.",
    c: "Con 100 agentes, leer chats no escala.",
  },
  modelos: {
    titulo: "No se arregla con un modelo mejor",
    sub: "El error no siempre es una alucinación.",
    causas: ["La fuente cambió", "El pedido era ambiguo", "Una API cambió de formato"],
    cierre: "Eso pasa con cualquier modelo.",
  },
  registro: {
    titulo: "1. Registro de cada paso",
    caption: "Un registro chico por paso, no la conversación entera.",
    caption2: "El campo padre arma el árbol: quién le pasó qué a quién.",
  },
  detector: {
    titulo: "2. Un control entre agentes",
    caption: "La suma cierra en 300: el invariante no lo ve. La fuente sí.",
    sinLLM: "Chequeos sin LLM",
  },
  volver: {
    titulo: "3. Volver para atrás",
    caption: "Sigue a los padres hasta el primer paso donde el dato ya venía mal.",
    marca: "El error nació acá",
  },
  reejecutar: {
    titulo: "4. Re-ejecutar solo desde ahí",
    caption: "Solo ventas-1 y lo que depende de él. Nadie rehace nada a mano.",
  },
  so: {
    titulo: "Los sistemas operativos ya lo resolvieron",
    sub: "para software determinista. Esto lo trae a los agentes.",
    colIzq: "Sistema operativo",
    colDer: "Cadena de agentes",
    pares: [
      ["stack trace", "de qué agente vino el error"],
      ["checkpoint y restore", "re-ejecutar desde el paso roto"],
      ["ps y top", "ver mil agentes sin leer chats"],
    ],
  },
  sigue: {
    titulo: "Qué sigue",
    items: [
      "Juez de otra familia de modelo para datos no numéricos",
      "Vista tipo top para miles de agentes",
      "Sistemas distribuidos en varias máquinas",
    ],
  },
};
