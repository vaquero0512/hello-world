# Detección de Vehículos en Imágenes UAV con YOLOv8 y OpenCV

Sistema completo de detección de vehículos (autos, motos, autobuses, camiones) en imágenes y videos capturados por drones/UAV utilizando YOLOv8 y OpenCV.

## 🎯 Características

- **Detección en tiempo real** de vehículos en imágenes y videos UAV
- **YOLOv8** con arquitectura de activación **ReLU** para mejor rendimiento
- Soporte para múltiples formatos de imagen y video
- Procesamiento en **GPU** (CUDA) o **CPU**
- Entrenamiento personalizado con datasets propios
- Exportación a múltiples formatos (ONNX, TensorFlow, TorchScript)
- Estadísticas detalladas por imagen/video

## 📋 Requisitos

### Dependencias del Sistema
- Python 3.8+
- CUDA 11.8+ (opcional, para GPU)
- OpenCV 4.8+

### Dependencias Python
```bash
pip install -r requirements.txt
```

## 🚀 Uso Rápido

### 1. Detección en Imagen Individual

```python
from uav_vehicle_detector import UAVVehicleDetector

# Crear detector
detector = UAVVehicleDetector(model_name='yolov8m.pt', confidence_threshold=0.5)

# Detectar vehículos
annotated_image, results = detector.detect_in_image('uav_image.jpg')

# Guardar resultado
import cv2
cv2.imwrite('detected_vehicles.jpg', annotated_image)
```

### 2. Detección en Video

```python
detector = UAVVehicleDetector()

# Procesar video
frames, total_detections = detector.detect_in_video(
    'uav_video.mp4',
    output_path='detected_video.mp4'
)

print(f"Total vehículos detectados: {total_detections}")
```

### 3. Procesar Directorio de Imágenes

```python
# Detectar en todas las imágenes
stats = detector.detect_in_directory(
    directory_path='uav_images/',
    output_directory='results/'
)

print(f"Imágenes procesadas: {stats['total_images']}")
print(f"Total vehículos: {stats['total_vehicles']}")
print(f"Promedio: {stats['avg_vehicles_per_image']:.2f} vehículos/imagen")
```

## 🏗️ Arquitectura YOLOv8 con ReLU

### Activación ReLU en YOLOv8

YOLOv8 utiliza **ReLU (Rectified Linear Unit)** como función de activación principal:

```
ReLU(x) = max(0, x)
```

#### Ventajas del ReLU:
1. **Cálculo eficiente** - O(1) operaciones simples
2. **Gradientes no saturantes** - Evita problema de vanishing gradients
3. **Mejor convergencia** - Entrenamiento más rápido
4. **Esparsidad natural** - Las neuronas muertas crean features escasas

### Capas de YOLOv8:

```
Entrada (RGB) 
    ↓
Stem (Conv + ReLU)
    ↓
Backbone (CSPDarknet)
    │ └─ Conv Block + ReLU
    │ └─ C2f Block (ReLU activations)
    │ └─ SPPF
    ↓
Neck (Feature Pyramid Network)
    │ └─ Concat + Conv + ReLU
    │ └─ Upsample + ReLU
    ↓
Head (Detection)
    │ └─ Conv + ReLU
    │ └─ Bbox regression + Class prediction
    ↓
Salida (Detecciones)
```

### Parámetros de ReLU en Configuración:

En `config.yaml`:
```yaml
# ReLU se usa por defecto en YOLOv8
# La activación ocurre automáticamente en cada capa convolucional
# No requiere configuración explícita
```

## 🎓 Entrenar Modelo Personalizado

### Preparar Dataset en Formato COCO

Estructura esperada:
```
dataset/
├── images/
│   ├── train/
│   │   ├── img1.jpg
│   │   └── img2.jpg
│   ├── val/
│   └── test/
├── labels/
│   ├── train/
│   │   ├── img1.txt
│   │   └── img2.txt
│   ├── val/
│   └── test/
└── data.yaml
```

### Archivo data.yaml:

```yaml
path: /path/to/dataset
train: images/train
val: images/val
test: images/test

nc: 4  # Número de clases
names: ['car', 'motorcycle', 'bus', 'truck']
```

### Entrenar Modelo:

```bash
python train_custom_model.py \
    --config config.yaml \
    --dataset data.yaml \
    --epochs 100 \
    --batch-size 16
```

Desde Python:
```python
from train_custom_model import UAVVehicleModelTrainer

trainer = UAVVehicleModelTrainer(config_path='config.yaml')
trainer.load_model()

results = trainer.train_custom_model(
    dataset_path='data.yaml',
    epochs=100
)
```

## 📊 Modelos Disponibles

| Modelo | Parámetros | Tamaño | Velocidad (GPU) | Velocidad (CPU) |
|--------|-----------|--------|-----------------|-----------------|
| YOLOv8n (nano) | 3.2M | 6.3 MB | 0.6 ms | 35 ms |
| YOLOv8s (small) | 11.2M | 22.5 MB | 0.8 ms | 75 ms |
| YOLOv8m (medium) | 25.9M | 49.7 MB | 1.2 ms | 150 ms |
| YOLOv8l (large) | 43.7M | 83.7 MB | 1.6 ms | 250 ms |
| YOLOv8x (xlarge) | 68.2M | 130.6 MB | 2.0 ms | 400 ms |

### Recomendaciones por caso de uso:

- **Tiempo real en edge**: YOLOv8n, YOLOv8s
- **Balance velocidad/precisión**: YOLOv8m (recomendado)
- **Máxima precisión**: YOLOv8l, YOLOv8x

## 🔧 Configuración Avanzada

### Ajustar Umbral de Confianza

```python
detector = UAVVehicleDetector(
    model_name='yolov8m.pt',
    confidence_threshold=0.6  # Mayor = más restrictivo
)
```

### Procesamiento en CPU

```python
from ultralytics import YOLO
import torch

# Forzar CPU
torch.cuda.is_available = lambda: False
model = YOLO('yolov8m.pt')
results = model('image.jpg', device='cpu')
```

### Parámetros de Aumento de Datos

En `config.yaml`:
```yaml
augmentation:
  hsv_h: 0.015      # Variación de matiz
  hsv_s: 0.7        # Variación de saturación
  hsv_v: 0.4        # Variación de valor
  degrees: 10.0     # Rotación
  translate: 0.1    # Traslación
  scale: 0.5        # Escala
  flipud: 0.5       # Volteo vertical
  fliplr: 0.5       # Volteo horizontal
```

## 📈 Monitoreo del Entrenamiento

Después del entrenamiento, se generan:
- `results.csv` - Métricas por época
- `confusion_matrix.png` - Matriz de confusión
- `F1_curve.png` - Curva F1
- `precision_curve.png` - Curva de precisión
- `recall_curve.png` - Curva de recall
- Pesos del mejor modelo: `best.pt`

## 🚀 Exportación de Modelos

```python
trainer = UAVVehicleModelTrainer()
trainer.load_model('runs/detect/train/weights/best.pt')

# Exportar a ONNX
trainer.export_model(format='onnx')

# Exportar a TensorFlow
trainer.export_model(format='tensorflow')

# Exportar a TorchScript
trainer.export_model(format='torchscript')
```

## 🐛 Troubleshooting

### Error: No CUDA devices found
```python
import torch
print(torch.cuda.is_available())
# Si es False, usar CPU:
results = model('image.jpg', device='cpu')
```

### Memoria insuficiente en GPU
Reducir tamaño de batch en `config.yaml`:
```yaml
training:
  batch_size: 8  # Reducir de 16 a 8
```

### Modelo muy lento
Usar modelo más pequeño:
```python
detector = UAVVehicleDetector(model_name='yolov8s.pt')
```

## 📚 Referencias

- [YOLOv8 Documentation](https://docs.ultralytics.com/)
- [YOLO: Real-Time Object Detection](https://arxiv.org/abs/1612.08242)
- [ReLU Activation Paper](https://arxiv.org/abs/1803.08375)
- [OpenCV Documentation](https://docs.opencv.org/)

## 📝 Licencia

Este código utiliza:
- YOLOv8: AGPL-3.0
- OpenCV: Apache 2.0
