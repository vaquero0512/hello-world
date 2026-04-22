import cv2
import numpy as np
from ultralytics import YOLO
import os
from pathlib import Path

class UAVVehicleDetector:
    """
    Detector de vehículos en imágenes de UAV usando YOLOv8.
    YOLOv8 utiliza activaciones ReLU en sus capas de convolución.
    """

    def __init__(self, model_name='yolov8m.pt', confidence_threshold=0.5):
        """
        Inicializa el detector YOLOv8.

        Args:
            model_name: Nombre del modelo YOLOv8 ('yolov8n', 'yolov8s', 'yolov8m', 'yolov8l', 'yolov8x')
            confidence_threshold: Umbral de confianza mínima para detecciones
        """
        self.model = YOLO(model_name)
        self.confidence_threshold = confidence_threshold
        self.vehicle_classes = {
            2: 'car',
            3: 'motorcycle',
            5: 'bus',
            7: 'truck'
        }

    def detect_in_image(self, image_path):
        """
        Detecta vehículos en una imagen.

        Args:
            image_path: Ruta a la imagen UAV

        Returns:
            Imagen anotada con detecciones, resultados de detección
        """
        image = cv2.imread(image_path)
        if image is None:
            raise ValueError(f"No se pudo cargar la imagen: {image_path}")

        results = self.model(image, conf=self.confidence_threshold)

        annotated_image = self._annotate_detections(image, results[0])

        return annotated_image, results[0]

    def detect_in_video(self, video_path, output_path=None):
        """
        Detecta vehículos en un video de UAV.

        Args:
            video_path: Ruta al video UAV
            output_path: Ruta para guardar el video con anotaciones
        """
        cap = cv2.VideoCapture(video_path)

        if not cap.isOpened():
            raise ValueError(f"No se pudo abrir el video: {video_path}")

        fps = int(cap.get(cv2.CAP_PROP_FPS))
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

        if output_path:
            fourcc = cv2.VideoWriter_fourcc(*'mp4v')
            out = cv2.VideoWriter(output_path, fourcc, fps, (width, height))

        frame_count = 0
        detections_count = 0

        while True:
            ret, frame = cap.read()
            if not ret:
                break

            results = self.model(frame, conf=self.confidence_threshold)
            annotated_frame = self._annotate_detections(frame, results[0])

            if output_path:
                out.write(annotated_frame)

            detections_count += len(results[0].boxes)
            frame_count += 1

            if frame_count % 10 == 0:
                print(f"Procesados {frame_count} frames, {detections_count} vehículos detectados")

        cap.release()
        if output_path:
            out.release()

        return frame_count, detections_count

    def _annotate_detections(self, image, results):
        """
        Anota las detecciones en la imagen.

        Args:
            image: Imagen original
            results: Resultados de YOLOv8

        Returns:
            Imagen anotada
        """
        annotated = image.copy()

        boxes = results.boxes

        for box in boxes:
            x1, y1, x2, y2 = box.xyxy[0].cpu().numpy().astype(int)
            confidence = box.conf[0].cpu().numpy()
            class_id = int(box.cls[0].cpu().numpy())

            # Solo anotar si es un vehículo
            if class_id in self.vehicle_classes:
                class_name = self.vehicle_classes[class_id]

                # Dibujar bounding box
                cv2.rectangle(annotated, (x1, y1), (x2, y2), (0, 255, 0), 2)

                # Dibujar etiqueta
                label = f"{class_name}: {confidence:.2f}"
                label_size, _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 1)
                cv2.rectangle(annotated, (x1, y1 - 25), (x1 + label_size[0], y1), (0, 255, 0), -1)
                cv2.putText(annotated, label, (x1, y1 - 5), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 1)

        return annotated

    def detect_in_directory(self, directory_path, output_directory=None):
        """
        Detecta vehículos en todas las imágenes de un directorio.

        Args:
            directory_path: Ruta al directorio con imágenes
            output_directory: Directorio para guardar resultados anotados

        Returns:
            Diccionario con estadísticas de detecciones
        """
        if output_directory:
            os.makedirs(output_directory, exist_ok=True)

        image_extensions = {'.jpg', '.jpeg', '.png', '.bmp', '.tiff'}
        statistics = {
            'total_images': 0,
            'total_vehicles': 0,
            'vehicles_per_image': []
        }

        for image_path in Path(directory_path).iterdir():
            if image_path.suffix.lower() not in image_extensions:
                continue

            try:
                annotated, results = self.detect_in_image(str(image_path))
                vehicle_count = len(results.boxes)

                statistics['total_images'] += 1
                statistics['total_vehicles'] += vehicle_count
                statistics['vehicles_per_image'].append({
                    'image': image_path.name,
                    'count': vehicle_count
                })

                if output_directory:
                    output_path = os.path.join(output_directory, f"detected_{image_path.name}")
                    cv2.imwrite(output_path, annotated)
                    print(f"✓ {image_path.name}: {vehicle_count} vehículos detectados")

            except Exception as e:
                print(f"✗ Error procesando {image_path.name}: {e}")

        if statistics['total_images'] > 0:
            statistics['avg_vehicles_per_image'] = statistics['total_vehicles'] / statistics['total_images']

        return statistics


def main():
    """Ejemplo de uso del detector"""

    # Inicializar detector
    detector = UAVVehicleDetector(model_name='yolov8m.pt', confidence_threshold=0.5)

    # Ejemplo 1: Detectar en una imagen
    print("=" * 60)
    print("DETECCIÓN EN IMAGEN INDIVIDUAL")
    print("=" * 60)

    image_path = "sample_uav_image.jpg"
    if os.path.exists(image_path):
        try:
            annotated, results = detector.detect_in_image(image_path)
            cv2.imwrite("detected_vehicles.jpg", annotated)
            print(f"Vehículos detectados: {len(results.boxes)}")
            print(f"Imagen guardada como: detected_vehicles.jpg")
        except Exception as e:
            print(f"Error: {e}")
    else:
        print(f"Archivo {image_path} no encontrado")

    # Ejemplo 2: Procesar directorio
    print("\n" + "=" * 60)
    print("DETECCIÓN EN DIRECTORIO")
    print("=" * 60)

    input_dir = "uav_images"
    output_dir = "detected_results"

    if os.path.exists(input_dir):
        try:
            stats = detector.detect_in_directory(input_dir, output_dir)
            print(f"\nResultados:")
            print(f"  Total imágenes procesadas: {stats['total_images']}")
            print(f"  Total vehículos detectados: {stats['total_vehicles']}")
            print(f"  Promedio vehículos/imagen: {stats.get('avg_vehicles_per_image', 0):.2f}")
        except Exception as e:
            print(f"Error: {e}")
    else:
        print(f"Directorio {input_dir} no encontrado")

    # Ejemplo 3: Procesar video
    print("\n" + "=" * 60)
    print("DETECCIÓN EN VIDEO")
    print("=" * 60)

    video_path = "uav_video.mp4"
    if os.path.exists(video_path):
        try:
            frames, total_detections = detector.detect_in_video(video_path, "detected_video.mp4")
            print(f"Frames procesados: {frames}")
            print(f"Total vehículos detectados: {total_detections}")
        except Exception as e:
            print(f"Error: {e}")
    else:
        print(f"Archivo {video_path} no encontrado")


if __name__ == "__main__":
    main()
