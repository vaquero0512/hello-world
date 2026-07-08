"""Panel principal (QDockWidget) del plugin GeoYOLO Dataset Builder.

Organiza toda la funcionalidad en pestanas, siguiendo la especificacion:
Proyecto, Configuracion, Tiles, Clases, Etiquetado, IA, Control de Calidad,
Exportacion y Estadisticas.

Decision de diseno clave: el "visor de etiquetado" es el propio lienzo de
QGIS mostrando el raster original (no se reimplementa un visor de imagenes),
y las cajas se guardan en una QgsVectorLayer real, por lo que deshacer /
rehacer / copiar / pegar / eliminar reutilizan las herramientas nativas de
edicion de QGIS en vez de reimplementarlas.
"""
from qgis.core import QgsGeometry, QgsProject, QgsRasterLayer, QgsRectangle
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtGui import QColor, QKeySequence
from qgis.PyQt.QtWidgets import (
    QAbstractItemView, QApplication, QComboBox, QDockWidget, QDoubleSpinBox,
    QFileDialog, QFormLayout, QGroupBox, QHBoxLayout, QHeaderView, QInputDialog,
    QLabel, QLineEdit, QMessageBox, QProgressBar, QPushButton, QShortcut,
    QTableWidget, QTableWidgetItem, QTabWidget, QTextEdit, QVBoxLayout, QWidget,
    QColorDialog,
)

from ..core import annotations as ann_mod
from ..core import export as export_mod
from ..core import quality as quality_mod
from ..core import stats as stats_mod
from ..core.geo_utils import bbox_pixel_to_geo
from ..core.project import DEFAULT_SPLIT_RATIOS, IMAGE_FORMATS, OVERLAPS, TILE_SIZES, GeoYoloProject
from ..core.tiling import TileInfo, generate_tiles, write_tiles_geopackage
from .bar_chart_widget import BarChartWidget
from .bbox_map_tool import BBoxMapTool


class GeoYoloDockWidget(QDockWidget):
    def __init__(self, iface, parent=None):
        super().__init__("GeoYOLO Dataset Builder", parent)
        self.setObjectName("GeoYoloDockWidget")
        self.iface = iface
        self.project: GeoYoloProject = None
        self.annotation_layer = None
        self.bbox_tool = None
        self._current_tile_index = 0
        self._previous_map_tool = None

        self._build_ui()
        self._refresh_all()

    # ------------------------------------------------------------------ #
    # Construccion de la interfaz
    # ------------------------------------------------------------------ #
    def _build_ui(self):
        container = QWidget()
        layout = QVBoxLayout(container)
        self.tabs = QTabWidget()
        layout.addWidget(self.tabs)
        self.setWidget(container)

        self._build_project_tab()
        self._build_config_tab()
        self._build_tiles_tab()
        self._build_classes_tab()
        self._build_labeling_tab()
        self._build_ai_tab()
        self._build_quality_tab()
        self._build_export_tab()
        self._build_stats_tab()

    # ---- Proyecto ------------------------------------------------------ #
    def _build_project_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)

        buttons = QHBoxLayout()
        btn_new = QPushButton("Nuevo proyecto")
        btn_open = QPushButton("Abrir proyecto")
        btn_save = QPushButton("Guardar proyecto")
        btn_close = QPushButton("Cerrar proyecto")
        btn_new.clicked.connect(self._on_new_project)
        btn_open.clicked.connect(self._on_open_project)
        btn_save.clicked.connect(self._on_save_project)
        btn_close.clicked.connect(self._on_close_project)
        for b in (btn_new, btn_open, btn_save, btn_close):
            buttons.addWidget(b)
        layout.addLayout(buttons)

        self.project_info_label = QLabel("Ningun proyecto abierto.")
        self.project_info_label.setWordWrap(True)
        layout.addWidget(self.project_info_label)
        layout.addStretch()
        self.tabs.addTab(tab, "Proyecto")

    def _on_new_project(self):
        project_dir = QFileDialog.getExistingDirectory(self, "Directorio del nuevo proyecto")
        if not project_dir:
            return
        raster_path, _ = QFileDialog.getOpenFileName(
            self, "Selecciona el raster principal", "",
            "Rasters (*.tif *.tiff *.img *.jp2 *.png *.jpg *.jpeg);;Todos los archivos (*)")
        if not raster_path:
            return
        name, ok = QInputDialog.getText(self, "Nombre del proyecto", "Nombre:")
        if not ok:
            return
        user, _ok2 = QInputDialog.getText(self, "Usuario", "Usuario (opcional):")
        try:
            self.project = GeoYoloProject.new(project_dir, raster_path, name=name, user=user)
        except Exception as exc:
            QMessageBox.critical(self, "Error al crear el proyecto", str(exc))
            return
        self._load_raster_layer()
        self._refresh_all()

    def _on_open_project(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Abrir proyecto GeoYOLO", "", "Proyecto GeoYOLO (*.geoyolo)")
        if not path:
            return
        try:
            self.project = GeoYoloProject.open(path)
        except Exception as exc:
            QMessageBox.critical(self, "Error al abrir el proyecto", str(exc))
            return
        self._load_raster_layer()
        self._refresh_all()

    def _on_save_project(self):
        if not self._require_project():
            return
        try:
            self.project.save()
            QMessageBox.information(self, "Proyecto guardado", "Los cambios se guardaron correctamente.")
        except Exception as exc:
            QMessageBox.critical(self, "Error al guardar", str(exc))

    def _on_close_project(self):
        if self.annotation_layer is not None:
            if self.annotation_layer.isEditable():
                self.annotation_layer.commitChanges()
        self.project = None
        self.annotation_layer = None
        self._current_tile_index = 0
        self._refresh_all()

    def _load_raster_layer(self):
        if not self.project:
            return
        layer = QgsRasterLayer(self.project.raster_path, self.project.name or "raster")
        if layer.isValid():
            QgsProject.instance().addMapLayer(layer)
            self.iface.mapCanvas().setExtent(layer.extent())
            self.iface.mapCanvas().refresh()

    # ---- Configuracion --------------------------------------------------#
    def _build_config_tab(self):
        tab = QWidget()
        layout = QFormLayout(tab)

        self.tile_size_combo = QComboBox()
        self.tile_size_combo.addItems([str(s) for s in TILE_SIZES])
        layout.addRow("Tamano del tile (px)", self.tile_size_combo)

        self.overlap_combo = QComboBox()
        self.overlap_combo.addItems([f"{int(o * 100)} %" for o in OVERLAPS])
        layout.addRow("Solape", self.overlap_combo)

        self.format_combo = QComboBox()
        self.format_combo.addItems([f.upper() for f in IMAGE_FORMATS])
        layout.addRow("Formato de imagen", self.format_combo)

        self.train_spin = QDoubleSpinBox()
        self.val_spin = QDoubleSpinBox()
        self.test_spin = QDoubleSpinBox()
        for spin in (self.train_spin, self.val_spin, self.test_spin):
            spin.setRange(0, 100)
            spin.setSuffix(" %")
        self.train_spin.setValue(DEFAULT_SPLIT_RATIOS["train"] * 100)
        self.val_spin.setValue(DEFAULT_SPLIT_RATIOS["val"] * 100)
        self.test_spin.setValue(DEFAULT_SPLIT_RATIOS["test"] * 100)
        layout.addRow("Train", self.train_spin)
        layout.addRow("Validation", self.val_spin)
        layout.addRow("Test", self.test_spin)

        btn_save = QPushButton("Guardar configuracion")
        btn_save.clicked.connect(self._on_save_config)
        layout.addRow(btn_save)

        self.tabs.addTab(tab, "Configuracion")

    def _on_save_config(self):
        if not self._require_project():
            return
        total = self.train_spin.value() + self.val_spin.value() + self.test_spin.value()
        if total <= 0:
            QMessageBox.warning(self, "Configuracion invalida", "La suma train+val+test debe ser mayor que 0")
            return
        self.project.tile_size = int(self.tile_size_combo.currentText())
        self.project.overlap = OVERLAPS[self.overlap_combo.currentIndex()]
        self.project.image_format = IMAGE_FORMATS[self.format_combo.currentIndex()]
        self.project.split_ratios = {
            "train": self.train_spin.value() / total,
            "val": self.val_spin.value() / total,
            "test": self.test_spin.value() / total,
        }
        self.project.save()
        QMessageBox.information(self, "Configuracion guardada", "Los parametros se guardaron en el proyecto.")

    # ---- Tiles ---------------------------------------------------------- #
    def _build_tiles_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)

        btn = QPushButton("Generar tiles")
        btn.clicked.connect(self._on_generate_tiles)
        layout.addWidget(btn)

        self.tiles_progress = QProgressBar()
        layout.addWidget(self.tiles_progress)

        self.tiles_summary_label = QLabel("Todavia no se han generado tiles.")
        self.tiles_summary_label.setWordWrap(True)
        layout.addWidget(self.tiles_summary_label)
        layout.addStretch()
        self.tabs.addTab(tab, "Tiles")

    def _on_generate_tiles(self):
        if not self._require_project():
            return

        def on_progress(done, total):
            self.tiles_progress.setMaximum(total)
            self.tiles_progress.setValue(done)
            QApplication.processEvents()

        try:
            tiles = generate_tiles(
                self.project.raster_path,
                self.project.tiles_dir(),
                tile_size=self.project.tile_size,
                overlap=self.project.overlap,
                image_format=self.project.image_format,
                progress_callback=on_progress,
            )
            write_tiles_geopackage(tiles, self.project.tiles_geopackage(), self.project.crs)
        except Exception as exc:
            QMessageBox.critical(self, "Error al generar tiles", str(exc))
            return

        self.project.tiles = [t.to_dict() for t in tiles]
        self.project.tile_splits = {}
        self.project.save()
        self._current_tile_index = 0
        self.tiles_summary_label.setText(f"{len(tiles)} tiles generados en {self.project.tiles_dir()}")
        self._refresh_all()

    # ---- Clases ----------------------------------------------------------#
    def _build_classes_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)

        self.classes_table = QTableWidget(0, 3)
        self.classes_table.setHorizontalHeaderLabels(["ID", "Nombre", "Color"])
        self.classes_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.classes_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.classes_table.cellDoubleClicked.connect(self._on_class_cell_double_clicked)
        layout.addWidget(self.classes_table)

        buttons = QHBoxLayout()
        btn_add = QPushButton("Agregar clase")
        btn_remove = QPushButton("Eliminar clase")
        btn_rename = QPushButton("Renombrar")
        btn_add.clicked.connect(self._on_add_class)
        btn_remove.clicked.connect(self._on_remove_class)
        btn_rename.clicked.connect(self._on_rename_class)
        for b in (btn_add, btn_remove, btn_rename):
            buttons.addWidget(b)
        layout.addLayout(buttons)

        self.tabs.addTab(tab, "Clases")

    def _selected_class_id(self):
        row = self.classes_table.currentRow()
        if row < 0:
            return None
        item = self.classes_table.item(row, 0)
        return int(item.text()) if item else None

    def _on_add_class(self):
        if not self._require_project():
            return
        name, ok = QInputDialog.getText(self, "Nueva clase", "Nombre de la clase:")
        if not ok or not name.strip():
            return
        try:
            self.project.class_manager.add_class(name)
            self.project.save()
        except Exception as exc:
            QMessageBox.warning(self, "No se pudo agregar la clase", str(exc))
            return
        self._refresh_classes_table()
        self._refresh_class_combo()

    def _on_remove_class(self):
        class_id = self._selected_class_id()
        if class_id is None or not self._require_project():
            return
        confirm = QMessageBox.question(
            self, "Eliminar clase",
            "Las anotaciones existentes con esta clase quedaran con una clase invalida "
            "(el Control de Calidad las senalara). Continuar?")
        if confirm != QMessageBox.Yes:
            return
        self.project.class_manager.remove_class(class_id)
        self.project.save()
        self._refresh_classes_table()
        self._refresh_class_combo()

    def _on_rename_class(self):
        class_id = self._selected_class_id()
        if class_id is None or not self._require_project():
            return
        obj = self.project.class_manager.get(class_id)
        name, ok = QInputDialog.getText(self, "Renombrar clase", "Nuevo nombre:", text=obj.name if obj else "")
        if not ok or not name.strip():
            return
        try:
            self.project.class_manager.rename_class(class_id, name)
            self.project.save()
        except Exception as exc:
            QMessageBox.warning(self, "No se pudo renombrar", str(exc))
            return
        self._refresh_classes_table()
        self._refresh_class_combo()

    def _on_class_cell_double_clicked(self, row, col):
        if col != 2 or not self._require_project():
            return
        item = self.classes_table.item(row, 0)
        if not item:
            return
        class_id = int(item.text())
        obj = self.project.class_manager.get(class_id)
        if not obj:
            return
        color = QColorDialog.getColor(QColor(obj.color), self, "Color de la clase")
        if color.isValid():
            self.project.class_manager.set_color(class_id, color.name())
            self.project.save()
            self._refresh_classes_table()

    def _refresh_classes_table(self):
        self.classes_table.setRowCount(0)
        if not self.project:
            return
        for obj in self.project.class_manager.classes:
            row = self.classes_table.rowCount()
            self.classes_table.insertRow(row)
            self.classes_table.setItem(row, 0, QTableWidgetItem(str(obj.id)))
            self.classes_table.setItem(row, 1, QTableWidgetItem(obj.name))
            color_item = QTableWidgetItem(obj.color)
            color_item.setBackground(QColor(obj.color))
            self.classes_table.setItem(row, 2, color_item)

    # ---- Etiquetado ------------------------------------------------------#
    def _build_labeling_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)

        form = QFormLayout()
        self.class_combo = QComboBox()
        form.addRow("Clase actual", self.class_combo)
        layout.addLayout(form)

        btn_tool = QPushButton("Activar Bounding Box (W)")
        btn_tool.clicked.connect(self._activate_bbox_tool)
        layout.addWidget(btn_tool)

        edit_group = QGroupBox("Edicion (capa de anotaciones)")
        edit_layout = QHBoxLayout(edit_group)
        btn_node = QPushButton("Editar nodo")
        btn_delete = QPushButton("Eliminar")
        btn_duplicate = QPushButton("Duplicar")
        btn_copy = QPushButton("Copiar")
        btn_paste = QPushButton("Pegar")
        btn_undo = QPushButton("Deshacer")
        btn_redo = QPushButton("Rehacer")
        btn_node.clicked.connect(lambda: self._run_native_action("actionNodeTool"))
        btn_delete.clicked.connect(lambda: self._run_native_action("actionDeleteSelected"))
        btn_duplicate.clicked.connect(self._duplicate_selected)
        btn_copy.clicked.connect(lambda: self._run_native_action("actionCopyFeatures"))
        btn_paste.clicked.connect(lambda: self._run_native_action("actionPasteFeatures"))
        btn_undo.clicked.connect(lambda: self._run_native_action("actionUndo"))
        btn_redo.clicked.connect(lambda: self._run_native_action("actionRedo"))
        for b in (btn_node, btn_delete, btn_duplicate, btn_copy, btn_paste, btn_undo, btn_redo):
            edit_layout.addWidget(b)
        layout.addWidget(edit_group)

        btn_save_edits = QPushButton("Guardar anotaciones")
        btn_save_edits.clicked.connect(self._save_annotation_edits)
        layout.addWidget(btn_save_edits)

        nav_group = QGroupBox("Navegacion")
        nav_layout = QHBoxLayout(nav_group)
        btn_prev = QPushButton("< Anterior (Shift+Tab)")
        btn_center = QPushButton("Centrar (Espacio)")
        btn_next = QPushButton("Siguiente (Tab) >")
        btn_prev.clicked.connect(self._prev_tile)
        btn_center.clicked.connect(self._center_tile)
        btn_next.clicked.connect(self._next_tile)
        for b in (btn_prev, btn_center, btn_next):
            nav_layout.addWidget(b)
        layout.addWidget(nav_group)

        self.current_tile_label = QLabel("Sin tiles generados.")
        layout.addWidget(self.current_tile_label)

        shortcuts_help = QLabel(
            "Atajos: W nueva caja | Delete eliminar | Ctrl+C copiar | Ctrl+V pegar | "
            "Ctrl+Z deshacer | Ctrl+Y rehacer | Tab siguiente | Shift+Tab anterior | Espacio centrar")
        shortcuts_help.setWordWrap(True)
        layout.addWidget(shortcuts_help)
        layout.addStretch()

        self.tabs.addTab(tab, "Etiquetado")
        self._install_shortcuts()

    def _install_shortcuts(self):
        def add(seq, slot):
            sc = QShortcut(QKeySequence(seq), self)
            sc.setContext(Qt.ApplicationShortcut)
            sc.activated.connect(slot)
            return sc

        self._shortcuts = [
            add("W", self._activate_bbox_tool),
            add("Tab", self._next_tile),
            add("Shift+Tab", self._prev_tile),
            add("Space", self._center_tile),
        ]

    def _ensure_annotation_layer(self):
        if not self.project:
            return None
        if self.annotation_layer is None:
            self.annotation_layer = ann_mod.get_or_create_layer(self.project)
            if QgsProject.instance().mapLayer(self.annotation_layer.id()) is None:
                QgsProject.instance().addMapLayer(self.annotation_layer)
        return self.annotation_layer

    def _run_native_action(self, action_name):
        layer = self._ensure_annotation_layer()
        if layer is None:
            return
        self.iface.setActiveLayer(layer)
        if not layer.isEditable() and action_name not in ("actionUndo", "actionRedo"):
            layer.startEditing()
        action = getattr(self.iface, action_name, None)
        if action:
            action().trigger()

    def _duplicate_selected(self):
        layer = self._ensure_annotation_layer()
        if layer is None or not self._require_project():
            return
        feats = list(layer.selectedFeatures())
        if not feats:
            QMessageBox.information(self, "Duplicar", "Selecciona primero una o mas cajas en el lienzo.")
            return
        if not layer.isEditable():
            layer.startEditing()
        res_x = self.project.resolution[0] or 1.0
        offset = res_x * 5
        from qgis.core import QgsFeature
        for feat in feats:
            new_geom = QgsGeometry(feat.geometry())
            new_geom.translate(offset, -offset)
            new_feat = QgsFeature(layer.fields())
            new_feat.setGeometry(new_geom)
            new_feat.setAttributes(feat.attributes())
            layer.addFeature(new_feat)
        layer.triggerRepaint()

    def _save_annotation_edits(self):
        layer = self._ensure_annotation_layer()
        if layer is None:
            return
        if layer.isEditable():
            layer.commitChanges()
        layer.startEditing()
        QMessageBox.information(self, "Anotaciones guardadas", "Los cambios se guardaron en annotations.gpkg")

    def _activate_bbox_tool(self):
        if not self._require_project():
            return
        if self.class_combo.count() == 0:
            QMessageBox.warning(self, "Sin clases", "Agrega al menos una clase antes de etiquetar.")
            return
        layer = self._ensure_annotation_layer()
        if not layer.isEditable():
            layer.startEditing()
        self.iface.setActiveLayer(layer)

        canvas = self.iface.mapCanvas()
        if self.bbox_tool is None:
            self.bbox_tool = BBoxMapTool(canvas, self._on_bbox_finished)
        self._previous_map_tool = canvas.mapTool()
        canvas.setMapTool(self.bbox_tool)

    def _current_class(self):
        if not self.project or self.class_combo.currentIndex() < 0:
            return None
        class_id = self.class_combo.currentData()
        return self.project.class_manager.get(class_id)

    def _on_bbox_finished(self, geometry):
        cls = self._current_class()
        if cls is None or not self.project:
            return
        centroid = geometry.centroid().asPoint()
        tile = ann_mod.find_tile_at_point(self.project.tiles, centroid.x(), centroid.y())
        if tile is None:
            QMessageBox.warning(self, "Fuera de rango",
                                 "El rectangulo dibujado no esta dentro de ningun tile generado.")
            return
        layer = self._ensure_annotation_layer()
        if not layer.isEditable():
            layer.startEditing()
        ann_mod.add_bbox_feature(layer, tile.id, cls.id, cls.name, geometry)
        layer.triggerRepaint()

    def _sorted_tiles(self):
        if not self.project or not self.project.tiles:
            return []
        tiles = [TileInfo.from_dict(t) for t in self.project.tiles]
        return sorted(tiles, key=lambda t: t.id)

    def _next_tile(self):
        tiles = self._sorted_tiles()
        if not tiles:
            return
        self._current_tile_index = (self._current_tile_index + 1) % len(tiles)
        self._zoom_to_tile(tiles[self._current_tile_index])

    def _prev_tile(self):
        tiles = self._sorted_tiles()
        if not tiles:
            return
        self._current_tile_index = (self._current_tile_index - 1) % len(tiles)
        self._zoom_to_tile(tiles[self._current_tile_index])

    def _center_tile(self):
        tiles = self._sorted_tiles()
        if not tiles:
            return
        self._zoom_to_tile(tiles[self._current_tile_index % len(tiles)])

    def _zoom_to_tile(self, tile: TileInfo):
        rect = QgsRectangle(tile.x_min, tile.y_min, tile.x_max, tile.y_max)
        rect.scale(1.15)
        self.iface.mapCanvas().setExtent(rect)
        self.iface.mapCanvas().refresh()
        self.current_tile_label.setText(f"Tile actual: {tile.id} ({tile.width}x{tile.height}px)")

    def _refresh_class_combo(self):
        self.class_combo.clear()
        if not self.project:
            return
        for obj in self.project.class_manager.classes:
            self.class_combo.addItem(f"{obj.id} - {obj.name}", obj.id)

    # ---- IA (opcional) --------------------------------------------------- #
    def _build_ai_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)

        note = QLabel(
            "Deteccion automatica opcional con modelos YOLOv8/YOLO11 exportados a ONNX "
            "(requiere el paquete 'onnxruntime'). Auto Segment (SAM) y GroundingDINO "
            "no estan implementados en esta version.")
        note.setWordWrap(True)
        layout.addWidget(note)

        form = QFormLayout()
        model_row = QHBoxLayout()
        self.model_path_edit = QLineEdit()
        btn_browse = QPushButton("...")
        btn_browse.clicked.connect(self._on_browse_model)
        model_row.addWidget(self.model_path_edit)
        model_row.addWidget(btn_browse)
        form.addRow("Modelo ONNX", model_row)

        self.conf_spin = QDoubleSpinBox()
        self.conf_spin.setRange(0.05, 0.95)
        self.conf_spin.setSingleStep(0.05)
        self.conf_spin.setValue(0.25)
        form.addRow("Confianza minima", self.conf_spin)
        layout.addLayout(form)

        btn_detect = QPushButton("Auto Detectar / Etiquetar en el tile actual")
        btn_detect.clicked.connect(self._on_auto_detect)
        layout.addWidget(btn_detect)

        self.ai_result_label = QLabel("")
        self.ai_result_label.setWordWrap(True)
        layout.addWidget(self.ai_result_label)
        layout.addStretch()
        self.tabs.addTab(tab, "IA (opcional)")

    def _on_browse_model(self):
        path, _ = QFileDialog.getOpenFileName(self, "Selecciona el modelo ONNX", "", "ONNX (*.onnx)")
        if path:
            self.model_path_edit.setText(path)

    def _on_auto_detect(self):
        if not self._require_project():
            return
        tiles = self._sorted_tiles()
        if not tiles:
            QMessageBox.warning(self, "Sin tiles", "Genera los tiles primero.")
            return
        model_path = self.model_path_edit.text().strip()
        if not model_path:
            QMessageBox.warning(self, "Falta el modelo", "Selecciona un archivo .onnx")
            return

        from ..core import ai as ai_mod
        tile = tiles[self._current_tile_index % len(tiles)]
        try:
            detections = ai_mod.detect(tile.path, model_path, conf_threshold=self.conf_spin.value())
        except ai_mod.OnnxNotAvailable as exc:
            QMessageBox.warning(self, "IA no disponible", str(exc))
            return
        except Exception as exc:
            QMessageBox.critical(self, "Error durante la deteccion", str(exc))
            return

        layer = self._ensure_annotation_layer()
        if not layer.isEditable():
            layer.startEditing()

        added, skipped = 0, 0
        for class_id, _conf, x1, y1, x2, y2 in detections:
            obj = self.project.class_manager.get(class_id)
            if obj is None:
                skipped += 1
                continue
            gx1, gy1, gx2, gy2 = bbox_pixel_to_geo(
                x1, y1, x2, y2, tile.x_min, tile.y_max, tile.res_x, tile.res_y)
            geometry = QgsGeometry.fromRect(QgsRectangle(gx1, gy1, gx2, gy2))
            ann_mod.add_bbox_feature(layer, tile.id, obj.id, obj.name, geometry)
            added += 1
        layer.triggerRepaint()

        self.ai_result_label.setText(
            f"{added} cajas agregadas. {skipped} detecciones omitidas por no coincidir "
            f"con ninguna clase del proyecto (revisa el orden de las clases).")

    # ---- Control de calidad ----------------------------------------------#
    def _build_quality_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)

        btn = QPushButton("Ejecutar verificacion")
        btn.clicked.connect(self._on_run_quality_checks)
        layout.addWidget(btn)

        self.quality_table = QTableWidget(0, 4)
        self.quality_table.setHorizontalHeaderLabels(["Comprobacion", "Tile", "Mensaje", "Severidad"])
        self.quality_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        layout.addWidget(self.quality_table)
        self.tabs.addTab(tab, "Control de Calidad")

    def _on_run_quality_checks(self):
        if not self._require_project():
            return
        if not self.project.tiles:
            QMessageBox.warning(self, "Sin tiles", "Genera los tiles primero.")
            return
        try:
            issues = quality_mod.run_checks(self.project)
        except Exception as exc:
            QMessageBox.critical(self, "Error en el control de calidad", str(exc))
            return

        self.quality_table.setRowCount(0)
        for issue in issues:
            row = self.quality_table.rowCount()
            self.quality_table.insertRow(row)
            self.quality_table.setItem(row, 0, QTableWidgetItem(issue.check))
            self.quality_table.setItem(row, 1, QTableWidgetItem(issue.tile_id))
            self.quality_table.setItem(row, 2, QTableWidgetItem(issue.message))
            self.quality_table.setItem(row, 3, QTableWidgetItem(issue.severity))
        if not issues:
            QMessageBox.information(self, "Control de calidad", "No se encontraron incidencias.")

    # ---- Exportacion -------------------------------------------------- #
    def _build_export_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)

        form = QFormLayout()
        out_row = QHBoxLayout()
        self.export_dir_edit = QLineEdit()
        btn_browse = QPushButton("...")
        btn_browse.clicked.connect(self._on_browse_export_dir)
        out_row.addWidget(self.export_dir_edit)
        out_row.addWidget(btn_browse)
        form.addRow("Carpeta de salida", out_row)
        layout.addLayout(form)

        btn_export = QPushButton("Exportar dataset YOLO")
        btn_export.clicked.connect(self._on_export)
        layout.addWidget(btn_export)

        self.export_progress = QProgressBar()
        layout.addWidget(self.export_progress)

        self.export_result_label = QLabel("")
        self.export_result_label.setWordWrap(True)
        layout.addWidget(self.export_result_label)
        layout.addStretch()
        self.tabs.addTab(tab, "Exportacion")

    def _on_browse_export_dir(self):
        directory = QFileDialog.getExistingDirectory(self, "Carpeta de salida del dataset")
        if directory:
            self.export_dir_edit.setText(directory)

    def _on_export(self):
        if not self._require_project():
            return
        if not self.project.tiles:
            QMessageBox.warning(self, "Sin tiles", "Genera los tiles primero.")
            return

        layer = self._ensure_annotation_layer()
        if layer is not None and layer.isEditable():
            layer.commitChanges()
            layer.startEditing()

        output_dir = self.export_dir_edit.text().strip() or None

        def on_progress(done, total):
            self.export_progress.setMaximum(total)
            self.export_progress.setValue(done)
            QApplication.processEvents()

        try:
            result = export_mod.export_dataset(self.project, output_dir=output_dir,
                                                progress_callback=on_progress)
        except Exception as exc:
            QMessageBox.critical(self, "Error al exportar", str(exc))
            return

        self.export_result_label.setText(
            "Dataset exportado en {output_dir}\n"
            "{n_tiles} imagenes, {n_boxes} cajas, {n_classes} clases.\n"
            "Train/Val/Test: {t}/{v}/{te}".format(
                output_dir=result["output_dir"], n_tiles=result["n_tiles"],
                n_boxes=result["n_boxes"], n_classes=result["n_classes"],
                t=result["n_by_split"].get("train", 0),
                v=result["n_by_split"].get("val", 0),
                te=result["n_by_split"].get("test", 0)))

    # ---- Estadisticas ---------------------------------------------------- #
    def _build_stats_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)

        btn = QPushButton("Actualizar estadisticas")
        btn.clicked.connect(self._on_refresh_stats)
        layout.addWidget(btn)

        self.stats_summary = QTextEdit()
        self.stats_summary.setReadOnly(True)
        self.stats_summary.setMaximumHeight(140)
        layout.addWidget(self.stats_summary)

        layout.addWidget(QLabel("Objetos por clase"))
        self.stats_chart = BarChartWidget()
        layout.addWidget(self.stats_chart)

        self.tabs.addTab(tab, "Estadisticas")

    def _on_refresh_stats(self):
        if not self._require_project():
            return
        if not self.project.tiles:
            QMessageBox.warning(self, "Sin tiles", "Genera los tiles primero.")
            return
        try:
            data = stats_mod.compute_stats(self.project)
        except Exception as exc:
            QMessageBox.critical(self, "Error al calcular estadisticas", str(exc))
            return

        self.stats_summary.setPlainText(
            "Total de imagenes/tiles: {n_images}\n"
            "Total de cajas: {n_boxes}\n"
            "Cajas por imagen (promedio): {avg_boxes:.2f}\n"
            "Area promedio (px2): {avg_area:.1f}\n"
            "Cobertura del dataset (tiles con al menos una caja): {coverage:.1f}%".format(
                n_images=data["n_images"], n_boxes=data["n_boxes"],
                avg_boxes=data["avg_boxes_per_image"], avg_area=data["avg_area_px"],
                coverage=data["coverage_percent"]))

        class_manager = self.project.class_manager
        chart_data = []
        for name, count in sorted(data["objects_per_class"].items(), key=lambda kv: -kv[1]):
            obj = next((c for c in class_manager.classes if c.name == name), None)
            color = obj.color if obj else "#4363d8"
            chart_data.append((name, count, color))
        self.stats_chart.set_data(chart_data)

    # ------------------------------------------------------------------ #
    # Utilidades comunes
    # ------------------------------------------------------------------ #
    def _require_project(self) -> bool:
        if self.project is None:
            QMessageBox.warning(self, "Sin proyecto", "Primero crea o abre un proyecto GeoYOLO.")
            return False
        return True

    def _refresh_all(self):
        has_project = self.project is not None
        if has_project:
            info = (
                f"Proyecto: {self.project.name}\n"
                f"Directorio: {self.project.project_dir}\n"
                f"Raster: {self.project.raster_path}\n"
                f"CRS: {self.project.crs}\n"
                f"Resolucion: {self.project.resolution}\n"
                f"Creado: {self.project.created}   Usuario: {self.project.user}\n"
                f"Tiles generados: {len(self.project.tiles)}")
            self.project_info_label.setText(info)
            self.tile_size_combo.setCurrentText(str(self.project.tile_size))
            if self.project.overlap in OVERLAPS:
                self.overlap_combo.setCurrentIndex(OVERLAPS.index(self.project.overlap))
            if self.project.image_format in IMAGE_FORMATS:
                self.format_combo.setCurrentIndex(IMAGE_FORMATS.index(self.project.image_format))
            self.train_spin.setValue(self.project.split_ratios.get("train", 0.7) * 100)
            self.val_spin.setValue(self.project.split_ratios.get("val", 0.2) * 100)
            self.test_spin.setValue(self.project.split_ratios.get("test", 0.1) * 100)
            self.export_dir_edit.setText(self.project.export_dataset_dir())
            self.tiles_summary_label.setText(f"{len(self.project.tiles)} tiles generados.")
        else:
            self.project_info_label.setText("Ningun proyecto abierto.")
            self.tiles_summary_label.setText("Todavia no se han generado tiles.")

        self._refresh_classes_table()
        self._refresh_class_combo()
        self.quality_table.setRowCount(0)
        self.stats_summary.clear()
        self.stats_chart.set_data([])
        if self.project and self.project.tiles:
            self._zoom_to_tile(self._sorted_tiles()[0])
        else:
            self.current_tile_label.setText("Sin tiles generados.")
