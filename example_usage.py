"""
Ejemplos de uso del detector de vehículos UAV con YOLOv8 y OpenCV
"""

import cv2
import numpy as np
from uav_vehicle_detector import UAVVehicleDetector
import matplotlib.pyplot as plt
from pathlib import Path


def example_1_simple_detection():
    """Ejemplo 1: Detección simple en una imagen"""
    print("\n" + "="*60)
    print("EJEMPLO 1: Detección Simple en Imagen")
    print("="*60)

    # Crear detector
    detector = UAVVehicleDetector(model_name='yolov8m.pt', confidence_threshold=0.5)

    # Si tienes una imagen de prueba
    image_path = 'uav_sample.jpg'

    try:
        annotated, results = detector.detect_in_image(image_path)

        print(f"\n✓ Imagen cargada: {image_path}")
        print(f"✓ Vehículos detectados: {len(results.boxes)}")

        # Mostrar información de detecciones
        for i, box in enumerate(results.boxes):
            x1, y1, x2, y2 = box.xyxy[0].cpu().numpy().astype(int)
            confidence = box.conf[0].cpu().numpy()
            class_id = int(box.cls[0].cpu().numpy())

            print(f"\n  Detección {i+1}:")
            print(f"    - Clase: {class_id}")
            print(f"    - Confianza: {confidence:.2%}")
            print(f"    - Posición: ({x1}, {y1}) -> ({x2}, {y2})")

        # Guardar resultado
        cv2.imwrite('output_example1.jpg', annotated)
        print(f"\n✓ Resultado guardado: output_example1.jpg")

    except FileNotFoundError:
        print(f"✗ Imagen no encontrada: {image_path}")
        print("  Crear una imagen llamada 'uav_sample.jpg' en el directorio actual")


def example_2_batch_processing():
    """Ejemplo 2: Procesamiento en lote de imágenes"""
    print("\n" + "="*60)
    print("EJEMPLO 2: Procesamiento en Lote")
    print("="*60)

    detector = UAVVehicleDetector(model_name='yolov8m.pt', confidence_threshold=0.5)

    # Directorio de imágenes
    input_directory = 'uav_images'
    output_directory = 'uav_results'

    # Procesar directorio
    stats = detector.detect_in_directory(input_directory, output_directory)

    print(f"\n✓ Procesamiento completado")
    print(f"  - Imágenes procesadas: {stats['total_images']}")
    print(f"  - Vehículos totales: {stats['total_vehicles']}")
    print(f"  - Promedio por imagen: {stats.get('avg_vehicles_per_image', 0):.2f}")

    # Mostrar detalles por imagen
    print(f"\nDetalle por imagen:")
    for item in stats['vehicles_per_image']:
        print(f"  {item['image']}: {item['count']} vehículos")


def example_3_video_detection():
    """Ejemplo 3: Detección en video"""
    print("\n" + "="*60)
    print("EJEMPLO 3: Detección en Video")
    print("="*60)

    detector = UAVVehicleDetector(model_name='yolov8m.pt', confidence_threshold=0.5)

    video_path = 'uav_video.mp4'
    output_path = 'uav_detected_video.mp4'

    try:
        print(f"Procesando video: {video_path}")
        frames, total_vehicles = detector.detect_in_video(video_path, output_path)

        print(f"\n✓ Video procesado")
        print(f"  - Frames totales: {frames}")
        print(f"  - Vehículos detectados: {total_vehicles}")
        print(f"  - Promedio por frame: {total_vehicles/frames:.2f}")
        print(f"  - Salida guardada: {output_path}")

    except FileNotFoundError:
        print(f"✗ Video no encontrado: {video_path}")


def example_4_confidence_threshold():
    """Ejemplo 4: Ajustar umbral de confianza"""
    print("\n" + "="*60)
    print("EJEMPLO 4: Comparar Umbrales de Confianza")
    print("="*60)

    image_path = 'uav_sample.jpg'

    thresholds = [0.3, 0.5, 0.7, 0.9]

    try:
        for threshold in thresholds:
            detector = UAVVehicleDetector(
                model_name='yolov8m.pt',
                confidence_threshold=threshold
            )

            annotated, results = detector.detect_in_image(image_path)
            vehicle_count = len(results.boxes)

            print(f"\nUmbral {threshold}:")
            print(f"  Vehículos detectados: {vehicle_count}")

            # Mostrar variación
            if threshold > 0.3:
                print(f"  Confianza mínima requerida: {threshold:.0%}")

    except FileNotFoundError:
        print(f"✗ Imagen no encontrada: {image_path}")


def example_5_roi_detection():
    """Ejemplo 5: Detección en región de interés (ROI)"""
    print("\n" + "="*60)
    print("EJEMPLO 5: Detección en Región de Interés")
    print("="*60)

    detector = UAVVehicleDetector(model_name='yolov8m.pt', confidence_threshold=0.5)

    image_path = 'uav_sample.jpg'

    try:
        image = cv2.imread(image_path)
        h, w = image.shape[:2]

        # Definir ROI (región de interés)
        # Ejemplo: mitad inferior de la imagen
        roi_y_start = h // 2
        roi = image[roi_y_start:h, 0:w]

        # Detectar en ROI
        roi_path = 'roi_temp.jpg'
        cv2.imwrite(roi_path, roi)

        annotated_roi, results = detector.detect_in_image(roi_path)

        print(f"\nROI detectado:")
        print(f"  - Posición: Y({roi_y_start}:{h}), X(0:{w})")
        print(f"  - Vehículos en ROI: {len(results.boxes)}")

        # Copiar anotaciones a imagen original
        image[roi_y_start:h, 0:w] = annotated_roi
        cv2.imwrite('output_example5_roi.jpg', image)

        print(f"  - Resultado guardado: output_example5_roi.jpg")

    except FileNotFoundError:
        print(f"✗ Imagen no encontrada: {image_path}")


def example_6_statistics_visualization():
    """Ejemplo 6: Visualizar estadísticas"""
    print("\n" + "="*60)
    print("EJEMPLO 6: Visualización de Estadísticas")
    print("="*60)

    detector = UAVVehicleDetector(model_name='yolov8m.pt', confidence_threshold=0.5)

    input_directory = 'uav_images'

    try:
        stats = detector.detect_in_directory(input_directory)

        # Preparar datos para gráficos
        images = [item['image'] for item in stats['vehicles_per_image']]
        counts = [item['count'] for item in stats['vehicles_per_image']]

        # Crear visualización
        fig, axes = plt.subplots(1, 2, figsize=(14, 5))

        # Gráfico de barras
        axes[0].bar(range(len(images)), counts, color='steelblue')
        axes[0].set_xlabel('Imagen')
        axes[0].set_ylabel('Vehículos Detectados')
        axes[0].set_title('Detecciones por Imagen')
        axes[0].set_xticks(range(len(images)))
        axes[0].set_xticklabels([img[:20] for img in images], rotation=45, ha='right')

        # Histograma
        axes[1].hist(counts, bins=10, color='coral', edgecolor='black')
        axes[1].set_xlabel('Número de Vehículos')
        axes[1].set_ylabel('Frecuencia')
        axes[1].set_title('Distribución de Detecciones')
        axes[1].axvline(stats['avg_vehicles_per_image'], color='red', linestyle='--',
                        label=f'Promedio: {stats["avg_vehicles_per_image"]:.2f}')
        axes[1].legend()

        plt.tight_layout()
        plt.savefig('detection_statistics.png', dpi=150)
        print("✓ Gráficos guardados: detection_statistics.png")

        # Estadísticas en consola
        print(f"\nEstadísticas Generales:")
        print(f"  - Total imágenes: {stats['total_images']}")
        print(f"  - Total vehículos: {stats['total_vehicles']}")
        print(f"  - Promedio: {stats.get('avg_vehicles_per_image', 0):.2f} vehículos/imagen")
        print(f"  - Mínimo: {min(counts) if counts else 0}")
        print(f"  - Máximo: {max(counts) if counts else 0}")

    except Exception as e:
        print(f"✗ Error: {e}")


def example_7_model_comparison():
    """Ejemplo 7: Comparar diferentes modelos YOLOv8"""
    print("\n" + "="*60)
    print("EJEMPLO 7: Comparación de Modelos YOLOv8")
    print("="*60)

    image_path = 'uav_sample.jpg'
    models = ['yolov8n.pt', 'yolov8s.pt', 'yolov8m.pt']

    try:
        results_comparison = []

        for model_name in models:
            print(f"\nProbando modelo: {model_name}")

            detector = UAVVehicleDetector(
                model_name=model_name,
                confidence_threshold=0.5
            )

            annotated, results = detector.detect_in_image(image_path)
            vehicle_count = len(results.boxes)

            # Calcular tiempo promedio de inferencia
            avg_time = np.mean([r.speed['inference'] for r in [results]])

            results_comparison.append({
                'model': model_name,
                'vehicles': vehicle_count,
                'inference_time': avg_time
            })

            print(f"  Vehículos: {vehicle_count}")
            print(f"  Tiempo: {avg_time:.2f} ms")

        print(f"\nResumen:")
        for comp in results_comparison:
            print(f"  {comp['model']:15} - {comp['vehicles']:3} vehículos, {comp['inference_time']:6.2f} ms")

    except FileNotFoundError:
        print(f"✗ Imagen no encontrada: {image_path}")


def main():
    """Ejecutar todos los ejemplos"""
    print("\n" + "="*60)
    print("EJEMPLOS DE USO - Detección de Vehículos en UAV")
    print("="*60)

    examples = [
        ("1", "Detección simple en imagen", example_1_simple_detection),
        ("2", "Procesamiento en lote", example_2_batch_processing),
        ("3", "Detección en video", example_3_video_detection),
        ("4", "Comparar umbrales", example_4_confidence_threshold),
        ("5", "Región de interés", example_5_roi_detection),
        ("6", "Estadísticas", example_6_statistics_visualization),
        ("7", "Comparar modelos", example_7_model_comparison),
    ]

    print("\nEjemplos disponibles:")
    for num, desc, _ in examples:
        print(f"  {num}. {desc}")

    print(f"\n(Ejecutando todos los ejemplos...)\n")

    # Ejecutar todos
    for num, desc, func in examples:
        try:
            func()
        except Exception as e:
            print(f"✗ Error en ejemplo {num}: {e}")

    print("\n" + "="*60)
    print("✓ Ejecución completada")
    print("="*60)


if __name__ == "__main__":
    main()
