"""
DETECTOR DE VEHÍCULOS UAV PARA GOOGLE COLAB
Copia y pega este código en Google Colab para usar
"""

# ============================================================================
# INSTALACIÓN DE DEPENDENCIAS
# ============================================================================
import subprocess
import sys

print("📦 Instalando dependencias (esto tarda ~1-2 minutos)...")
subprocess.check_call([sys.executable, '-m', 'pip', 'install', '-q', 'ultralytics'])
print("✅ Dependencias instaladas\n")

# ============================================================================
# IMPORTAR LIBRERÍAS
# ============================================================================
import cv2
import numpy as np
from ultralytics import YOLO
import matplotlib.pyplot as plt
import urllib.request
import os

os.makedirs('/tmp/uav_results', exist_ok=True)

# ============================================================================
# CLASE DETECTORA
# ============================================================================
class DetectorUAV:
    """Detecta vehículos en imágenes UAV"""

    def __init__(self, modelo='yolov8m.pt', confianza=0.5):
        print(f"📥 Cargando modelo {modelo}...")
        self.modelo = YOLO(modelo)
        self.confianza = confianza
        self.clases = {2: 'auto', 3: 'moto', 5: 'bus', 7: 'camión'}
        print("✅ Modelo listo\n")

    def detectar_imagen(self, ruta):
        """Detecta en imagen local"""
        img = cv2.imread(ruta)
        if img is None:
            raise ValueError(f"No se pudo cargar: {ruta}")

        resultados = self.modelo(img, conf=self.confianza)
        anotada = self._anotar(img, resultados[0])
        return anotada, resultados[0]

    def detectar_url(self, url):
        """Detecta en imagen desde URL"""
        print(f"📥 Descargando imagen...")
        ruta_temp = '/tmp/imagen_temp.jpg'
        urllib.request.urlretrieve(url, ruta_temp)
        return self.detectar_imagen(ruta_temp)

    def _anotar(self, img, resultados):
        """Dibuja bounding boxes y etiquetas"""
        anotada = img.copy()

        for box in resultados.boxes:
            x1, y1, x2, y2 = box.xyxy[0].cpu().numpy().astype(int)
            confianza = box.conf[0].cpu().numpy()
            clase_id = int(box.cls[0].cpu().numpy())

            if clase_id in self.clases:
                nombre_clase = self.clases[clase_id]

                # Dibuja rectángulo
                cv2.rectangle(anotada, (x1, y1), (x2, y2), (0, 255, 0), 2)

                # Etiqueta
                texto = f"{nombre_clase}: {confianza:.0%}"
                tam_texto, _ = cv2.getTextSize(texto, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 1)
                cv2.rectangle(anotada, (x1, y1-25), (x1+tam_texto[0], y1), (0, 255, 0), -1)
                cv2.putText(anotada, texto, (x1, y1-5), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 1)

        return anotada

    def mostrar(self, ruta_original, anotada, resultados):
        """Muestra resultados en Colab"""
        img_rgb = cv2.cvtColor(anotada, cv2.COLOR_BGR2RGB)

        fig, axes = plt.subplots(1, 2, figsize=(16, 6))

        original = cv2.imread(ruta_original)
        original_rgb = cv2.cvtColor(original, cv2.COLOR_BGR2RGB)
        axes[0].imshow(original_rgb)
        axes[0].set_title('Original', fontsize=14, fontweight='bold')
        axes[0].axis('off')

        axes[1].imshow(img_rgb)
        axes[1].set_title(f'Detectados: {len(resultados.boxes)} vehículos',
                         fontsize=14, fontweight='bold', color='green')
        axes[1].axis('off')

        plt.tight_layout()
        plt.show()

        # Estadísticas
        print(f"\n📊 RESULTADOS:")
        print(f"   Total vehículos: {len(resultados.boxes)}\n")

        for i, box in enumerate(resultados.boxes):
            confianza = box.conf[0].cpu().numpy()
            clase_id = int(box.cls[0].cpu().numpy())
            nombre = self.clases.get(clase_id, 'desconocido')
            print(f"   {i+1}. {nombre:10} - Confianza: {confianza:.1%}")

# ============================================================================
# CREAR DETECTOR
# ============================================================================
print("🚀 Inicializando detector...")
detector = DetectorUAV(modelo='yolov8m.pt', confianza=0.5)

# ============================================================================
# EJEMPLOS DE USO
# ============================================================================
print("\n" + "="*70)
print("EJEMPLOS DE USO")
print("="*70)

# OPCIÓN 1: Detectar en imagen desde URL
print("\n1️⃣  DETECTAR EN IMAGEN DESDE URL\n")

urls_ejemplo = [
    "https://images.unsplash.com/photo-1489824904134-891ab64532f1?w=800",
    "https://images.unsplash.com/photo-1527524330007-3d82a92b8351?w=800",
]

for url in urls_ejemplo[:1]:  # Usar la primera URL
    try:
        print(f"URL: {url[:50]}...")
        anotada, resultados = detector.detectar_url(url)
        detector.mostrar('/tmp/imagen_temp.jpg', anotada, resultados)

        # Guardar resultado
        cv2.imwrite('/tmp/uav_results/resultado.jpg', anotada)
        print("\n✅ Resultado guardado")
        break
    except Exception as e:
        print(f"❌ Error: {e}")

# ============================================================================
# OTROS EJEMPLOS (DESCOMENTA PARA USAR)
# ============================================================================

print("\n" + "="*70)
print("CÓDIGO PARA COPIAR Y USAR")
print("="*70)

print("""
2️⃣  SUBIR IMAGEN DESDE TU PC:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

from google.colab import files

print("Selecciona una imagen...")
subida = files.upload()

for nombre_archivo in subida.keys():
    with open(f'/tmp/{nombre_archivo}', 'wb') as f:
        f.write(subida[nombre_archivo])

    anotada, resultados = detector.detectar_imagen(f'/tmp/{nombre_archivo}')
    detector.mostrar(f'/tmp/{nombre_archivo}', anotada, resultados)


3️⃣  CARGAR DESDE GOOGLE DRIVE:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

from google.colab import drive
drive.mount('/content/drive')

# Reemplaza con tu ruta
ruta = '/content/drive/My Drive/mi_imagen.jpg'
anotada, resultados = detector.detectar_imagen(ruta)
detector.mostrar(ruta, anotada, resultados)


4️⃣  USAR MODELO DIFERENTE (MÁS RÁPIDO):
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

detector = DetectorUAV(modelo='yolov8s.pt')  # Más rápido
detector = DetectorUAV(modelo='yolov8l.pt')  # Más preciso


5️⃣  CAMBIAR UMBRAL DE CONFIANZA:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

detector.confianza = 0.7  # Menos detecciones (más seguro)
detector.confianza = 0.3  # Más detecciones (menos seguro)


6️⃣  DESCARGAR RESULTADO:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

from google.colab import files
files.download('/tmp/uav_results/resultado.jpg')


7️⃣  PROCESAR MÚLTIPLES IMÁGENES:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

urls = [
    "https://images.unsplash.com/photo-1489824904134-891ab64532f1?w=800",
    "https://images.unsplash.com/photo-1527524330007-3d82a92b8351?w=800",
    "https://images.unsplash.com/photo-1581543645260-c0761bc3ab23?w=800",
]

for i, url in enumerate(urls, 1):
    print(f"\\n{'='*60}")
    print(f"Imagen {i}/{len(urls)}")
    print('='*60)

    try:
        anotada, resultados = detector.detectar_url(url)
        detector.mostrar('/tmp/imagen_temp.jpg', anotada, resultados)
    except Exception as e:
        print(f"Error: {e}")
""")

print("\n" + "="*70)
print("✅ LISTO PARA USAR")
print("="*70)
