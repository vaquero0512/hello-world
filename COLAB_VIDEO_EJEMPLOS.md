# 🎥 Detección de Vehículos en VIDEO - Google Colab

## ⚡ Inicio Rápido Video

### Paso 1: Copiar configuración inicial en Colab

```python
import subprocess, sys
subprocess.check_call([sys.executable, '-m', 'pip', 'install', '-q', 'ultralytics'])

import cv2, numpy as np
from ultralytics import YOLO
import matplotlib.pyplot as plt
from base64 import b64encode
from IPython.display import HTML
from pathlib import Path
import urllib.request

class DetectorVideoUAV:
    def __init__(self, modelo='yolov8m.pt', confianza=0.5):
        self.modelo = YOLO(modelo)
        self.confianza = confianza
        self.clases = {2: 'auto', 3: 'moto', 5: 'bus', 7: 'camión'}

    def procesar_video(self, ruta_video, ruta_salida=None, mostrar_cada_n_frames=30):
        print(f"📹 Procesando: {Path(ruta_video).name}")
        cap = cv2.VideoCapture(ruta_video)
        if not cap.isOpened():
            raise ValueError(f"No se pudo abrir: {ruta_video}")

        fps = int(cap.get(cv2.CAP_PROP_FPS))
        ancho = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        alto = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

        print(f"   Resolución: {ancho}x{alto} | FPS: {fps} | Frames: {total_frames}\n")

        if ruta_salida is None:
            ruta_salida = '/tmp/video_detectado.mp4'

        fourcc = cv2.VideoWriter_fourcc(*'mp4v')
        out = cv2.VideoWriter(ruta_salida, fourcc, fps, (ancho, alto))

        frame_actual = 0
        vehículos_por_frame = []

        while True:
            ret, frame = cap.read()
            if not ret:
                break

            resultados = self.modelo(frame, conf=self.confianza)
            frame_anotado = self._anotar(frame, resultados[0])
            out.write(frame_anotado)

            num_vehículos = len(resultados[0].boxes)
            vehículos_por_frame.append(num_vehículos)
            frame_actual += 1

            if frame_actual % mostrar_cada_n_frames == 0:
                porcentaje = (frame_actual / total_frames) * 100
                print(f"⏳ {frame_actual}/{total_frames} ({porcentaje:.1f}%)")

        cap.release()
        out.release()

        print(f"\n✅ Completado\n")

        stats = {
            'frames': frame_actual,
            'fps': fps,
            'total_vehículos': sum(vehículos_por_frame),
            'promedio': np.mean(vehículos_por_frame),
            'máximo': max(vehículos_por_frame),
            'mínimo': min(vehículos_por_frame),
            'detecciones': vehículos_por_frame,
            'salida': ruta_salida
        }

        return stats

    def _anotar(self, frame, resultados):
        anotado = frame.copy()
        for box in resultados.boxes:
            x1, y1, x2, y2 = box.xyxy[0].cpu().numpy().astype(int)
            confianza = box.conf[0].cpu().numpy()
            clase_id = int(box.cls[0].cpu().numpy())
            if clase_id in self.clases:
                nombre = self.clases[clase_id]
                cv2.rectangle(anotado, (x1, y1), (x2, y2), (0, 255, 0), 2)
                texto = f"{nombre}: {confianza:.0%}"
                tam_texto, _ = cv2.getTextSize(texto, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 1)
                cv2.rectangle(anotado, (x1, y1-25), (x1+tam_texto[0], y1), (0, 255, 0), -1)
                cv2.putText(anotado, texto, (x1, y1-5), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 1)
        return anotado

    def estadísticas(self, stats):
        fig, axes = plt.subplots(2, 2, figsize=(14, 8))

        axes[0, 0].plot(stats['detecciones'], color='steelblue')
        axes[0, 0].set_title('Vehículos por Frame', fontweight='bold')
        axes[0, 0].set_ylabel('Cantidad')
        axes[0, 0].grid(True, alpha=0.3)

        axes[0, 1].hist(stats['detecciones'], bins=20, color='coral', edgecolor='black')
        axes[0, 1].set_title('Distribución', fontweight='bold')
        axes[0, 1].axvline(stats['promedio'], color='red', linestyle='--', label=f"Avg: {stats['promedio']:.1f}")
        axes[0, 1].legend()

        axes[1, 0].axis('off')
        info = f"""📊 RESULTADOS VIDEO

Frames: {stats['frames']}
FPS: {stats['fps']}
Duración: {stats['frames']/stats['fps']:.1f}s

Total vehículos: {stats['total_vehículos']}
Promedio: {stats['promedio']:.2f}/frame
Máximo: {stats['máximo']}
Mínimo: {stats['mínimo']}"""
        axes[1, 0].text(0.1, 0.5, info, fontsize=11, family='monospace',
                       verticalalignment='center', bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.5))

        window = max(1, len(stats['detecciones']) // 10)
        promedio_movil = np.convolve(stats['detecciones'], np.ones(window)/window, mode='valid')
        axes[1, 1].plot(stats['detecciones'], alpha=0.3, label='Real')
        axes[1, 1].plot(range(len(promedio_movil)), promedio_movil, color='red', linewidth=2, label='Tendencia')
        axes[1, 1].set_title('Tendencia', fontweight='bold')
        axes[1, 1].legend()
        axes[1, 1].grid(True, alpha=0.3)

        plt.tight_layout()
        plt.show()

    def mostrar_video(self, ruta_video):
        with open(ruta_video, 'rb') as f:
            video_data = f.read()
        data_url = "data:video/mp4;base64," + b64encode(video_data).decode()
        return HTML(f'<video width=800 controls><source src="{data_url}" type="video/mp4"></video>')

detector_video = DetectorVideoUAV()
print("✅ Detector de video listo")
```

---

## 📋 EJEMPLOS

### Ejemplo 1️⃣: Subir video desde tu PC

```python
from google.colab import files

print("Selecciona un video...")
subida = files.upload()

for nombre_archivo in subida.keys():
    ruta_video = f'/tmp/{nombre_archivo}'
    with open(ruta_video, 'wb') as f:
        f.write(subida[nombre_archivo])
    
    # Procesar
    stats = detector_video.procesar_video(ruta_video)
    
    # Mostrar estadísticas
    detector_video.estadísticas(stats)
    
    # Reproducir video procesado
    print("\n🎬 Video procesado:")
    display(detector_video.mostrar_video(stats['salida']))
```

### Ejemplo 2️⃣: Descargar video procesado

```python
from google.colab import files

# Después de procesar
files.download('/tmp/video_detectado.mp4')
```

### Ejemplo 3️⃣: Procesar video desde URL

```python
# Descargar video desde URL
import urllib.request

url = "https://example.com/video.mp4"
ruta_video = '/tmp/video_descargado.mp4'

print("📥 Descargando video...")
urllib.request.urlretrieve(url, ruta_video)

# Procesar
stats = detector_video.procesar_video(ruta_video)
detector_video.estadísticas(stats)
```

### Ejemplo 4️⃣: Procesar desde Google Drive

```python
from google.colab import drive
drive.mount('/content/drive')

# Reemplaza con tu ruta
ruta_video = '/content/drive/My Drive/mi_video_uav.mp4'

stats = detector_video.procesar_video(ruta_video)
detector_video.estadísticas(stats)

# Guardar resultado en Drive
import shutil
shutil.copy(stats['salida'], '/content/drive/My Drive/video_detectado.mp4')
print("✅ Video guardado en Google Drive")
```

### Ejemplo 5️⃣: Cambiar modelo (velocidad/precisión)

```python
# Modelo rápido (para videos largos)
detector_video = DetectorVideoUAV(modelo='yolov8s.pt')
stats = detector_video.procesar_video(ruta_video)

# Modelo preciso (para máxima detección)
detector_video = DetectorVideoUAV(modelo='yolov8l.pt')
stats = detector_video.procesar_video(ruta_video)
```

### Ejemplo 6️⃣: Ajustar confianza

```python
# Baja confianza = más detecciones (falsos positivos)
detector_video = DetectorVideoUAV(confianza=0.3)
stats = detector_video.procesar_video(ruta_video)

# Alta confianza = menos pero más seguras
detector_video = DetectorVideoUAV(confianza=0.8)
stats = detector_video.procesar_video(ruta_video)
```

### Ejemplo 7️⃣: Procesar múltiples videos

```python
from pathlib import Path

carpeta_videos = '/content/drive/My Drive/videos_uav'
resultados_globales = []

for video_path in Path(carpeta_videos).glob('*.mp4'):
    print(f"\n{'='*60}")
    print(f"Procesando: {video_path.name}")
    print('='*60)
    
    try:
        stats = detector_video.procesar_video(str(video_path))
        detector_video.estadísticas(stats)
        resultados_globales.append({
            'video': video_path.name,
            'stats': stats
        })
    except Exception as e:
        print(f"❌ Error: {e}")

# Resumen
print("\n" + "="*60)
print("RESUMEN GENERAL")
print("="*60)
for res in resultados_globales:
    print(f"\n{res['video']}")
    print(f"  Vehículos: {res['stats']['total_vehículos']}")
    print(f"  Promedio: {res['stats']['promedio']:.2f}/frame")
```

### Ejemplo 8️⃣: Extraer frames específicos con más vehículos

```python
stats = detector_video.procesar_video(ruta_video)

# Encontrar frames con más detecciones
detecciones = stats['detecciones']
frames_max = sorted(enumerate(detecciones), key=lambda x: x[1], reverse=True)[:5]

print("Top 5 frames con más detecciones:")
for frame_idx, num_vehículos in frames_max:
    print(f"  Frame {frame_idx}: {num_vehículos} vehículos")
```

---

## 🎯 Comparación: Imagen vs Video

| Característica | Imagen | Video |
|---|---|---|
| Velocidad | ⚡ Muy rápido | 🐢 Depende de duración |
| Análisis | Fotograma único | Temporal |
| Detecciones | 1 análisis | N frames |
| Memoria | Baja | Puede ser alta |
| Salida | 1 imagen | Archivo .mp4 |

---

## ⚙️ Recomendaciones por Video

| Tipo Video | Modelo | Confianza | Notas |
|---|---|---|---|
| **Corto (<30s)** | yolov8m | 0.5 | Balance óptimo |
| **Largo (>5min)** | yolov8s | 0.5 | Más rápido |
| **Alta precisión** | yolov8l | 0.6 | Máxima detección |
| **Tiempo real** | yolov8n | 0.4 | Procesamiento rápido |

---

## 🔧 Problemas Comunes

### "Video file not found"
```python
# Verificar que el archivo existe
import os
print(os.path.exists(ruta_video))  # Debe ser True
```

### "Frames are empty / Corrupted video"
```python
# Probar con formato diferente
# MP4 es más compatible
# Convertir: ffmpeg -i video.avi -c:v libx264 video.mp4
```

### "Out of memory"
```python
# Usar modelo más pequeño
detector_video = DetectorVideoUAV(modelo='yolov8n.pt')

# O reducir FPS
# ffmpeg -i video.mp4 -r 15 video_15fps.mp4
```

### "Progreso muy lento"
```python
# Usar modelo nano
detector_video = DetectorVideoUAV(modelo='yolov8n.pt')

# O procesar solo cada N frames
# (requiere modificación del código)
```

---

## 📊 Interpretar Resultados

Los gráficos muestran:

1. **Línea azul**: Detecciones en cada frame
2. **Histograma**: Distribución de detecciones
3. **Línea roja**: Tendencia general
4. **Tabla**: Estadísticas resumidas

**Análisis:**
- Picos = zonas con muchos vehículos
- Valles = zonas sin vehículos
- Tendencia creciente = más vehículos conforme avanza
- Tendencia decreciente = menos vehículos conforme avanza

---

## 💾 Guardar Resultados

```python
from google.colab import files

# Video
files.download(stats['salida'])

# Gráficos (guardar antes)
plt.savefig('/tmp/estadísticas.png', dpi=150, bbox_inches='tight')
files.download('/tmp/estadísticas.png')

# En Google Drive
import shutil
shutil.copy(stats['salida'], '/content/drive/My Drive/resultados/')
```

---

## 🚀 Tips Finales

✅ MP4 con códec H.264 funciona mejor en Colab
✅ Más pequeños los videos = procesamiento más rápido
✅ GPU de Colab es automática para YOLOv8
✅ Guardar en Drive los resultados importantes
✅ Usar modelo Medium (m) por defecto para balance

¡Listo para procesar videos! 🎬
