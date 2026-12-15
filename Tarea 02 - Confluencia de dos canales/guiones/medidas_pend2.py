# -*- coding: utf-8 -*-
# Trabajo 2 (MIH-626) - superficie divisoria, segunda version.
#
# La primera pasada midio en x = -9.5, a medio metro de la entrada, donde la
# condicion de contorno impone flujo uniforme: el resultado era el reparto
# uniforme trasladado, no una medida. Aqui se mide donde el campo ya se ha
# reorganizado, y se anade lo que la Formulacion I no puede dar.
#
# Geometria (Tabla 1 del articulo):
#   canal de llegada   x [-10, 0]   y [-2,  2]   b0 = 4 m
#   ramal 1 (recto)    x [  2, 9]   y [-2,  1]   b1 = 3 m
#   ramal 2 (lateral)  x [  0, 2]   y [ 2, 10]   b2 = 2 m
#   esquina singular en (x, y) = (2, 1)
# El ramal lateral arranca de la pared y = +2, de modo que la divisoria se
# acerca a esa pared conforme el agua se aproxima al nudo.
#
#   (A1) y*(x): traza de la superficie divisoria a lo largo del canal de
#        llegada, integrada en vertical. Mide por caudal acumulado, no por
#        lineas de corriente sembradas.
#   (A2) y*(z): traza de la misma superficie a distintas cotas, en la seccion
#        inmediatamente anterior al nudo. Si depende de z, la divisoria esta
#        alabeada y la Formulacion I, que es plana, no puede representarla.
#
# Uso:  ParaView > Edit > Reset Session
#       View > Python Shell > boton "Run Script" > elegir este archivo.

import os
from paraview.simple import *
from paraview import servermanager as sm

CASO_DIR = r"\\wsl.localhost\Ubuntu\home\profesional\simulaciones\T2_v5\U_umbral_14cm"
T_OBJETIVO = 200.0
PHI = 0.3314
B0, Y_IZQ, Y_LAT = 4.0, -2.0, 2.0      # ancho y paredes del canal de llegada

ESTACIONES_X = [-8.0, -6.0, -4.0, -2.0, -1.0, -0.5, -0.2]
X_PERFIL     = [-2.0, -0.2]            # donde se mide y*(z)
COTAS_Z      = [0.1, 0.3, 0.5, 0.7, 0.9, 1.1, 1.3]

marcador = os.path.join(CASO_DIR, "caso.foam")
if not os.path.exists(marcador):
    open(marcador, "w").close()

r = OpenFOAMReader(FileName=marcador)
r.MeshRegions = ["internalMesh"]
r.CellArrays = ["alpha.water", "U"]
r.UpdatePipeline()
tiempos = list(r.TimestepValues or [])
t = min(tiempos, key=lambda v: abs(v - T_OBJETIVO))
r.UpdatePipeline(t)
print("instante leido: %.3f s" % t)

c2p = CellDatatoPointData(Input=r)
c2p.UpdatePipeline(t)


def integra(fuente, nombre):
    iv = IntegrateVariables(Input=fuente)
    iv.DivideCellDataByVolume = 0
    iv.UpdatePipeline(t)
    d = sm.Fetch(iv)
    a = d.GetPointData().GetArray(nombre)
    v = a.GetValue(0) if a and a.GetNumberOfTuples() else 0.0
    Delete(iv)
    return v


# ======================================================= (A1)  y*(x)
print("")
print("=== (A1) traza de la superficie divisoria en el canal de llegada")
print("  La divisoria separa el agua que sale por el ramal recto (abajo, hacia")
print("  y = -2) de la que sale por el lateral (arriba, hacia y = +2).")
print("")
print("%8s %10s %10s %10s %12s" % ("x (m)", "Q (m3/s)", "y* (m)", "(y*+2)/4", "d a pared (m)"))

traza = []
for xs in ESTACIONES_X:
    sx = Slice(Input=c2p)
    sx.SliceType = "Plane"
    sx.SliceType.Origin = [xs, 0.0, 0.0]
    sx.SliceType.Normal = [1.0, 0.0, 0.0]
    qx = Calculator(Input=sx)
    qx.ResultArrayName = "qx"
    qx.Function = '"alpha.water"*U_X'
    qx.UpdatePipeline(t)

    Q = integra(qx, "qx")
    objetivo = (1.0 - PHI) * Q

    def acum(y0):
        cl = Clip(Input=qx)
        cl.ClipType = "Plane"
        cl.ClipType.Origin = [0.0, y0, 0.0]
        cl.ClipType.Normal = [0.0, 1.0, 0.0]
        cl.Invert = 1
        cl.UpdatePipeline(t)
        v = integra(cl, "qx")
        Delete(cl)
        return v

    a, b = Y_IZQ, Y_LAT
    for _ in range(16):
        m = 0.5 * (a + b)
        if acum(m) < objetivo:
            a = m
        else:
            b = m
    ye = 0.5 * (a + b)
    traza.append((xs, ye))
    print("%8.2f %10.4f %10.4f %10.4f %12.4f"
          % (xs, Q, ye, (ye - Y_IZQ) / B0, Y_LAT - ye))
    Delete(qx); Delete(sx)

print("")
print("  reparto uniforme daria (y*+2)/4 = 1 - phi = %.4f, es decir y* = %.4f m"
      % (1.0 - PHI, Y_IZQ + (1.0 - PHI) * B0))
if len(traza) >= 2:
    print("  desplazamiento entre x = %.1f y x = %.1f : %+.4f m"
          % (traza[0][0], traza[-1][0], traza[-1][1] - traza[0][1]))


# ======================================================= (A2)  y*(z)
print("")
print("=== (A2) la misma superficie, cota por cota")
print("  Si y* cambia con z, la divisoria esta alabeada y no es la linea plana")
print("  que supone la Formulacion I.")

for xp in X_PERFIL:
    print("")
    print("  seccion x = %.2f m" % xp)
    print("  %8s %12s %12s %12s" % ("z (m)", "q lineal", "y* (m)", "d a pared"))
    valores = []
    for zc in COTAS_Z:
        pol = PlotOverLine(Input=c2p)
        try:
            pol.Point1 = [xp, Y_IZQ, zc]
            pol.Point2 = [xp, Y_LAT, zc]
        except Exception:
            pol.Source.Point1 = [xp, Y_IZQ, zc]
            pol.Source.Point2 = [xp, Y_LAT, zc]
        for atrib, valor in (("SamplingPattern", "Sample Uniformly"),
                             ("Resolution", 600)):
            try:
                setattr(pol, atrib, valor)
            except Exception:
                try:
                    setattr(pol.Source, atrib, valor)
                except Exception:
                    pass
        pol.UpdatePipeline(t)

        d = sm.Fetch(pol)
        pd = d.GetPointData()
        aa, uu = pd.GetArray("alpha.water"), pd.GetArray("U")
        n = d.GetNumberOfPoints()
        if not (aa and uu and n > 2):
            print("  %8.2f %12s" % (zc, "sin datos"))
            Delete(pol)
            continue

        ys, qs = [], []
        for i in range(n):
            ys.append(d.GetPoint(i)[1])
            al = aa.GetValue(i)
            ux = uu.GetTuple3(i)[0]
            qs.append((al if al == al else 0.0) * (ux if ux == ux else 0.0))

        cum, tot = [0.0], 0.0
        for i in range(1, n):
            tot += 0.5 * (qs[i] + qs[i - 1]) * (ys[i] - ys[i - 1])
            cum.append(tot)

        if abs(tot) < 1e-9:
            print("  %8.2f %12.5f %12s" % (zc, tot, "seca"))
            Delete(pol)
            continue

        obj = (1.0 - PHI) * tot
        ye = ys[-1]
        for i in range(1, n):
            if cum[i] >= obj:
                dc = cum[i] - cum[i - 1]
                f = (obj - cum[i - 1]) / dc if abs(dc) > 1e-12 else 0.0
                ye = ys[i - 1] + f * (ys[i] - ys[i - 1])
                break
        valores.append(ye)
        print("  %8.2f %12.5f %12.4f %12.4f" % (zc, tot, ye, Y_LAT - ye))
        Delete(pol)

    if len(valores) >= 2:
        print("  alabeo (max - min de y* en la vertical): %.4f m"
              % (max(valores) - min(valores)))

print("")
print("Listo. Copie todo lo impreso.")
