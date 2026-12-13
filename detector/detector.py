"""Detector de errores entre agentes (ShipBA 2026, parte de Jero).

Envuelve cada paso de una cadena de agentes y revisa el dato que sale, antes de que lo use el siguiente.
No busca alucinaciones del modelo: busca datos que no cumplen lo que el paso prometió, que contradicen
a su fuente o que no coinciden con lo que dijo otro agente sobre lo mismo. Eso no se arregla con mejores
modelos, porque el error puede venir de la fuente, de un pedido ambiguo o de una API que cambió.

Capas:
  1. contrato    : campos y tipos que el paso promete devolver
  2. invariantes : reglas del negocio que siempre se cumplen (suma = total, valores >= 0)
  3. fuente      : vuelve a pedir el dato por otro camino y compara
  4. cruce       : dos agentes que reportan la misma clave tienen que coincidir
  5. juez        : (opcional) un modelo de OTRA familia, con cita obligatoria. Solo al final.

Salida: una línea JSON por hallazgo, en el formato acordado con memoria y recuperación.
Sin dependencias: python detector.py corre la demo.
"""
import json
import time
from dataclasses import dataclass, field
from typing import Any, Callable

REGISTRO = "registro.jsonl"      # lo escribe la parte de memoria; acá un archivo simple
HALLAZGOS = "hallazgos.jsonl"    # lo lee la parte de volver para atrás


@dataclass
class Contrato:
    campos: dict[str, type]
    invariantes: list[tuple[str, Callable[[dict], bool]]] = field(default_factory=list)
    fuente: Callable[[dict], dict] | None = None        # recalcula por otro camino
    tolerancia: float = 0.0
    claves_compartidas: list[str] = field(default_factory=list)  # claves que otros agentes también reportan


class Detector:
    def __init__(self):
        self.vistos: dict[str, tuple[str, Any]] = {}   # clave compartida -> (paso_id, valor)
        self.hallazgos: list[dict] = []
        open(REGISTRO, "w").close()
        open(HALLAZGOS, "w").close()

    def _hallazgo(self, paso_id, metodo, afirmacion, evidencia, confianza):
        h = {"paso_id": paso_id, "afirmacion": afirmacion, "veredicto": "falso",
             "evidencia": evidencia, "metodo": metodo, "confianza": confianza}
        self.hallazgos.append(h)
        with open(HALLAZGOS, "a", encoding="utf-8") as f:
            f.write(json.dumps(h, ensure_ascii=False) + "\n")

    def paso(self, paso_id: str, padre: str | None, agente: str, entrada: dict,
             fn: Callable[[dict], dict], contrato: Contrato) -> dict:
        salida = fn(entrada)
        with open(REGISTRO, "a", encoding="utf-8") as f:
            f.write(json.dumps({"id": paso_id, "padre": padre, "agente": agente, "entrada": entrada,
                                "salida": salida, "hora": time.strftime("%Y-%m-%dT%H:%M:%S")},
                               ensure_ascii=False) + "\n")

        # 1. contrato
        for campo, tipo in contrato.campos.items():
            if campo not in salida or not isinstance(salida[campo], tipo):
                self._hallazgo(paso_id, "contrato", f"{campo} es {tipo.__name__}",
                               f"llegó {salida.get(campo)!r}", 1.0)

        # 2. invariantes
        for nombre, regla in contrato.invariantes:
            try:
                ok = regla(salida)
            except Exception as e:  # una regla que no se puede evaluar también es un hallazgo
                ok, nombre = False, f"{nombre} ({e})"
            if not ok:
                self._hallazgo(paso_id, "invariante", nombre, json.dumps(salida, ensure_ascii=False), 0.95)

        # 3. fuente: otro camino al mismo dato
        if contrato.fuente:
            ref = contrato.fuente(entrada)
            for k, v in ref.items():
                if k in salida and abs(salida[k] - v) > contrato.tolerancia * max(abs(v), 1):
                    self._hallazgo(paso_id, "fuente", f"{k} = {salida[k]}", f"la fuente dice {k} = {v}", 0.98)

        # 4. cruce entre agentes
        for k in contrato.claves_compartidas:
            if k not in salida:
                continue
            if k in self.vistos and self.vistos[k][1] != salida[k]:
                otro, valor = self.vistos[k]
                self._hallazgo(paso_id, "cruce", f"{k} = {salida[k]}",
                               f"{otro} dijo {k} = {valor}", 0.9)
            self.vistos.setdefault(k, (paso_id, salida[k]))
        return salida


# ---------------- demo: cadena ventas -> finanzas -> dashboard con un error sembrado ----------------
BASE = {"norte": 80, "sur": 70, "centro": 50}   # la "base de datos": 200 ventas


def agente_ventas(e):
    por_region = dict(BASE)
    por_region["norte"] = 180                    # ERROR SEMBRADO: leyó mal una región
    return {"total": 300, "por_region": por_region}


def agente_finanzas(e):
    return {"total": e["total"], "ingresos": e["total"] * 25_000}


def agente_dashboard(e):
    return {"total": e["total"], "titular": f"Récord: {e['total']} ventas"}


if __name__ == "__main__":
    d = Detector()
    v = d.paso("ventas-1", None, "ventas", {"pedido": "ventas de diciembre"}, agente_ventas, Contrato(
        campos={"total": int, "por_region": dict},
        invariantes=[("suma por región = total", lambda s: sum(s["por_region"].values()) == s["total"]),
                     ("ventas >= 0", lambda s: all(x >= 0 for x in s["por_region"].values()))],
        fuente=lambda e: {"total": sum(BASE.values())},
        claves_compartidas=["total"]))
    f = d.paso("finanzas-2", "ventas-1", "finanzas", v, agente_finanzas, Contrato(
        campos={"total": int, "ingresos": int},
        invariantes=[("ingresos = total * precio", lambda s: s["ingresos"] == s["total"] * 25_000)],
        claves_compartidas=["total"]))
    d.paso("dashboard-3", "finanzas-2", "dashboard", f, agente_dashboard, Contrato(
        campos={"total": int, "titular": str}, claves_compartidas=["total"]))

    print(f"{len(d.hallazgos)} hallazgo(s):")
    for h in d.hallazgos:
        print(f"  [{h['metodo']}] {h['paso_id']}: {h['afirmacion']} -> {h['evidencia']}")
    if d.hallazgos:
        print(f"primer paso con error: {d.hallazgos[0]['paso_id']} (registro en {REGISTRO}, hallazgos en {HALLAZGOS})")
