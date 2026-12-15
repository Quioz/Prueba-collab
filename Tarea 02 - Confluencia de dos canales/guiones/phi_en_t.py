#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Reparto de caudales a un instante comun, en las tres mallas.

Junta las carpetas de reinicio de cada funcion de postProcessing, ordena por
tiempo e interpola el caudal de cada salida en el instante pedido.

Uso:  python3 phi_en_t.py          # instante 250 s
      python3 phi_en_t.py 200      # otro instante
"""
import bisect
import glob
import os
import sys

CASOS = {
    "20 cm": "/home/profesional/simulaciones/T2_v3b/G1_gruesa_20cm",
    "14 cm": "/home/profesional/simulaciones/T2_v3b/G2_media_14cm",
    "10 cm": "/home/profesional/simulaciones/T2_v3/M1_gruesa_10cm",
}
OBJETIVO = float(sys.argv[1]) if len(sys.argv) > 1 else 250.0


def serie(caso, nombre):
    """Todos los pares (t, valor) de una funcion, con los reinicios fundidos."""
    d = {}
    for f in sorted(glob.glob(os.path.join(caso, "postProcessing", nombre, "*", "*.dat"))):
        for linea in open(f):
            linea = linea.strip()
            if not linea or linea.startswith("#"):
                continue
            partes = linea.split()
            try:
                d[float(partes[0])] = float(partes[-1])
            except (ValueError, IndexError):
                pass
    t = sorted(d)
    return t, [d[k] for k in t]


def en(t, v, tt):
    """Valor interpolado en tt."""
    if not t:
        return float("nan")
    if tt <= t[0]:
        return v[0]
    if tt >= t[-1]:
        return v[-1]
    i = bisect.bisect_left(t, tt)
    f = (tt - t[i - 1]) / (t[i] - t[i - 1])
    return v[i - 1] + f * (v[i] - v[i - 1])


print("instante objetivo: %.1f s" % OBJETIVO)
resumen = []

for etq, c in CASOS.items():
    print("")
    print("=" * 72)
    print("%s   %s" % (etq, c))
    base = os.path.join(c, "postProcessing")
    if not os.path.isdir(base):
        print("   no hay carpeta postProcessing")
        continue
    datos = {}
    for fn in sorted(os.path.basename(p) for p in glob.glob(os.path.join(base, "*"))):
        t, v = serie(c, fn)
        if not t:
            continue
        datos[fn] = (t, v)
        print("   %-14s  t de %6.1f a %6.1f  (%4d puntos)   en t=%.0f: %12.5f   al final: %12.5f"
              % (fn, t[0], t[-1], len(t), OBJETIVO, en(t, v, OBJETIVO), v[-1]))

    if "Q_outlet1" in datos and "Q_outlet2" in datos:
        t1, v1 = datos["Q_outlet1"]
        t2, v2 = datos["Q_outlet2"]
        tf = min(t1[-1], t2[-1])
        for tt, nombre in ((OBJETIVO, "en t = %.0f s" % OBJETIVO),
                           (tf, "al final (t = %.0f s)" % tf)):
            a1 = abs(en(t1, v1, tt))
            a2 = abs(en(t2, v2, tt))
            tot = a1 + a2
            phi = a2 / tot if tot else float("nan")
            print("   %-22s  Q1 = %8.4f   Q2 = %8.4f   Qtot = %8.4f   phi = %7.4f"
                  % (nombre, a1, a2, tot, phi))
            if tt == OBJETIVO:
                resumen.append((etq, a1, a2, tot, phi))

        # conservacion de masa, si hay caudal de entrada
        entrada = next((k for k in datos if "inlet" in k.lower()), None)
        if entrada:
            qe = abs(en(datos[entrada][0], datos[entrada][1], OBJETIVO))
            qs = abs(en(t1, v1, OBJETIVO)) + abs(en(t2, v2, OBJETIVO))
            if qe:
                print("   conservacion en t=%.0f : entra %8.4f   sale %8.4f   error %+6.2f %%"
                      % (OBJETIVO, qe, qs, 100 * (qs - qe) / qe))

print("")
print("=" * 72)
print("RESUMEN a t = %.0f s" % OBJETIVO)
print("%-8s %10s %10s %10s %10s" % ("malla", "Q1", "Q2", "Qtot", "phi"))
for etq, a1, a2, tot, phi in resumen:
    print("%-8s %10.4f %10.4f %10.4f %10.4f" % (etq, a1, a2, tot, phi))
print("=" * 72)
print("phi = Q2 / (Q1 + Q2), con Q2 el ramal lateral (outlet2).")
print("Si outlet1 y outlet2 estuvieran al reves, phi es 1 - el valor de arriba.")
