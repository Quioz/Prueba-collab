# -*- coding: utf-8 -*-
# Trabajo 2 (MIH-626) - figuras de campo sobre la corrida limpia.
#
# Saca de una sola pasada todo lo que le falta al apartado de resultados,
# tomando la corrida de 0.14 m CON umbral, que es la unica que alcanza regimen
# permanente de verdad y la unica cuyo nivel de agua esta determinado por el
# planteamiento. Las figuras anteriores salian de la malla de 0.10 m sin
# umbral, a t = 250 s, de una corrida que nunca se asento.
#
# Escribe en la carpeta de figuras del proyecto LaTeX:
#
#   superficie_libre.png        isosuperficie alpha = 0.5 coloreada por cota
#   separacion_planta.png       planta en z = 0.8 m, |U|, burbuja en rojo
#   seccion_y3.png              corrientes secundarias en el ramal lateral
#   seccion_y5.png                 (velocidad en el plano de la seccion)
#   seccion_y9.png
#   lineas_corriente.png        lineas de corriente y superficie divisoria
#   perfil_P1..P5_14cm_umbral.csv   para figura_presiones.py
#
# y ademas imprime en pantalla las medidas de la zona de separacion que van a
# la tabla, por ramal, con el mismo criterio que medir_separacion.py: solo
# agua (alpha > 0.5), componente longitudinal al ramal por debajo de -0.01 m/s,
# y cada ramal medido con su propia componente.
#
# Uso:  ParaView > Edit > Reset Session
#       View > Python Shell > boton "Run Script" > elegir este archivo.

import os
from paraview.simple import *

# ---------------------------------------------------------------- rutas
CASO_DIR = r"\\wsl.localhost\Ubuntu\home\profesional\simulaciones\T2_v5\U_umbral_14cm"
# Las figuras y los CSV van dentro del proyecto LaTeX, que asi queda
# autocontenido. Alli vive tambien figura_presiones.py, que lee los CSV de su
# propia carpeta. No se usa ninguna ruta con .. porque TeX Live, por omision,
# se niega a abrir archivos a traves de ellas (openin_any = p).
SALIDA = (r"E:\02. H&H - CICLO II\TAREAS CICLO - II\2. FLUJO EN SUPERFICIE LIBRE"
          r"\Tarea 02\Informe Latex T2\figuras")
MALLA = "14cm_umbral"

# ------------------------------------------------------------ constantes
B2 = 2.0                 # ancho del ramal lateral, para Ls / b2
Z_PLANO = 0.8            # cota del plano horizontal de analisis
RETORNO = -0.01          # velocidad por debajo de la cual se cuenta retorno
COTA_MIN, COTA_MAX = 0.0, 1.8
U_MAX = (0.0, 4.0)       # escala de |U| en las plantas, redonda a proposito
U_SEC = (0.0, 1.2)       # escala de la velocidad en el plano de las secciones
MARCAS_SEC = [0.0, 0.3, 0.6, 0.9, 1.2]   # si no, ParaView rotula cada 0.1
ANCHO_S, ALTO_S = 1000, 680  # proporcion 1.47: la que hace falta para que la
                             # seccion, de 2 m de ancho, quepa con el campo
                             # vertical que exige dejar sitio a la barra
PUNTOS = [('P1', -6.0, 0.0), ('P2', 0.0, 0.0), ('P3', 2.4, 0.6),
          ('P4', 1.0, 3.0), ('P5', 5.0, -0.5)]
SECCIONES_Y = [3.0, 5.0, 9.0]

ANCHO, ALTO = 1140, 680
LETRA_TITULO, LETRA_ROTULO = 38, 34
PRESETS = ['Viridis (matplotlib)', 'viridis', 'Viridis', 'Black-Body Radiation']

os.makedirs(SALIDA, exist_ok=True)


def poner(p, **kv):
    for k, v in kv.items():
        try:
            setattr(p, k, v)
        except Exception:
            print("   aviso: esta version no tiene la propiedad", k)


def barra(lut, vista, titulo, marcas=None):
    b = GetScalarBar(lut, vista)
    poner(b, Title=titulo, ComponentTitle='', Orientation='Horizontal',
          WindowLocation='Any Location', Position=[0.14, 0.03],
          ScalarBarLength=0.72, ScalarBarThickness=14,
          TitleColor=[0, 0, 0], LabelColor=[0, 0, 0],
          TitleFontSize=LETRA_TITULO, LabelFontSize=LETRA_ROTULO)
    # Solo las posiciones de las marcas. No se tocan AutomaticLabelFormat ni
    # LabelFormat: fijados a la vez con estas, ParaView 6.1 escribe la propia
    # cadena de formato, «%.1f», en lugar del numero.
    if marcas:
        poner(b, UseCustomLabels=1, CustomLabels=marcas)
    return b


def colorear(disp, vista, campo, titulo, rango=None, marcas=None):
    ColorBy(disp, ('POINTS', campo))
    lut = GetColorTransferFunction(campo)
    for nombre in PRESETS:
        try:
            lut.ApplyPreset(nombre, True)
            break
        except Exception:
            continue
    # Un rango redondo no es cosmetica: con limites como 0.55 a 3.9 ParaView
    # pone marcas cada 0.2 y los rotulos se solapan hasta ser ilegibles.
    if rango:
        lut.RescaleTransferFunction(rango[0], rango[1])
    else:
        disp.RescaleTransferFunctionToDataRange(True, False)
    barra(lut, vista, titulo, marcas)
    disp.SetScalarBarVisibility(vista, True)
    return lut


def guardar(vista, nombre, tam=None):
    Render()
    destino = os.path.join(SALIDA, nombre)
    SaveScreenshot(destino, vista, ImageResolution=list(tam or (ANCHO, ALTO)),
                   TransparentBackground=0)
    print("   escrito:", nombre)


def vista_limpia(tam=None):
    v = GetActiveViewOrCreate('RenderView')
    v.ViewSize = list(tam or (ANCHO, ALTO))
    poner(v, UseColorPaletteForBackground=0, Background=[1, 1, 1],
          OrientationAxesVisibility=0, CameraParallelProjection=1)
    for s in GetSources().values():
        try:
            Hide(s, v)
        except Exception:
            pass
    return v


def camara(vista, posicion, foco, escala):
    c = GetActiveCamera()
    c.SetFocalPoint(*foco)
    c.SetPosition(*posicion)
    c.SetViewUp(0.0, 0.0, 1.0)
    vista.CameraParallelScale = escala


def planta(vista):
    """Vista cenital, encuadrada para que la barra de color no pise el canal.

    El dominio ocupa 12 m en y, de -2 a 10. La barra con su titulo, que se
    dibuja encima de ella, ocupa el 20 % bajo de la imagen, no el 15: el campo
    vertical ha de ser al menos 12/0.80 = 15 m. Con 15.6 m centrados en
    y = 2.68 el canal va del 20 % al 97 % de la altura."""
    c = GetActiveCamera()
    c.SetFocalPoint(0.0, 2.68, Z_PLANO)
    c.SetPosition(0.0, 2.68, 40.0)
    c.SetViewUp(0.0, 1.0, 0.0)
    vista.CameraParallelScale = 7.8


# ================================================================ lector
print("=" * 66)
print("Figuras de campo del Trabajo 2, sobre la corrida de 0.14 m con umbral")
print("=" * 66)

foam = os.path.join(CASO_DIR, "caso.foam")
if not os.path.isdir(CASO_DIR):
    raise SystemExit("No existe la carpeta del caso: " + CASO_DIR)
if not os.path.isfile(foam):
    open(foam, "w").close()
    print("creado el archivo marcador caso.foam")

caso = OpenFOAMReader(registrationName='caso.foam', FileName=foam)
poner(caso, MeshRegions=['internalMesh'],
      CellArrays=['U', 'alpha.water', 'p', 'p_rgh'],
      SkipZeroTime=1, Createcelltopointfiltereddata=0)
caso.UpdatePipeline()

ts = list(caso.TimestepValues or [])
if not ts:
    raise SystemExit("El lector no encontro instantes guardados. Revise CASO_DIR.")
T = ts[-1]
print("instante usado: %.2f s   (de %d guardados, el ultimo)" % (T, len(ts)))

Z = CellDatatoPointData(registrationName='Z', Input=caso)
poner(Z, ProcessAllArrays=1)
Z.UpdatePipeline(T)


# ====================================================== 1. superficie libre
print("")
print("--- 1. superficie libre")
v = vista_limpia()
v.ViewTime = T
caja = Show(Outline(registrationName='caja', Input=caso), v)
poner(caja, AmbientColor=[0.65] * 3, DiffuseColor=[0.65] * 3, LineWidth=1.2)

sup = Contour(registrationName='sup', Input=Z)
poner(sup, ContourBy=['POINTS', 'alpha.water'], Isosurfaces=[0.5], ComputeNormals=1)
sup.UpdatePipeline(T)
cota = Calculator(registrationName='cota', Input=sup)
poner(cota, ResultArrayName='cota', Function='coordsZ')
cota.UpdatePipeline(T)

d = Show(cota, v)
poner(d, Representation='Surface')
colorear(d, v, 'cota', 'cota de la lámina (m)', (COTA_MIN, COTA_MAX))
camara(v, (-21.0, -19.0, 15.0), (0.0, 3.0, 0.6), 7.0)
guardar(v, "superficie_libre.png")
try:
    r = cota.GetPointDataInformation().GetArray('cota').GetComponentRange(0)
    print("   cota de la lámina: de %.3f a %.3f m" % r)
except Exception as e:
    print("   no se pudo leer el rango de cotas:", e)


# ================================= 2. plano horizontal: planta y separacion
print("")
print("--- 2. plano horizontal en z = %.2f m" % Z_PLANO)
plano = Slice(registrationName='plano', Input=Z)
plano.SliceType = 'Plane'
plano.SliceType.Origin = [0.0, 0.0, Z_PLANO]
plano.SliceType.Normal = [0.0, 0.0, 1.0]
plano.UpdatePipeline(T)

# solo la parte con agua: fuera del liquido la velocidad no significa nada
agua = Threshold(registrationName='agua_plano', Input=plano)
poner(agua, Scalars=['POINTS', 'alpha.water'], LowerThreshold=0.5,
      UpperThreshold=1.5)
agua.UpdatePipeline(T)

vel = Calculator(registrationName='vel', Input=agua)
poner(vel, ResultArrayName='Umod', Function='mag(U)')
vel.UpdatePipeline(T)


def zona_retorno(etiqueta, expresion, origen, normal):
    """Celdas con flujo de retorno en un ramal. Devuelve el filtro y las medidas."""
    c = Calculator(registrationName='w_' + etiqueta, Input=agua)
    poner(c, AttributeType='Point Data', ResultArrayName='w', Function=expresion)
    k = Clip(registrationName='k_' + etiqueta, Input=c)
    k.ClipType = 'Plane'
    k.ClipType.Origin = origen
    k.ClipType.Normal = normal
    k.Invert = 0
    t = Threshold(registrationName='ret_' + etiqueta, Input=k)
    poner(t, Scalars=['POINTS', 'w'], LowerThreshold=-10.0, UpperThreshold=RETORNO)
    t.UpdatePipeline(T)
    n = t.GetDataInformation().GetNumberOfCells()
    print("")
    print("    %s: %d celdas con retorno" % (etiqueta, n))
    if n == 0:
        print("       no hay flujo de retorno medible")
        return t, None
    b = t.GetDataInformation().GetBounds()
    L = (b[3] - b[2]) if etiqueta.startswith('ramal 2') else (b[1] - b[0])
    ancho = (b[1] - b[0]) if etiqueta.startswith('ramal 2') else (b[3] - b[2])
    print("       x %.3f a %.3f   y %.3f a %.3f" % (b[0], b[1], b[2], b[3]))
    print("       Ls = %.3f m   ancho = %.3f m   Ls/b2 = %.3f" % (L, ancho, L / B2))
    return t, (n, L, ancho, L / B2)

# el ramal recto avanza en +x: el retorno es Ux < 0, y solo cuenta en x > 2.05
r1, m1 = zona_retorno('ramal 1 (recto)', 'U_X', [2.05, 0.0, 0.0], [1.0, 0.0, 0.0])
# el lateral avanza en +y: el retorno es Uy < 0, y solo cuenta en y > 2.05
r2, m2 = zona_retorno('ramal 2 (lateral)', 'U_Y', [0.0, 2.05, 0.0], [0.0, 1.0, 0.0])

v = vista_limpia()
v.ViewTime = T
d = Show(vel, v)
poner(d, Representation='Surface')
colorear(d, v, 'Umod', 'módulo de la velocidad (m/s)', U_MAX)
for fuente in (r1, r2):
    if fuente is None:
        continue
    dr = Show(fuente, v)
    poner(dr, Representation='Surface', AmbientColor=[0.80, 0.10, 0.12],
          DiffuseColor=[0.80, 0.10, 0.12], Opacity=0.85)
    try:
        ColorBy(dr, None)
    except Exception:
        pass
planta(v)
guardar(v, "separacion_planta.png")


# ============================== 3. secciones del ramal lateral (secundarias)
print("")
print("--- 3. corrientes secundarias en el ramal lateral")
for y0 in SECCIONES_Y:
    s = Slice(registrationName='sec_%g' % y0, Input=Z)
    s.SliceType = 'Plane'
    s.SliceType.Origin = [0.0, y0, 0.0]
    s.SliceType.Normal = [0.0, 1.0, 0.0]
    s.UpdatePipeline(T)
    a = Threshold(registrationName='sec_agua_%g' % y0, Input=s)
    poner(a, Scalars=['POINTS', 'alpha.water'], LowerThreshold=0.5, UpperThreshold=1.5)
    # velocidad contenida en el plano de la seccion: componentes x y z
    c = Calculator(registrationName='sec_c_%g' % y0, Input=a)
    poner(c, ResultArrayName='Uplano', Function='sqrt(U_X*U_X + U_Z*U_Z)')
    c.UpdatePipeline(T)
    cv = Calculator(registrationName='sec_v_%g' % y0, Input=c)
    poner(cv, ResultArrayName='Uvec', Function='U_X*iHat + U_Z*kHat')
    cv.UpdatePipeline(T)

    v = vista_limpia((ANCHO_S, ALTO_S))
    v.ViewTime = T
    d = Show(cv, v)
    poner(d, Representation='Surface')
    # La barra va horizontal abajo. En vertical, a la derecha, los rotulos se
    # salen del lienzo y el titulo no llega a dibujarse.
    #
    # Y va sin titulo. La seccion es ancha y baja, de modo que llenar el
    # encuadre y dejar sitio al titulo son exigencias incompatibles: cualquier
    # margen que no pise la lamina deja la figura pequena. Como el pie de la
    # figura ya dice que el color es la velocidad contenida en el plano de la
    # seccion, el rotulo de la barra no aporta nada y se suprime.
    colorear(d, v, 'Uplano', '', U_SEC, MARCAS_SEC)
    g = Glyph(registrationName='sec_g_%g' % y0, Input=cv, GlyphType='Arrow')
    # flechas de tamano fijo y repartidas por el area: escaladas por el modulo
    # solo se ven las de la zona rapida y la circulacion transversal, que es
    # debil, queda invisible
    poner(g, OrientationArray=['POINTS', 'Uvec'],
          ScaleArray=['POINTS', 'No scale array'], ScaleFactor=0.13,
          GlyphMode='Uniform Spatial Distribution (Bounds Based)',
          MaximumNumberOfSamplePoints=140)
    g.UpdatePipeline(T)
    dg = Show(g, v)
    try:
        ColorBy(dg, None)
    except Exception:
        pass
    poner(dg, AmbientColor=[0.1] * 3, DiffuseColor=[0.1] * 3)
    # Mismo criterio que en planta: la barra y su titulo se quedan el 20 %
    # bajo. Campo vertical de 1.5 m centrado en z = 0.45, con lo que la
    # lamina, de 0 a ~1.1 m, va del 20 % al 93 % de la altura.
    camara(v, (0.0, y0 - 30.0, 0.45), (1.0, y0, 0.45), 0.75)
    guardar(v, "seccion_y%g.png" % y0, (ANCHO_S, ALTO_S))


# ================================================== 4. lineas de corriente
print("")
print("--- 4. líneas de corriente")
agua3d = Threshold(registrationName='agua3d', Input=Z)
poner(agua3d, Scalars=['POINTS', 'alpha.water'], LowerThreshold=0.5, UpperThreshold=1.5)
agua3d.UpdatePipeline(T)

lin = StreamTracer(registrationName='lineas', Input=agua3d,
                   SeedType='Line')
poner(lin, Vectors=['POINTS', 'U'], MaximumStreamlineLength=40.0,
      IntegrationDirection='FORWARD')
try:
    lin.SeedType.Point1 = [-9.0, -1.9, Z_PLANO]
    lin.SeedType.Point2 = [-9.0, 1.9, Z_PLANO]
    lin.SeedType.Resolution = 60
except Exception:
    lin.SeedType.Center = [-9.0, 0.0, Z_PLANO]
lin.UpdatePipeline(T)

tubo = Tube(registrationName='tubo', Input=lin)
poner(tubo, Scalars=['POINTS', 'U'], Vectors=['POINTS', 'U'], Radius=0.035)
tubo.UpdatePipeline(T)

v = vista_limpia()
v.ViewTime = T
# sin caja: en planta la caja envolvente es un rectangulo que no coincide con
# las paredes del canal y se lee como si lo fuera
d = Show(tubo, v)
try:
    GetColorTransferFunction('U').VectorMode = 'Magnitude'
except Exception:
    pass
colorear(d, v, 'U', 'módulo de la velocidad (m/s)', U_MAX)
planta(v)
guardar(v, "lineas_corriente.png")


# ============================================ 5. perfiles de presion a CSV
print("")
print("--- 5. perfiles verticales de presión")
for nombre, x, y in PUNTOS:
    pl = PlotOverLine(registrationName='perfil_' + nombre, Input=Z)
    try:
        pl.Point1 = [x, y, 0.02]
        pl.Point2 = [x, y, 2.38]
        pl.Resolution = 120
    except Exception:
        pl.Source.Point1 = [x, y, 0.02]
        pl.Source.Point2 = [x, y, 2.38]
        pl.Source.Resolution = 120
    pl.UpdatePipeline(T)
    archivo = os.path.join(SALIDA, "perfil_%s_%s.csv" % (nombre, MALLA))
    SaveData(archivo, proxy=pl, Precision=8, FieldAssociation='Point Data')
    print("   escrito: perfil_%s_%s.csv" % (nombre, MALLA))


# =========================================================== resumen final
print("")
print("=" * 66)
print("RESUMEN para la tabla de la zona de separación (z = %.2f m, t = %.0f s)" % (Z_PLANO, T))
print("=" * 66)
for etq, m in (("ramal 1 (recto) ", m1), ("ramal 2 (lateral)", m2)):
    if m is None:
        print("   %s : sin flujo de retorno" % etq)
    else:
        print("   %s : %d celdas, Ls = %.3f m, ancho = %.3f m, Ls/b2 = %.3f"
              % (etq, m[0], m[1], m[2], m[3]))
print("")
print("Figuras y CSV en:", SALIDA)
print("Despues, para la figura de presiones:")
print("   python figura_presiones.py %s 0.14" % MALLA)
print("=" * 66)
