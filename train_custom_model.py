"""
Script para entrenar un modelo YOLOv8 personalizado en detección de vehículos desde UAV.
YOLOv8 utiliza activaciones ReLU en sus capas convolucionales para mejor rendimiento.
"""

import yaml
import torch
from ultralytics import YOLO
from pathlib import Path
import argparse


class UAVVehicleModelTrainer:
    """Entrenador de modelos YOLOv8 para detección de vehículos en UAV"""

    def __init__(self, config_path='config.yaml'):
        """
        Inicializa el entrenador.

        Args:
            config_path: Ruta al archivo de configuración YAML
        """
        with open(config_path, 'r') as f:
            self.config = yaml.safe_load(f)

        self.device = self._setup_device()
        self.model = None

    def _setup_device(self):
        """Configura el dispositivo (GPU o CPU)"""
        device_id = self.config['model']['device']
        if device_id >= 0 and torch.cuda.is_available():
            device = f"cuda:{device_id}"
            print(f"GPU disponible: {torch.cuda.get_device_name(device_id)}")
        else:
            device = "cpu"
            print("Usando CPU para entrenamiento")
        return device

    def load_model(self, model_name=None):
        """
        Carga o descarga un modelo YOLOv8.

        Args:
            model_name: Nombre del modelo (ej: 'yolov8m.pt')
        """
        if model_name is None:
            model_name = f"{self.config['model']['name']}.pt"

        print(f"Cargando modelo: {model_name}")
        self.model = YOLO(model_name)
        return self.model

    def train_custom_model(self, dataset_path, project='UAV_Vehicle_Detection', epochs=None):
        """
        Entrena un modelo YOLOv8 en un dataset personalizado.

        Args:
            dataset_path: Ruta a la carpeta con el dataset (COCO format)
            project: Nombre del proyecto para guardar resultados
            epochs: Número de épocas (si no se proporciona, usa config)

        Returns:
            Resultados del entrenamiento
        """
        if self.model is None:
            self.load_model()

        if epochs is None:
            epochs = self.config['training']['epochs']

        # Configuración de entrenamiento
        train_config = {
            'data': dataset_path,
            'epochs': epochs,
            'imgsz': self.config['image_preprocessing']['img_size'],
            'batch': self.config['training']['batch_size'],
            'patience': self.config['training']['patience'],
            'device': self.device,
            'project': project,
            'name': 'uav_vehicle_detector',
            'save': True,
            'save_period': 10,
            'exist_ok': False,
            'pretrained': self.config['model']['pretrained'],

            # Parámetros de optimización
            'lr0': self.config['training']['lr0'],
            'lrf': self.config['training']['lrf'],
            'momentum': self.config['training']['momentum'],
            'weight_decay': self.config['training']['weight_decay'],
            'warmup_epochs': self.config['training']['warmup_epochs'],
            'warmup_momentum': self.config['training']['warmup_momentum'],
            'optimizer': self.config['training']['optimizer'],

            # Aumento de datos
            'hsv_h': self.config['augmentation']['hsv_h'],
            'hsv_s': self.config['augmentation']['hsv_s'],
            'hsv_v': self.config['augmentation']['hsv_v'],
            'degrees': self.config['augmentation']['degrees'],
            'translate': self.config['augmentation']['translate'],
            'scale': self.config['augmentation']['scale'],
            'flipud': self.config['augmentation']['flipud'],
            'fliplr': self.config['augmentation']['fliplr'],
            'mosaic': self.config['augmentation']['mosaic'],

            # Configuración de validación
            'val': True,
            'save_json': True,
        }

        print("Iniciando entrenamiento...")
        print(f"Dataset: {dataset_path}")
        print(f"Épocas: {epochs}")
        print(f"Batch size: {self.config['training']['batch_size']}")

        results = self.model.train(**train_config)

        return results

    def validate_model(self, data_yaml):
        """
        Valida el modelo entrenado.

        Args:
            data_yaml: Ruta al archivo data.yaml del dataset

        Returns:
            Métricas de validación
        """
        if self.model is None:
            raise ValueError("Cargar modelo primero")

        print("Validando modelo...")
        metrics = self.model.val(data=data_yaml)

        return metrics

    def export_model(self, format='onnx'):
        """
        Exporta el modelo a diferentes formatos.

        Args:
            format: Formato de exportación ('onnx', 'torchscript', 'tensorflow', 'tflite')

        Returns:
            Ruta al modelo exportado
        """
        if self.model is None:
            raise ValueError("Cargar modelo primero")

        print(f"Exportando modelo a formato {format}...")
        exported_path = self.model.export(format=format)

        print(f"Modelo exportado: {exported_path}")
        return exported_path

    def evaluate_on_test_set(self, test_images_dir):
        """
        Evalúa el modelo en un conjunto de prueba.

        Args:
            test_images_dir: Directorio con imágenes de prueba

        Returns:
            Estadísticas de evaluación
        """
        if self.model is None:
            raise ValueError("Cargar modelo primero")

        from pathlib import Path
        import cv2

        test_dir = Path(test_images_dir)
        image_extensions = {'.jpg', '.jpeg', '.png', '.bmp'}

        stats = {
            'total_images': 0,
            'total_detections': 0,
            'detection_times': []
        }

        for image_path in test_dir.iterdir():
            if image_path.suffix.lower() not in image_extensions:
                continue

            results = self.model(str(image_path))
            stats['total_images'] += 1
            stats['total_detections'] += len(results[0].boxes)
            stats['detection_times'].append(results[0].speed['inference'])

        if stats['total_images'] > 0:
            stats['avg_detections_per_image'] = stats['total_detections'] / stats['total_images']
            stats['avg_inference_time'] = sum(stats['detection_times']) / len(stats['detection_times'])

        return stats


def main():
    """Función principal para entrenar el modelo"""
    parser = argparse.ArgumentParser(description='Entrenar YOLOv8 para detección de vehículos en UAV')
    parser.add_argument('--config', type=str, default='config.yaml', help='Ruta a config.yaml')
    parser.add_argument('--dataset', type=str, required=True, help='Ruta al dataset (COCO format)')
    parser.add_argument('--epochs', type=int, help='Número de épocas')
    parser.add_argument('--batch-size', type=int, help='Tamaño del batch')
    parser.add_argument('--export', type=str, help='Formato de exportación (onnx, torchscript, etc.)')

    args = parser.parse_args()

    # Inicializar entrenador
    trainer = UAVVehicleModelTrainer(config_path=args.config)

    # Cargar modelo
    trainer.load_model()

    # Entrenar
    trainer.train_custom_model(
        dataset_path=args.dataset,
        epochs=args.epochs
    )

    # Exportar si se especifica
    if args.export:
        trainer.export_model(format=args.export)

    print("\nEntrenamiento completado")


if __name__ == "__main__":
    main()
