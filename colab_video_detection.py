"""
Detector de Vehículos en VIDEO para Google Colab
Procesa videos completos y detecta vehículos en cada frame
"""

import subprocess
import sys

print("📦 Instalando dependencias...")
subprocess.check_call([sys.executable, '-m', 'pip', 'install', '-q', 'ultralytics'])

import cv2
import numpy as np
from ultralytics import YOLO
import matplotlib.pyplot as plt
from pathlib import Path
import urllib.request
from IPython.display import HTML
from base64 import b64encode

class DetectorVideoUAV:
    """Detecta vehículos en video"""

    def __init__(self, modelo='yolov8m.pt', confianza=0.5):
        print(f"📥 Cargando modelo {modelo}...")
        self.modelo = YOLO(modelo)
        self.confianza = confianza
        self.clases = {2: 'auto', 3: 'moto', 5: 'bus', 7: 'camión'}
        print("✅ Modelo cargado\n")

    def procesar_video(self, ruta_video, ruta_salida=None, mostrar_cada_n_frames=30):
        """
        Procesa un video y detecta vehículos en cada frame

        Args:
            ruta_video: Ruta al video de entrada
            ruta_salida: Ruta para guardar video procesado
            mostrar_cada_n_frames: Mostrar progreso cada N frames
        """
        print(f"📹 Procesando video: {Path(ruta_video).name}")

        # Abrir video
        cap = cv2.VideoCapture(ruta_video)

        if not cap.isOpened():
            raise ValueError(f"No se pudo abrir el video: {ruta_video}")

        # Obtener propiedades
        fps = int(cap.get(cv2.CAP_PROP_FPS))
        ancho = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        alto = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

        print(f"   FPS: {fps}")
        print(f"   Resolución: {ancho}x{alto}")
        print(f"   Total frames: {total_frames}\n")

        # Crear escritor de video si se especifica salida
        if ruta_salida is None:
            ruta_salida = '/tmp/video_detectado.mp4'

        fourcc = cv2.VideoWriter_fourcc(*'mp4v')
        out = cv2.VideoWriter(ruta_salida, fourcc, fps, (ancho, alto))

        # Procesamiento
        frame_actual = 0
        vehículos_por_frame = []
        tiempo_procesamiento = 0

        while True:
            ret, frame = cap.read()
            if not ret:
                break

            # Detectar
            resultados = self.modelo(frame, conf=self.confianza)
            frame_anotado = self._anotar(frame, resultados[0])

            # Guardar
            out.write(frame_anotado)

            # Contar vehículos
            num_vehículos = len(resultados[0].boxes)
            vehículos_por_frame.append(num_vehículos)

            frame_actual += 1

            # Mostrar progreso
            if frame_actual % mostrar_cada_n_frames == 0:
                porcentaje = (frame_actual / total_frames) * 100
                print(f"⏳ Progreso: {frame_actual}/{total_frames} ({porcentaje:.1f}%) - "
                      f"{num_vehículos} vehículos en frame actual")

        cap.release()
        out.release()

        print(f"\n✅ Video procesado correctamente")
        print(f"   Guardado en: {ruta_salida}\n")

        # Estadísticas
        stats = {
            'frames_totales': frame_actual,
            'fps': fps,
            'vehículos_totales': sum(vehículos_por_frame),
            'vehículos_promedio': np.mean(vehículos_por_frame),
            'vehículos_máximo': max(vehículos_por_frame),
            'vehículos_mínimo': min(vehículos_por_frame),
            'vehículos_por_frame': vehículos_por_frame,
            'ruta_salida': ruta_salida
        }

        return stats

    def _anotar(self, frame, resultados):
        """Dibuja bounding boxes en el frame"""
        anotado = frame.copy()

        for box in resultados.boxes:
            x1, y1, x2, y2 = box.xyxy[0].cpu().numpy().astype(int)
            confianza = box.conf[0].cpu().numpy()
            clase_id = int(box.cls[0].cpu().numpy())

            if clase_id in self.clases:
                nombre = self.clases[clase_id]

                # Rectángulo
                cv2.rectangle(anotado, (x1, y1), (x2, y2), (0, 255, 0), 2)

                # Etiqueta
                texto = f"{nombre}: {confianza:.0%}"
                tam_texto, _ = cv2.getTextSize(texto, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 1)
                cv2.rectangle(anotado, (x1, y1-25), (x1+tam_texto[0], y1), (0, 255, 0), -1)
                cv2.putText(anotado, texto, (x1, y1-5), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 1)

        return anotado

    def mostrar_estadísticas(self, stats):
        """Muestra gráficos de estadísticas"""
        fig, axes = plt.subplots(2, 2, figsize=(14, 8))

        # Gráfico 1: Vehículos por frame
        axes[0, 0].plot(stats['vehículos_por_frame'], color='steelblue', linewidth=1)
        axes[0, 0].set_title('Vehículos Detectados por Frame', fontsize=12, fontweight='bold')
        axes[0, 0].set_xlabel('Frame')
        axes[0, 0].set_ylabel('Cantidad de Vehículos')
        axes[0, 0].grid(True, alpha=0.3)

        # Gráfico 2: Histograma
        axes[0, 1].hist(stats['vehículos_por_frame'], bins=20, color='coral', edgecolor='black')
        axes[0, 1].set_title('Distribución de Detecciones', fontsize=12, fontweight='bold')
        axes[0, 1].set_xlabel('Número de Vehículos por Frame')
        axes[0, 1].set_ylabel('Frecuencia')
        axes[0, 1].axvline(stats['vehículos_promedio'], color='red', linestyle='--',
                           label=f"Promedio: {stats['vehículos_promedio']:.2f}")
        axes[0, 1].legend()

        # Gráfico 3: Información de texto
        axes[1, 0].axis('off')
        info_text = f"""
        📊 ESTADÍSTICAS DEL VIDEO

        Total de frames: {stats['frames_totales']}
        FPS: {stats['fps']}
        Duración: {stats['frames_totales']/stats['fps']:.1f} segundos

        Vehículos Totales: {stats['vehículos_totales']}
        Promedio por frame: {stats['vehículos_promedio']:.2f}
        Máximo por frame: {stats['vehículos_máximo']}
        Mínimo por frame: {stats['vehículos_mínimo']}
        """
        axes[1, 0].text(0.1, 0.5, info_text, fontsize=11, family='monospace',
                       verticalalignment='center', bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.5))

        # Gráfico 4: Tendencia
        # Calcular promedio móvil
        window = max(1, len(stats['vehículos_por_frame']) // 10)
        promedio_movil = np.convolve(stats['vehículos_por_frame'],
                                     np.ones(window)/window, mode='valid')
        axes[1, 1].plot(stats['vehículos_por_frame'], alpha=0.3, label='Detecciones reales')
        axes[1, 1].plot(range(len(promedio_movil)), promedio_movil, color='red',
                       linewidth=2, label='Tendencia')
        axes[1, 1].set_title('Tendencia de Detecciones', fontsize=12, fontweight='bold')
        axes[1, 1].set_xlabel('Frame')
        axes[1, 1].set_ylabel('Vehículos')
        axes[1, 1].legend()
        axes[1, 1].grid(True, alpha=0.3)

        plt.tight_layout()
        plt.show()

    def mostrar_video_resultado(self, ruta_video):
        """Muestra el video procesado en Colab"""
        with open(ruta_video, 'rb') as f:
            video_data = f.read()

        data_url = "data:video/mp4;base64," + b64encode(video_data).decode()
        return HTML(f'<video width=800 controls><source src="{data_url}" type="video/mp4"></video>')


# ============================================================================
# CREAR DETECTOR
# ============================================================================
print("🚀 Inicializando detector de video...")
detector_video = DetectorVideoUAV(modelo='yolov8m.pt', confianza=0.5)

print("\n" + "="*70)
print("DETECTOR DE VIDEO LISTO")
print("="*70)
