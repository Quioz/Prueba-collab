# -*- coding: utf-8 -*-
# Trabajo 2 - figura 2: zona de separacion en el ramal lateral.
# Monta la vista en planta, colorea el corte por |U|, resalta la zona de
# retorno y guarda el PNG a 2400x1600 con fondo blanco.
#
# Uso: ParaView > View > Python Shell > Run Script,
#      despues de figuras_t2.py y de medir_separacion.py

import os
from paraview.simple import *

T = 250.0
MALLA = "10cm"
SALIDA = r"E:\02. H&H - CICLO II\TAREAS CICLO - II\2. FLUJO EN SUPERFICIE LIBRE\Tarea 02\figuras"
os.makedirs(SALIDA, exist_ok=True)

corte = FindSource('F2_corte')
zona = FindSource('sep_ramal2_plano')
if corte is None or zona is None:
    raise RuntimeError("Faltan F2_corte o sep_ramal2_plano. "
                       "Ejecute antes figuras_t2.py y medir_separacion.py")

vista = GetActiveViewOrCreate('RenderView')

# ---- apagar todo lo que haya encendido
for p in GetSources().values():
    try:
        Hide(p, vista)
    except Exception:
        pass

# ---- el corte, coloreado por la magnitud de la velocidad
d = Show(corte, vista)
d.Representation = 'Surface'
ColorBy(d, ('POINTS', 'U', 'Magnitude'))
d.RescaleTransferFunctionToDataRange(True, False)
d.SetScalarBarVisibility(vista, True)
lut = GetColorTransferFunction('U')
lut.ApplyPreset('Viridis (matplotlib)', True)
barra = GetScalarBar(lut, vista)
barra.Title = '|U|'
barra.ComponentTitle = 'm/s'
barra.TitleColor = [0.0, 0.0, 0.0]
barra.LabelColor = [0.0, 0.0, 0.0]
barra.ScalarBarLength = 0.33
barra.WindowLocation = 'Lower Right Corner'

# ---- la zona de retorno, en rojo opaco encima
z = Show(zona, vista)
z.Representation = 'Surface'
ColorBy(z, None)
z.AmbientColor = [0.80, 0.10, 0.10]
z.DiffuseColor = [0.80, 0.10, 0.10]
z.Opacity = 0.65

# ---- flechas de velocidad, para que se lea el giro
fl = FindSource('fig2_flechas')
if fl is None:
    fl = Glyph(registrationName='fig2_flechas', Input=corte, GlyphType='Arrow')
fl.OrientationArray = ['POINTS', 'U']
fl.ScaleArray = ['POINTS', 'U']
fl.ScaleFactor = 0.35
fl.GlyphMode = 'Every Nth Point'
fl.Stride = 12
fl.UpdatePipeline(T)
g = Show(fl, vista)
ColorBy(g, None)
g.AmbientColor = [0.12, 0.12, 0.12]
g.DiffuseColor = [0.12, 0.12, 0.12]

# ---- vista en planta, x a la derecha, y hacia arriba
vista.InteractionMode = '2D'
vista.CameraPosition = [1.5, 4.0, 40.0]
vista.CameraFocalPoint = [1.5, 4.0, 0.8]
vista.CameraViewUp = [0.0, 1.0, 0.0]
vista.CameraParallelProjection = 1
vista.CameraParallelScale = 6.8
vista.UseColorPaletteForBackground = 0
vista.Background = [1.0, 1.0, 1.0]
vista.Background2 = [1.0, 1.0, 1.0]
vista.OrientationAxesVisibility = 1
vista.OrientationAxesLabelColor = [0.0, 0.0, 0.0]

Render()

ruta = os.path.join(SALIDA, "separacion_planta_%s.png" % MALLA)
SaveScreenshot(ruta, vista, ImageResolution=[2400, 1600],
               TransparentBackground=0)
print("escrito:", ruta)

b = zona.GetDataInformation().GetBounds()
print("zona de retorno en z = 0.8 :")
print("   pegada a la pared x = 0, de y = %.3f a y = %.3f" % (b[2], b[3]))
print("   Ls = %.4f m   ancho = %.4f m   Ls/b2 = %.4f"
      % (b[3] - b[2], b[1] - b[0], (b[3] - b[2]) / 2.0))
