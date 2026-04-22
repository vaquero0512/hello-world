# 🚁 Detección de Vehículos en UAV - Notebook Google Colab

## Instrucciones para ejecutar en Google Colab

### Opción 1: Ejecutar el Script de Configuración

1. Abre [Google Colab](https://colab.research.google.com/)
2. Crea una nueva celda y copia el siguiente código:

```python
# PASO 1: Instalar dependencias
!pip install -q ultralytics opencv-python matplotlib pillow numpy

# PASO 2: Crear clase detectora
import cv2
import numpy as np
from ultralytics import YOLO
import matplotlib.pyplot as plt
from pathlib import Path
import urllib.request
import os

os.makedirs('/tmp/uav_results', exist_ok=True)

class UAVVehicleDetectorColab:
    def __init__(self, model_name='yolov8m.pt', confidence_threshold=0.5):
        print(f"📥 Descargando modelo {model_name}...")
        self.model = YOLO(model_name)
        self.confidence_threshold = confidence_threshold
        self.vehicle_classes = {
            2: 'car',
            3: 'motorcycle',
            5: 'bus',
            7: 'truck'
        }
        print(f"✅ Modelo cargado")

    def detect_in_image(self, image_path):
        image = cv2.imread(image_path)
        if image is None:
            raise ValueError(f"No se pudo cargar: {image_path}")
        results = self.model(image, conf=self.confidence_threshold)
        annotated = self._annotate_detections(image, results[0])
        return annotated, results[0]

    def detect_from_url(self, url):
        temp_path = '/tmp/temp_image.jpg'
        urllib.request.urlretrieve(url, temp_path)
        return self.detect_in_image(temp_path)

    def _annotate_detections(self, image, results):
        annotated = image.copy()
        boxes = results.boxes
        for box in boxes:
            x1, y1, x2, y2 = box.xyxy[0].cpu().numpy().astype(int)
            confidence = box.conf[0].cpu().numpy()
            class_id = int(box.cls[0].cpu().numpy())
            if class_id in self.vehicle_classes:
                class_name = self.vehicle_classes[class_id]
                cv2.rectangle(annotated, (x1, y1), (x2, y2), (0, 255, 0), 2)
                label = f"{class_name}: {confidence:.2f}"
                label_size, _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 1)
                cv2.rectangle(annotated, (x1, y1 - 25), (x1 + label_size[0], y1), (0, 255, 0), -1)
                cv2.putText(annotated, label, (x1, y1 - 5), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 1)
        return annotated

    def show_results(self, image_path, annotated_image, results):
        image_rgb = cv2.cvtColor(annotated_image, cv2.COLOR_BGR2RGB)
        fig, axes = plt.subplots(1, 2, figsize=(16, 6))
        
        original = cv2.imread(image_path)
        original_rgb = cv2.cvtColor(original, cv2.COLOR_BGR2RGB)
        axes[0].imshow(original_rgb)
        axes[0].set_title('Imagen Original', fontsize=14, fontweight='bold')
        axes[0].axis('off')
        
        axes[1].imshow(image_rgb)
        axes[1].set_title(f'Detecciones: {len(results.boxes)} vehículos', fontsize=14, fontweight='bold')
        axes[1].axis('off')
        
        plt.tight_layout()
        plt.show()
        
        print(f"\n📊 Resultados:")
        print(f"   Total vehículos: {len(results.boxes)}")
        for i, box in enumerate(results.boxes):
            confidence = box.conf[0].cpu().numpy()
            class_id = int(box.cls[0].cpu().numpy())
            class_name = self.vehicle_classes.get(class_id, 'unknown')
            print(f"   {i+1}. {class_name:12} - {confidence:.2%}")

# PASO 3: Crear detector
print("Inicializando detector...")
detector = UAVVehicleDetectorColab(model_name='yolov8m.pt', confidence_threshold=0.5)
print("✅ Detector listo\n")
```

---

### Opción 2: Ejemplos de Uso

#### Ejemplo 1: Detectar en imagen desde URL

```python
# URL de una imagen de ejemplo (con autos)
image_url = "https://images.unsplash.com/photo-1489824904134-891ab64532f1?w=800"

print("Descargando imagen...")
annotated, results = detector.detect_from_url(image_url)

print(f"Vehículos detectados: {len(results.boxes)}")
detector.show_results('/tmp/temp_image.jpg', annotated, results)
```

#### Ejemplo 2: Cargar desde Google Drive

```python
from google.colab import drive
drive.mount('/content/drive')

# Reemplaza con la ruta de tu imagen en Google Drive
image_path = '/content/drive/My Drive/mi_imagen_uav.jpg'

annotated, results = detector.detect_in_image(image_path)
detector.show_results(image_path, annotated, results)
```

#### Ejemplo 3: Subir imagen desde tu computadora

```python
from google.colab import files

print("Selecciona una imagen...")
uploaded = files.upload()

for filename in uploaded.keys():
    print(f"\nProcesando: {filename}")
    # Guardar temporalmente
    with open(f'/tmp/{filename}', 'wb') as f:
        f.write(uploaded[filename])
    
    # Detectar
    annotated, results = detector.detect_in_image(f'/tmp/{filename}')
    detector.show_results(f'/tmp/{filename}', annotated, results)
```

#### Ejemplo 4: Cambiar modelo y umbral

```python
# Usar modelo más pequeño (más rápido)
detector = UAVVehicleDetectorColab(model_name='yolov8s.pt', confidence_threshold=0.7)

# Probar
image_url = "https://images.unsplash.com/photo-1489824904134-891ab64532f1?w=800"
annotated, results = detector.detect_from_url(image_url)
detector.show_results('/tmp/temp_image.jpg', annotated, results)
```

#### Ejemplo 5: Procesar múltiples imágenes

```python
# URLs de ejemplo
urls = [
    "https://images.unsplash.com/photo-1489824904134-891ab64532f1?w=800",
    "https://images.unsplash.com/photo-1527524330007-3d82a92b8351?w=800",
]

for i, url in enumerate(urls, 1):
    print(f"\n{'='*60}")
    print(f"Imagen {i}/{len(urls)}")
    print('='*60)
    
    try:
        annotated, results = detector.detect_from_url(url)
        detector.show_results('/tmp/temp_image.jpg', annotated, results)
    except Exception as e:
        print(f"Error: {e}")
```

#### Ejemplo 6: Descargar resultado

```python
# Después de una detección
from google.colab import files

# Guardar la imagen con detecciones
cv2.imwrite('/tmp/resultado_final.jpg', annotated)

# Descargar
files.download('/tmp/resultado_final.jpg')
```

---

### Opciones de Modelos

| Modelo | Velocidad | Precisión | Uso Recomendado |
|--------|-----------|-----------|-----------------|
| `yolov8n.pt` | ⚡⚡⚡ | ⭐⭐ | Tiempo real, edge |
| `yolov8s.pt` | ⚡⚡ | ⭐⭐⭐ | Balance óptimo |
| `yolov8m.pt` | ⚡ | ⭐⭐⭐⭐ | **Recomendado** |
| `yolov8l.pt` | 🐢 | ⭐⭐⭐⭐⭐ | Máxima precisión |

```python
# Cambiar modelo
detector = UAVVehicleDetectorColab(model_name='yolov8s.pt')  # Más rápido
detector = UAVVehicleDetectorColab(model_name='yolov8l.pt')  # Más preciso
```

---

### Ajustar Umbral de Confianza

```python
# Umbral bajo = más detecciones (incluyendo falsos positivos)
detector.confidence_threshold = 0.3

# Umbral alto = menos detecciones (solo las seguras)
detector.confidence_threshold = 0.8
```

---

### Procesar Video en Colab

```python
from IPython.display import HTML
from base64 import b64encode

def show_video(video_path):
    mp4 = open(video_path, 'rb').read()
    data_url = "data:video/mp4;base64," + b64encode(mp4).decode()
    return HTML(f'<video width=800 controls><source src="{data_url}" type="video/mp4"></video>')

# Si tienes un video
video_path = '/content/drive/My Drive/video_uav.mp4'

# Procesar
print("Procesando video...")
cap = cv2.VideoCapture(video_path)
fps = int(cap.get(cv2.CAP_PROP_FPS))
width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

out = cv2.VideoWriter('/tmp/video_detected.mp4', 
                       cv2.VideoWriter_fourcc(*'mp4v'), 
                       fps, (width, height))

frame_count = 0
while True:
    ret, frame = cap.read()
    if not ret:
        break
    
    results = detector.model(frame)
    annotated = detector._annotate_detections(frame, results[0])
    out.write(annotated)
    
    frame_count += 1
    if frame_count % 30 == 0:
        print(f"Frames: {frame_count}")

cap.release()
out.release()

# Mostrar
show_video('/tmp/video_detected.mp4')
```

---

## 🎯 Tips Útiles

1. **Acelerar**: Usa modelo `yolov8s.pt` o `yolov8n.pt`
2. **Más precisión**: Usa modelo `yolov8l.pt` o `yolov8x.pt`
3. **GPU**: Colab usa GPU automáticamente
4. **Sin internet**: Descarga imágenes primero
5. **Guardar resultados**: En `/tmp/` o Google Drive

## ⚠️ Limitaciones en Colab

- Sesión expira después de 12 horas de inactividad
- RAM limitada (~12-15 GB)
- GPU compartida (puede ser lenta en horas pico)
- Guardar siempre en Drive para no perder datos

## 📚 Más Información

- [Documentación YOLOv8](https://docs.ultralytics.com/)
- [Google Colab](https://colab.research.google.com/)
- [OpenCV](https://opencv.org/)
