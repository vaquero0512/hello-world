"""
Script para ejecutar detección de vehículos en UAV en Google Colab
Instala dependencias, descarga modelos, y prueba detección en imágenes
"""

# ============================================================================
# PASO 1: Instalar dependencias
# ============================================================================
print("="*70)
print("PASO 1: Instalando dependencias...")
print("="*70)

import subprocess
import sys

packages = [
    'ultralytics',
    'opencv-python',
    'matplotlib',
    'numpy',
    'pillow',
]

for package in packages:
    print(f"\n📦 Instalando {package}...")
    subprocess.check_call([sys.executable, '-m', 'pip', 'install', '-q', package])

print("\n✅ Dependencias instaladas correctamente\n")

# ============================================================================
# PASO 2: Montar Google Drive (opcional pero recomendado)
# ============================================================================
print("="*70)
print("PASO 2: Montando Google Drive (opcional)")
print("="*70)

try:
    from google.colab import drive
    drive.mount('/content/drive')
    print("✅ Google Drive montado en /content/drive")
except:
    print("⚠️  No estás en Google Colab o Google Drive no está disponible")
    print("   (Continuaremos sin montaje de Drive)")

# ============================================================================
# PASO 3: Importar librerías y crear detector
# ============================================================================
print("\n" + "="*70)
print("PASO 3: Configurando detector YOLOv8")
print("="*70)

import cv2
import numpy as np
from ultralytics import YOLO
from pathlib import Path
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from PIL import Image
import os

# Crear directorio para resultados
os.makedirs('/tmp/uav_results', exist_ok=True)

class UAVVehicleDetectorColab:
    """Detector de vehículos optimizado para Colab"""

    def __init__(self, model_name='yolov8m.pt', confidence_threshold=0.5):
        """Inicializa el detector"""
        print(f"📥 Descargando modelo {model_name}...")
        self.model = YOLO(model_name)
        self.confidence_threshold = confidence_threshold
        self.vehicle_classes = {
            2: 'car',
            3: 'motorcycle',
            5: 'bus',
            7: 'truck'
        }
        print(f"✅ Modelo {model_name} cargado\n")

    def detect_in_image(self, image_path):
        """Detecta vehículos en una imagen"""
        image = cv2.imread(image_path)
        if image is None:
            raise ValueError(f"No se pudo cargar: {image_path}")

        results = self.model(image, conf=self.confidence_threshold)
        annotated_image = self._annotate_detections(image, results[0])

        return annotated_image, results[0]

    def detect_from_url(self, url):
        """Detecta vehículos en una imagen desde URL"""
        import urllib.request

        temp_path = '/tmp/temp_image.jpg'
        urllib.request.urlretrieve(url, temp_path)

        return self.detect_in_image(temp_path)

    def _annotate_detections(self, image, results):
        """Anota las detecciones en la imagen"""
        annotated = image.copy()
        boxes = results.boxes

        for box in boxes:
            x1, y1, x2, y2 = box.xyxy[0].cpu().numpy().astype(int)
            confidence = box.conf[0].cpu().numpy()
            class_id = int(box.cls[0].cpu().numpy())

            if class_id in self.vehicle_classes:
                class_name = self.vehicle_classes[class_id]

                # Bounding box
                cv2.rectangle(annotated, (x1, y1), (x2, y2), (0, 255, 0), 2)

                # Etiqueta
                label = f"{class_name}: {confidence:.2f}"
                label_size, _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 1)
                cv2.rectangle(annotated, (x1, y1 - 25), (x1 + label_size[0], y1), (0, 255, 0), -1)
                cv2.putText(annotated, label, (x1, y1 - 5), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 1)

        return annotated

    def show_results(self, image_path, annotated_image, results):
        """Muestra resultados en Colab"""
        # Convertir BGR a RGB
        image_rgb = cv2.cvtColor(annotated_image, cv2.COLOR_BGR2RGB)

        # Crear figura
        fig, axes = plt.subplots(1, 2, figsize=(16, 6))

        # Imagen original sin anotaciones
        original = cv2.imread(image_path)
        original_rgb = cv2.cvtColor(original, cv2.COLOR_BGR2RGB)
        axes[0].imshow(original_rgb)
        axes[0].set_title('Imagen Original', fontsize=14, fontweight='bold')
        axes[0].axis('off')

        # Imagen con detecciones
        axes[1].imshow(image_rgb)
        axes[1].set_title(f'Detecciones: {len(results.boxes)} vehículos', fontsize=14, fontweight='bold')
        axes[1].axis('off')

        plt.tight_layout()
        plt.show()

        # Imprimir estadísticas
        print(f"\n📊 Resultados:")
        print(f"   Vehículos detectados: {len(results.boxes)}")
        print(f"\n   Detalle:")
        for i, box in enumerate(results.boxes):
            confidence = box.conf[0].cpu().numpy()
            class_id = int(box.cls[0].cpu().numpy())
            class_name = self.vehicle_classes.get(class_id, 'unknown')
            print(f"   {i+1}. {class_name:12} - Confianza: {confidence:.2%}")


# ============================================================================
# PASO 4: Crear detector
# ============================================================================
print("Inicializando detector...")
detector = UAVVehicleDetectorColab(model_name='yolov8m.pt', confidence_threshold=0.5)
print("✅ Detector listo\n")

# ============================================================================
# PASO 5: Pruebas
# ============================================================================
print("="*70)
print("PASO 5: Ejecutando pruebas")
print("="*70)

# PRUEBA 1: Descargar imagen de ejemplo de UAV
print("\n📥 Descargando imagen de ejemplo...")

# Usar imagen de prueba desde una URL pública
test_image_url = "https://upload.wikimedia.org/wikipedia/commons/thumb/3/3a/Cat03.jpg/1200px-Cat03.jpg"

try:
    import urllib.request
    example_image_path = '/tmp/test_uav_image.jpg'
    urllib.request.urlretrieve(test_image_url, example_image_path)
    print("✅ Imagen descargada\n")

    # PRUEBA 2: Detección en imagen
    print("🔍 Ejecutando detección...")
    annotated, results = detector.detect_in_image(example_image_path)

    # Mostrar resultados
    detector.show_results(example_image_path, annotated, results)

    # Guardar resultado
    result_path = '/tmp/uav_results/detected_image.jpg'
    cv2.imwrite(result_path, annotated)
    print(f"\n✅ Resultado guardado en: {result_path}")

except Exception as e:
    print(f"❌ Error: {e}")

# ============================================================================
# PASO 6: Funciones para uso en Colab
# ============================================================================
print("\n" + "="*70)
print("PASO 6: Funciones disponibles para usar")
print("="*70)

print("""
Puedes usar las siguientes funciones:

1️⃣  Detectar en imagen desde URL:
    annotated, results = detector.detect_from_url('https://...')
    detector.show_results(image_path, annotated, results)

2️⃣  Detectar en imagen local:
    annotated, results = detector.detect_in_image('/path/to/image.jpg')
    detector.show_results(path, annotated, results)

3️⃣  Cambiar umbral de confianza:
    detector.confidence_threshold = 0.7

4️⃣  Usar modelo más pequeño (más rápido):
    detector = UAVVehicleDetectorColab('yolov8s.pt')

5️⃣  Cargar desde Google Drive:
    image_path = '/content/drive/My Drive/tu_imagen.jpg'
    annotated, results = detector.detect_in_image(image_path)

""")

print("="*70)
print("✅ Sistema listo para usar")
print("="*70)
