#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Diagnostico de las tres corridas del Trabajo 2.

Para cada malla informa: numero de celdas, tiempo de calculo consumido,
instante alcanzado, paso de tiempo, ajustes del controlDict, nivel inicial
del setFields y condicion de entrada. Sirve para (a) saber por que la malla
de 14 cm quedo en otro estado y (b) estimar lo que cuesta continuarlas.

Uso:  python3 diagnostico_corridas.py
"""
import glob
import os
import re

CASOS = {
    "20 cm": "/home/profesional/simulaciones/T2_v3b/G1_gruesa_20cm",
    "14 cm": "/home/profesional/simulaciones/T2_v3b/G2_media_14cm",
    "10 cm": "/home/profesional/simulaciones/T2_v3/M1_gruesa_10cm",
}

CLAVES = ["startFrom", "startTime", "stopAt", "endTime", "deltaT",
          "writeControl", "writeInterval", "adjustTimeStep",
          "maxCo", "maxAlphaCo", "maxDeltaT"]


def leer(p):
    try:
        return open(p, errors="replace").read()
    except OSError:
        return ""


def celdas(c):
    t = leer(os.path.join(c, "log.checkMesh"))
    m = re.search(r"cells:\s+(\d+)", t)
    if m:
        return int(m.group(1))
    t = leer(os.path.join(c, "log.snappyHexMesh"))
    m = re.findall(r"cells:\s+(\d+)", t)
    return int(m[-1]) if m else None


def logs_solver(c):
    return sorted(glob.glob(os.path.join(c, "log.foamRun*")) +
                  glob.glob(os.path.join(c, "log.interFoam*")))


def resumen_log(f):
    t = leer(f)
    tiempos = re.findall(r"^Time = ([0-9.eE+-]+)", t, re.M)
    ejec = re.findall(r"ExecutionTime = ([0-9.eE+-]+) s\s+ClockTime = (\d+) s", t)
    dts = re.findall(r"^deltaT = ([0-9.eE+-]+)", t, re.M)
    cour = re.findall(r"Courant Number mean: [0-9.eE+-]+ max: ([0-9.eE+-]+)", t)
    return dict(
        nombre=os.path.basename(f),
        pasos=len(tiempos),
        t_ini=float(tiempos[0]) if tiempos else None,
        t_fin=float(tiempos[-1]) if tiempos else None,
        ejec=float(ejec[-1][0]) if ejec else None,
        reloj=int(ejec[-1][1]) if ejec else None,
        dt_fin=float(dts[-1]) if dts else None,
        co_max=max(float(x) for x in cour[-200:]) if cour else None,
    )


def control(c):
    t = leer(os.path.join(c, "system", "controlDict"))
    d = {}
    for k in CLAVES:
        m = re.search(r"^\s*%s\s+([^;]+);" % k, t, re.M)
        if m:
            d[k] = m.group(1).strip()
    return d


def nivel(c):
    t = leer(os.path.join(c, "system", "setFieldsDict"))
    caj = re.findall(r"(?:box|min|max)\s+\(([^)]*)\)", t)
    return caj[:4]


def entrada(c):
    for d in ("0", "0.orig"):
        t = leer(os.path.join(c, d, "U"))
        if not t:
            continue
        m = re.search(r"inlet\s*\{(.{0,400}?)\}", t, re.S)
        if m:
            frag = " ".join(m.group(1).split())
            return frag[:200]
    return ""


print("=" * 78)
print("DIAGNOSTICO DE LAS TRES CORRIDAS")
print("=" * 78)

tabla = []
for etq, c in CASOS.items():
    print("")
    print("-" * 78)
    print("%s   %s" % (etq, c))
    if not os.path.isdir(c):
        print("   la carpeta no existe")
        continue

    n = celdas(c)
    print("   celdas de malla        : %s" % ("{:,}".format(n) if n else "no se pudo leer"))

    total_ejec, t_fin = 0.0, None
    for f in logs_solver(c):
        r = resumen_log(f)
        print("   %-18s pasos %6d   t de %8.2f a %8.2f   dt final %10.3e   "
              "Co max %7.2f   calculo %8.1f s" %
              (r["nombre"], r["pasos"],
               r["t_ini"] or 0, r["t_fin"] or 0,
               r["dt_fin"] or 0, r["co_max"] or 0, r["ejec"] or 0))
        if r["ejec"]:
            total_ejec += r["ejec"]
        if r["t_fin"]:
            t_fin = r["t_fin"]
    print("   tiempo de calculo total: %.1f s  = %.2f h" % (total_ejec, total_ejec / 3600))
    if t_fin:
        print("   instante alcanzado     : %.2f s" % t_fin)
        print("   coste por segundo sim. : %.1f s de calculo por s simulado"
              % (total_ejec / t_fin))

    cd = control(c)
    print("   controlDict            : " +
          "   ".join("%s=%s" % (k, v) for k, v in cd.items()))
    print("   setFields (cajas)      : %s" % " | ".join(nivel(c)))
    ent = entrada(c)
    if ent:
        print("   entrada U              : %s" % ent)

    tabla.append((etq, n, total_ejec, t_fin))

print("")
print("=" * 78)
print("%-8s %12s %12s %12s %14s" %
      ("malla", "celdas", "calculo (h)", "t alcanzado", "s calc / s sim"))
for etq, n, ej, tf in tabla:
    print("%-8s %12s %12.2f %12s %14s" %
          (etq, "{:,}".format(n) if n else "?", ej / 3600,
           "%.1f" % tf if tf else "?",
           "%.1f" % (ej / tf) if (tf and ej) else "?"))
print("=" * 78)
print("Para continuar una corrida: en system/controlDict poner")
print("   startFrom       latestTime;")
print("   endTime         <el nuevo>;")
print("y volver a lanzar el solver. Retoma desde el ultimo instante guardado.")
