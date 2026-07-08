"""Deteccion automatica opcional mediante modelos YOLOv8/YOLO11 exportados a ONNX.

Esta es la UNICA capacidad de IA implementada en esta version del plugin.
'Auto Segment' (SAM) y GroundingDINO NO estan implementados: se dejan como
trabajo futuro (ver README) en vez de simular una funcionalidad que no se
puede garantizar.

Requiere el paquete opcional `onnxruntime` (no es una dependencia obligatoria
del plugin). Si no esta instalado, `detect()` lanza `OnnxNotAvailable` con un
mensaje claro para el usuario.

Asume la salida estandar de exportacion de Ultralytics para YOLOv8/YOLO11:
un unico tensor de forma (1, 4 + n_clases, n_anclas). Otros formatos de
exportacion (por ejemplo con NMS incluido en el grafo) no estan soportados.
"""
from typing import List, Tuple

try:
    import numpy as np
except ImportError:  # pragma: no cover - numpy deberia estar siempre en QGIS
    np = None


class OnnxNotAvailable(RuntimeError):
    pass


def _nms(boxes, scores, iou_threshold: float = 0.45) -> List[int]:
    if len(boxes) == 0:
        return []
    boxes = np.array(boxes, dtype=float)
    scores = np.array(scores, dtype=float)
    x1, y1, x2, y2 = boxes[:, 0], boxes[:, 1], boxes[:, 2], boxes[:, 3]
    areas = np.maximum(0.0, x2 - x1) * np.maximum(0.0, y2 - y1)
    order = scores.argsort()[::-1]
    keep = []
    while order.size > 0:
        i = order[0]
        keep.append(int(i))
        rest = order[1:]
        xx1 = np.maximum(x1[i], x1[rest])
        yy1 = np.maximum(y1[i], y1[rest])
        xx2 = np.minimum(x2[i], x2[rest])
        yy2 = np.minimum(y2[i], y2[rest])
        w = np.maximum(0.0, xx2 - xx1)
        h = np.maximum(0.0, yy2 - yy1)
        inter = w * h
        union = areas[i] + areas[rest] - inter
        iou = np.where(union > 0, inter / union, 0.0)
        order = rest[iou <= iou_threshold]
    return keep


def _resize_chw(arr, size: int):
    """Redimensiona un array (bandas, alto, ancho) a (bandas, size, size)
    con muestreo por vecino mas cercano, sin depender de OpenCV/Pillow."""
    bands, h, w = arr.shape
    row_idx = np.clip((np.arange(size) * h / size).astype(int), 0, h - 1)
    col_idx = np.clip((np.arange(size) * w / size).astype(int), 0, w - 1)
    return arr[:, row_idx][:, :, col_idx]


def detect(tile_path: str, model_path: str, conf_threshold: float = 0.25,
           iou_threshold: float = 0.45, input_size: int = 640
           ) -> List[Tuple[int, float, float, float, float, float]]:
    """Ejecuta un modelo YOLOv8/YOLO11 (.onnx) sobre un tile.

    Devuelve una lista de (class_id, confianza, x_min, y_min, x_max, y_max)
    en coordenadas de pixel del tile original.
    """
    try:
        import onnxruntime as ort
    except ImportError as exc:
        raise OnnxNotAvailable(
            "onnxruntime no esta instalado. Instale con: pip install onnxruntime"
        ) from exc
    if np is None:
        raise OnnxNotAvailable("numpy no esta disponible en este interprete de QGIS")

    from osgeo import gdal

    ds = gdal.Open(tile_path)
    if ds is None:
        raise RuntimeError(f"No se pudo abrir el tile: {tile_path}")
    orig_w, orig_h = ds.RasterXSize, ds.RasterYSize
    arr = ds.ReadAsArray()
    ds = None

    if arr.ndim == 2:
        arr = np.stack([arr] * 3, axis=0)
    arr = arr[:3].astype(np.float32)

    blob = _resize_chw(arr, input_size) / 255.0
    blob = np.expand_dims(blob, 0).astype(np.float32)

    session = ort.InferenceSession(model_path, providers=["CPUExecutionProvider"])
    input_name = session.get_inputs()[0].name
    outputs = session.run(None, {input_name: blob})
    pred = outputs[0]

    # (1, 4+nc, n_anclas) -> (n_anclas, 4+nc)
    pred = pred[0].T if pred.shape[1] < pred.shape[2] else pred[0]

    n_classes = pred.shape[1] - 4
    if n_classes <= 0:
        raise RuntimeError("Salida del modelo ONNX con forma inesperada")

    boxes_xywh = pred[:, :4]
    class_scores = pred[:, 4:4 + n_classes]
    class_ids = class_scores.argmax(axis=1)
    confidences = class_scores.max(axis=1)

    mask = confidences >= conf_threshold
    boxes_xywh, class_ids, confidences = boxes_xywh[mask], class_ids[mask], confidences[mask]

    scale_x, scale_y = orig_w / input_size, orig_h / input_size
    boxes_xyxy = []
    for cx, cy, w, h in boxes_xywh:
        boxes_xyxy.append([
            (cx - w / 2) * scale_x,
            (cy - h / 2) * scale_y,
            (cx + w / 2) * scale_x,
            (cy + h / 2) * scale_y,
        ])

    keep = _nms(boxes_xyxy, confidences, iou_threshold)

    return [
        (int(class_ids[i]), float(confidences[i]), *boxes_xyxy[i])
        for i in keep
    ]
