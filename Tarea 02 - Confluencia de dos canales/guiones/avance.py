#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Avance de una corrida de OpenFOAM: por donde va, cuanto le falta y
si las magnitudes de interes se han aplanado.

Uso:  python3 avance.py                      # la malla de 10 cm
      python3 avance.py /ruta/al/caso
"""
import bisect
import glob
import os
import re
import sys

CASO = sys.argv[1] if len(sys.argv) > 1 else \
    os.path.expanduser("~/simulaciones/T2_v3/M1_gruesa_10cm")


def leer(p):
    try:
        return open(p, errors="replace").read()
    except OSError:
        return ""


def serie(nombre):
    d = {}
    for f in sorted(glob.glob(os.path.join(CASO, "postProcessing", nombre, "*", "*.dat"))):
        for ln in leer(f).splitlines():
            ln = ln.strip()
            if not ln or ln.startswith("#"):
                continue
            p = ln.split()
            try:
                d[float(p[0])] = float(p[-1])
            except (ValueError, IndexError):
                pass
    t = sorted(d)
    return t, [d[k] for k in t]


def en(t, v, tt):
    if not t:
        return float("nan")
    if tt <= t[0]:
        return v[0]
    if tt >= t[-1]:
        return v[-1]
    i = bisect.bisect_left(t, tt)
    f = (tt - t[i - 1]) / (t[i] - t[i - 1])
    return v[i - 1] + f * (v[i] - v[i - 1])


print("=" * 66)
print(CASO)
print("=" * 66)

# ---- endTime pedido
m = re.search(r"^ *endTime *([^;]+);", leer(os.path.join(CASO, "system", "controlDict")), re.M)
fin = float(m.group(1)) if m else None

# ---- el log mas reciente
logs = sorted(glob.glob(os.path.join(CASO, "log.foamRun*")) +
              glob.glob(os.path.join(CASO, "log.interFoam*")),
              key=os.path.getmtime)
if not logs:
    print("no hay log del solver")
    sys.exit(0)
log = logs[-1]
txt = leer(log)
tiempos = re.findall(r"^Time = ([0-9.eE+-]+)", txt, re.M)
ejec = re.findall(r"ExecutionTime = ([0-9.eE+-]+) s", txt)
dts = re.findall(r"^deltaT = ([0-9.eE+-]+)", txt, re.M)
cour = re.findall(r"Courant Number mean: [0-9.eE+-]+ max: ([0-9.eE+-]+)", txt)

if not tiempos:
    print("%s todavia no escribio ningun instante" % os.path.basename(log))
    sys.exit(0)

t0, t1 = float(tiempos[0]), float(tiempos[-1])
seg = float(ejec[-1]) if ejec else 0.0
print("log            : %s" % os.path.basename(log))
print("arranco en     : %.2f s" % t0)
print("va por         : %.2f s   de %s" % (t1, ("%.0f" % fin) if fin else "?"))
print("lleva          : %.2f h de calculo" % (seg / 3600))
if dts:
    print("paso de tiempo : %.3e s" % float(dts[-1]))
if cour:
    print("Courant max    : %.2f  (ultimos pasos)" % max(float(x) for x in cour[-200:]))

if fin and t1 > t0 and seg > 0:
    ritmo = seg / (t1 - t0)
    falta = (fin - t1) * ritmo
    pct = 100 * (t1 - t0) / (fin - t0)
    print("ritmo          : %.1f s de calculo por s simulado" % ritmo)
    print("avance         : %.1f %%" % pct)
    print("le falta       : %.2f h" % (falta / 3600))
    if "End" in txt[-400:]:
        print(">>> TERMINADA")

# ---- magnitudes de interes
t_in, v_in = serie("Q_inlet")
t_o1, v_o1 = serie("Q_outlet1")
t_o2, v_o2 = serie("Q_outlet2")

if t_o1 and t_o2:
    tmax = min(t_o1[-1], t_o2[-1])
    print("")
    print("%-9s %9s %9s %9s %9s %9s" %
          ("t (s)", "Q1", "Q2", "Qtot", "phi", "masa %"))
    for tt in [tmax - k for k in (200, 150, 100, 50, 25, 10, 0)]:
        if tt < max(t_o1[0], t_o2[0]):
            continue
        a1, a2 = abs(en(t_o1, v_o1, tt)), abs(en(t_o2, v_o2, tt))
        tot = a1 + a2
        phi = a2 / tot if tot else float("nan")
        if t_in:
            qe = abs(en(t_in, v_in, tt))
            err = 100 * (tot - qe) / qe if qe else float("nan")
            print("%-9.1f %9.4f %9.4f %9.4f %9.4f %+9.2f" % (tt, a1, a2, tot, phi, err))
        else:
            print("%-9.1f %9.4f %9.4f %9.4f %9.4f %9s" % (tt, a1, a2, tot, phi, "-"))

    # ¿se aplano?
    ventana = [tt for tt in t_o1 if tt >= tmax - 50]
    if len(ventana) > 3:
        ph = []
        for tt in ventana:
            a1, a2 = abs(en(t_o1, v_o1, tt)), abs(en(t_o2, v_o2, tt))
            if a1 + a2:
                ph.append(a2 / (a1 + a2))
        if ph:
            dev = max(ph) - min(ph)
            print("")
            print("phi en los ultimos 50 s : varia %.4f  (de %.4f a %.4f)"
                  % (dev, min(ph), max(ph)))
            print("regimen permanente      : %s"
                  % ("SI, phi estable dentro de 0.005" if dev < 0.005
                     else "todavia no, phi sigue moviendose"))
print("=" * 66)
