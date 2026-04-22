# 🚁 GUÍA COMPLETA: Detector de Vehículos UAV en Google Colab

## ⚡ Inicio Rápido (2 minutos)

### Paso 1: Abrir Google Colab
1. Ve a [https://colab.research.google.com/](https://colab.research.google.com/)
2. Haz clic en **"Nuevo notebook"**

### Paso 2: Copiar código de configuración
En la primera celda, copia y pega este código:

```python
# Instalar dependencias
import subprocess
import sys
subprocess.check_call([sys.executable, '-m', 'pip', 'install', '-q', 'ultralytics'])

# Importar librerías
import cv2
import numpy as np
from ultralytics import YOLO
import matplotlib.pyplot as plt
import urllib.request

class DetectorUAV:
    def __init__(self, modelo='yolov8m.pt', confianza=0.5):
        self.modelo = YOLO(modelo)
        self.confianza = confianza
        self.clases = {2: 'auto', 3: 'moto', 5: 'bus', 7: 'camión'}

    def detectar_imagen(self, ruta):
        img = cv2.imread(ruta)
        if img is None:
            raise ValueError(f"No se pudo cargar: {ruta}")
        resultados = self.modelo(img, conf=self.confianza)
        anotada = self._anotar(img, resultados[0])
        return anotada, resultados[0]

    def detectar_url(self, url):
        ruta_temp = '/tmp/temp.jpg'
        urllib.request.urlretrieve(url, ruta_temp)
        return self.detectar_imagen(ruta_temp)

    def _anotar(self, img, resultados):
        anotada = img.copy()
        for box in resultados.boxes:
            x1, y1, x2, y2 = box.xyxy[0].cpu().numpy().astype(int)
            confianza = box.conf[0].cpu().numpy()
            clase_id = int(box.cls[0].cpu().numpy())
            if clase_id in self.clases:
                nombre = self.clases[clase_id]
                cv2.rectangle(anotada, (x1, y1), (x2, y2), (0, 255, 0), 2)
                texto = f"{nombre}: {confianza:.0%}"
                tam_texto, _ = cv2.getTextSize(texto, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 1)
                cv2.rectangle(anotada, (x1, y1-25), (x1+tam_texto[0], y1), (0, 255, 0), -1)
                cv2.putText(anotada, texto, (x1, y1-5), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 1)
        return anotada

    def mostrar(self, ruta_original, anotada, resultados):
        img_rgb = cv2.cvtColor(anotada, cv2.COLOR_BGR2RGB)
        fig, axes = plt.subplots(1, 2, figsize=(16, 6))
        original = cv2.imread(ruta_original)
        original_rgb = cv2.cvtColor(original, cv2.COLOR_BGR2RGB)
        axes[0].imshow(original_rgb)
        axes[0].set_title('Original', fontsize=14, fontweight='bold')
        axes[0].axis('off')
        axes[1].imshow(img_rgb)
        axes[1].set_title(f'Detectados: {len(resultados.boxes)} vehículos', fontsize=14, fontweight='bold', color='green')
        axes[1].axis('off')
        plt.tight_layout()
        plt.show()
        print(f"\n📊 Total vehículos: {len(resultados.boxes)}")
        for i, box in enumerate(resultados.boxes):
            confianza = box.conf[0].cpu().numpy()
            clase_id = int(box.cls[0].cpu().numpy())
            nombre = self.clases.get(clase_id, 'desconocido')
            print(f"   {i+1}. {nombre:10} - {confianza:.1%}")

print("✅ Detector listo")
detector = DetectorUAV()
```

Presiona **Shift + Enter** para ejecutar

### Paso 3: Usar el detector
En una nueva celda, copia el ejemplo que necesites (ver abajo)

---

## 📋 Ejemplos

### Ejemplo 1: Detectar desde URL (más fácil)

```python
url = "https://images.unsplash.com/photo-1489824904134-891ab64532f1?w=800"
anotada, resultados = detector.detectar_url(url)
detector.mostrar('/tmp/temp.jpg', anotada, resultados)
```

**Resultado:**
- Muestra la imagen original y con detecciones lado a lado
- Lista todos los vehículos detectados con confianza

### Ejemplo 2: Subir imagen desde tu PC

```python
from google.colab import files

print("Selecciona una imagen de tu PC...")
subida = files.upload()

for nombre_archivo in subida.keys():
    ruta = f'/tmp/{nombre_archivo}'
    with open(ruta, 'wb') as f:
        f.write(subida[nombre_archivo])
    
    anotada, resultados = detector.detectar_imagen(ruta)
    detector.mostrar(ruta, anotada, resultados)
```

**Pasos:**
1. Ejecuta la celda
2. Haz clic en "Seleccionar archivo"
3. Elige una imagen de tu computadora
4. Se procesará automáticamente

### Ejemplo 3: Cargar desde Google Drive

```python
from google.colab import drive

# Esto pide permiso la primera vez
drive.mount('/content/drive')

# Reemplaza la ruta con la de tu imagen
ruta = '/content/drive/My Drive/mi_imagen.jpg'

anotada, resultados = detector.detectar_imagen(ruta)
detector.mostrar(ruta, anotada, resultados)
```

**Para encontrar la ruta:**
1. Abre Google Drive
2. Haz clic derecho en la imagen
3. Copia el ID del archivo
4. Usa: `/content/drive/My Drive/carpeta/imagen.jpg`

### Ejemplo 4: Procesar múltiples imágenes

```python
urls = [
    "https://images.unsplash.com/photo-1489824904134-891ab64532f1?w=800",
    "https://images.unsplash.com/photo-1527524330007-3d82a92b8351?w=800",
    "https://images.unsplash.com/photo-1581543645260-c0761bc3ab23?w=800",
]

for i, url in enumerate(urls, 1):
    print(f"\n{'='*60}")
    print(f"Imagen {i}/{len(urls)}")
    print('='*60)
    
    try:
        anotada, resultados = detector.detectar_url(url)
        detector.mostrar('/tmp/temp.jpg', anotada, resultados)
    except Exception as e:
        print(f"❌ Error: {e}")
```

### Ejemplo 5: Cambiar modelo (velocidad vs precisión)

```python
# Opción 1: Modelo más rápido (nano)
detector = DetectorUAV(modelo='yolov8n.pt')
print("✅ Modelo Nano (más rápido)")

# Opción 2: Modelo pequeño (pequeño)
detector = DetectorUAV(modelo='yolov8s.pt')
print("✅ Modelo Small")

# Opción 3: Modelo mediano (por defecto, balance)
detector = DetectorUAV(modelo='yolov8m.pt')
print("✅ Modelo Medium")

# Opción 4: Modelo grande (más preciso)
detector = DetectorUAV(modelo='yolov8l.pt')
print("✅ Modelo Large")

# Opción 5: Modelo extra grande (más preciso)
detector = DetectorUAV(modelo='yolov8x.pt')
print("✅ Modelo Extra Large")
```

**Recomendaciones:**
- **Para rápido**: usa `yolov8n.pt` o `yolov8s.pt`
- **Para balance**: usa `yolov8m.pt` (por defecto)
- **Para precisión**: usa `yolov8l.pt` o `yolov8x.pt`

### Ejemplo 6: Ajustar umbral de confianza

```python
# Bajo umbral = más detecciones
detector.confianza = 0.3

url = "https://images.unsplash.com/photo-1489824904134-891ab64532f1?w=800"
anotada, resultados = detector.detectar_url(url)
detector.mostrar('/tmp/temp.jpg', anotada, resultados)

print(f"\nDetecciones con confianza > 0.3: {len(resultados.boxes)}")

# Alto umbral = menos pero más seguras
detector.confianza = 0.8
anotada, resultados = detector.detectar_url(url)
print(f"Detecciones con confianza > 0.8: {len(resultados.boxes)}")
```

### Ejemplo 7: Descargar resultado

```python
from google.colab import files

# Después de una detección
cv2.imwrite('/tmp/resultado_final.jpg', anotada)

# Descargar a tu PC
files.download('/tmp/resultado_final.jpg')
```

---

## 🔧 Configuración Avanzada

### Montar Google Drive al iniciar

```python
from google.colab import drive
drive.mount('/content/drive')
```

### Crear carpeta de resultados

```python
import os
os.makedirs('/content/drive/My Drive/Detecciones', exist_ok=True)

# Guardar resultado
cv2.imwrite('/content/drive/My Drive/Detecciones/resultado.jpg', anotada)
```

### Ver información del modelo

```python
print(detector.modelo.info())
print(f"Dispositivo: {detector.modelo.device}")
```

### Cambiar clase de vehículos a detectar

```python
# YOLOv8 detecta muchas clases, aquí filtramos solo vehículos
# Puedes cambiar según necesites
detector.clases = {
    2: 'car',           # Autos
    3: 'motorcycle',    # Motos
    5: 'bus',          # Buses
    7: 'truck',        # Camiones
    # Puedes agregar más: 1: 'bicycle', etc.
}
```

---

## 🚀 Casos de Uso Comunes

### Usar un dataset de Google Drive

```python
from google.colab import drive
drive.mount('/content/drive')

# Procesar todas las imágenes de una carpeta
from pathlib import Path
import os

carpeta = '/content/drive/My Drive/mis_imagenes_uav'
resultados_folder = '/content/drive/My Drive/resultados_deteccion'
os.makedirs(resultados_folder, exist_ok=True)

for imagen_path in Path(carpeta).glob('*.jpg'):
    print(f"\nProcesando: {imagen_path.name}")
    
    try:
        anotada, resultados = detector.detectar_imagen(str(imagen_path))
        
        # Guardar resultado
        ruta_salida = f"{resultados_folder}/detected_{imagen_path.name}"
        cv2.imwrite(ruta_salida, anotada)
        
        print(f"✅ {len(resultados.boxes)} vehículos detectados")
    except Exception as e:
        print(f"❌ Error: {e}")
```

### Procesar video

```python
from google.colab import files

print("Selecciona un video...")
subida = files.upload()

for nombre_video in subida.keys():
    ruta_video = f'/tmp/{nombre_video}'
    with open(ruta_video, 'wb') as f:
        f.write(subida[nombre_video])
    
    # Procesar video
    cap = cv2.VideoCapture(ruta_video)
    fps = int(cap.get(cv2.CAP_PROP_FPS))
    ancho = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    alto = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    
    ruta_salida = '/tmp/video_detectado.mp4'
    fourcc = cv2.VideoWriter_fourcc(*'mp4v')
    out = cv2.VideoWriter(ruta_salida, fourcc, fps, (ancho, alto))
    
    frame_count = 0
    vehículos_totales = 0
    
    while True:
        ret, frame = cap.read()
        if not ret:
            break
        
        resultados = detector.modelo(frame)
        anotada = detector._anotar(frame, resultados[0])
        out.write(anotada)
        
        vehículos_totales += len(resultados[0].boxes)
        frame_count += 1
        
        if frame_count % 30 == 0:
            print(f"Frames procesados: {frame_count}")
    
    cap.release()
    out.release()
    
    print(f"\n✅ Video procesado")
    print(f"   Frames: {frame_count}")
    print(f"   Vehículos detectados: {vehículos_totales}")
    print(f"   Promedio: {vehículos_totales/frame_count:.2f} por frame")
    
    # Descargar
    files.download(ruta_salida)
```

---

## ⚠️ Solución de Problemas

### "CUDA out of memory"
**Problema:** Modelo muy grande para la GPU
**Solución:**
```python
detector = DetectorUAV(modelo='yolov8s.pt')  # Usar modelo más pequeño
```

### "Module not found: ultralytics"
**Problema:** Dependencias no instaladas
**Solución:**
```python
import subprocess
import sys
subprocess.check_call([sys.executable, '-m', 'pip', 'install', 'ultralytics'])
```

### Imagen no se muestra
**Problema:** Ruta incorrecta
**Solución:** Verificar que la ruta sea correcta
```python
import os
print(os.path.exists('/ruta/imagen.jpg'))  # Debe ser True
```

### El notebook está lento
**Problema:** Sesión abrumada
**Solución:**
- Ejecuta `Entorno de ejecución > Reiniciar ejecución`
- Usa modelo más pequeño
- Reduce tamaño de imagen

---

## 📊 Información de Modelos

| Modelo | Parámetros | Memoria | Velocidad GPU | Velocidad CPU |
|--------|-----------|---------|---------------|---------------|
| YOLOv8n | 3.2M | 6.3 MB | 0.6 ms | 35 ms |
| YOLOv8s | 11.2M | 22.5 MB | 0.8 ms | 75 ms |
| YOLOv8m | 25.9M | 49.7 MB | 1.2 ms | 150 ms |
| YOLOv8l | 43.7M | 83.7 MB | 1.6 ms | 250 ms |
| YOLOv8x | 68.2M | 130.6 MB | 2.0 ms | 400 ms |

---

## 🎓 Recursos

- [Documentación YOLOv8](https://docs.ultralytics.com/)
- [Google Colab](https://colab.research.google.com/)
- [OpenCV](https://opencv.org/)

---

## 💡 Tips Finales

✅ **Siempre guardar en Drive** para no perder datos
✅ **Usar modelo Medium por defecto** para balance
✅ **Crear carpetas específicas** para organizar resultados
✅ **Documentar el umbral de confianza** usado
✅ **Hacer backup** en Drive de resultados importantes

¡Listo para usar! 🚀
