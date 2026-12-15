#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Figura del control hidraulico: reparto y calado frente al tamano de celda.

Dibuja las dos series, salida libre y con umbral, a partir de las carpetas
postProcessing de cada corrida.

Uso:
    python3 figura_control_hidraulico.py \
        sin:20:/ruta/20cm_sin/postProcessing:400:500 \
        sin:14:/ruta/14cm_sin/postProcessing:400:500 \
        sin:10:/ruta/10cm_sin/postProcessing:400:500 \
        con:20:/ruta/20cm_umbral/postProcessing:250:350 \
        con:14:/ruta/14cm_umbral/postProcessing:100:200

Cada argumento es  serie:tamano_cm:carpeta:t_inicial:t_final, donde la ventana
es el tramo en regimen permanente sobre el que se promedia.
"""
import glob
import os
import sys

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ANCHO_ENTRADA = 4.0          # m
AZUL, NARANJA = "#1f5c99", "#d1620a"


def cargar(raiz):
    """Une las carpetas de reinicio y devuelve (t, phi, calado de entrada)."""
    d = {}
    for func in ("Q_outlet1", "Q_outlet2", "A_inlet", "Q_inlet"):
        filas = []
        for sub in sorted(os.listdir(os.path.join(raiz, func)), key=float):
            for f in glob.glob(os.path.join(raiz, func, sub, "*.dat")):
                a = np.loadtxt(f, comments="#")
                filas.append((float(sub), a.reshape(1, -1) if a.ndim == 1 else a))
        filas.sort(key=lambda p: p[0])
        t, v = [], []
        for _, a in filas:
            if t:                                  # al reiniciar en T se descarta lo anterior
                k = np.array(t) < a[0, 0] - 1e-9
                t, v = list(np.array(t)[k]), list(np.array(v)[k])
            t += list(a[:, 0]); v += list(a[:, -1])   # la ultima columna es alphaPhi.water
        d[func] = (np.array(t), np.array(v))
    t = d["Q_inlet"][0]
    f = lambda k: np.interp(t, d[k][0], d[k][1])
    Q1, Q2 = f("Q_outlet1"), f("Q_outlet2")
    phi = np.where(Q1 + Q2 > 1e-6, Q2 / np.maximum(Q1 + Q2, 1e-12), np.nan)
    return t, phi, f("A_inlet") / ANCHO_ENTRADA


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        raise SystemExit(2)

    val = {}
    for arg in sys.argv[1:]:
        serie, dx, raiz, t0, t1 = arg.split(":", 4)
        t, phi, h = cargar(raiz)
        m = (t >= float(t0)) & (t <= float(t1))
        val[(serie, int(dx))] = (np.nanmean(phi[m]), np.nanstd(phi[m]),
                                 h[m].mean(), h[m].std())
        print("%s %2s cm: phi %.4f +- %.4f   calado %.3f m" %
              (serie, dx, *val[(serie, int(dx))][:3]))

    plt.rcParams.update({"font.size": 9, "axes.labelsize": 9, "axes.titlesize": 9,
                         "xtick.labelsize": 7, "ytick.labelsize": 7,
                         "axes.spines.top": False, "axes.spines.right": False,
                         "xtick.direction": "out", "ytick.direction": "out",
                         "axes.titlelocation": "left", "savefig.dpi": 400,
                         "savefig.bbox": "tight", "pdf.fonttype": 42})

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.2, 2.9))
    for ax, i, etiqueta in ((ax1, 0, r"reparto $\varphi = Q_2/(Q_1+Q_2)$"),
                            (ax2, 2, "calado en la entrada (m)")):
        for serie, color, marca in (("sin", AZUL, "o"), ("con", NARANJA, "s")):
            dxs = sorted(k[1] for k in val if k[0] == serie)
            if not dxs:
                continue
            ax.errorbar(dxs, [val[(serie, d)][i] for d in dxs],
                        yerr=[val[(serie, d)][i + 1] for d in dxs],
                        color=color, marker=marca, ms=5, lw=1.6, capsize=3, zorder=3)
        ax.set_xlabel("tamaño de celda (cm)")
        ax.set_ylabel(etiqueta)
        ax.set_xticks(sorted({k[1] for k in val}))
        ax.invert_xaxis()
        ax.margins(0.12)

    ax1.set_ylim(0.22, 0.80)
    ax1.text(20.3, 0.705, "salida libre", color=AZUL, va="bottom", ha="left")
    ax1.text(20.3, 0.300, "con umbral", color=NARANJA, va="top", ha="left")
    ax2.set_ylim(1.02, 2.30)
    ax2.text(11.5, 1.95, "salida libre", color=AZUL, va="bottom", ha="center")
    ax2.text(20.3, 1.30, "con umbral", color=NARANJA, va="top", ha="left")
    ax1.set_title("Sin control, cada malla reparte distinto")
    ax2.set_title("El umbral fija el nivel")
    for ax, L in ((ax1, "a"), (ax2, "b")):
        ax.text(-0.18, 1.02, L, transform=ax.transAxes, fontweight="bold", fontsize=10)

    fig.tight_layout()
    salida = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                          "control_hidraulico.png")
    fig.savefig(salida)
    plt.close(fig)
    print("escrito %s" % salida)


if __name__ == "__main__":
    main()
