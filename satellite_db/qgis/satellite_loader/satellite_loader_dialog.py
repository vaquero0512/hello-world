"""Main dialog for the Satellite Imagery Loader plugin.

Layout:
  ┌─ Conexión PostGIS ──────────────────────────────────────┐
  │  Host / Puerto / BD / Usuario / Contraseña  [Conectar]  │
  ├─ Filtros ────────────────────────────────────────────────┤
  │  Fuente ▼  Desde [fecha]  Hasta [fecha]                  │
  │  Nubes ≤ [  %]  Proyecto [__________]  [Buscar]          │
  ├─ Resultados ─────────────────────────────────────────────┤
  │  Tabla con: fuente / fecha / escena / nubes / ruta       │
  ├─ Acciones ───────────────────────────────────────────────┤
  │  [Cargar footprints en QGIS]  [Cargar imagen]  [Cerrar]  │
  └──────────────────────────────────────────────────────────┘

Double-clicking a row in the results table calls load_image_into_qgis().
"""
from __future__ import annotations

import json
import logging
import os

from qgis.core import (
    QgsDataSourceUri,
    QgsProject,
    QgsVectorLayer,
    QgsMessageLog,
    Qgis,
)
from qgis.PyQt.QtCore import Qt, QSettings, QDate
from qgis.PyQt.QtGui import QColor, QFont
from qgis.PyQt.QtWidgets import (
    QCheckBox,
    QDateEdit,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QSpinBox,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QComboBox,
    QWidget,
)

from .db_connection import DBConnection
from .image_loader import load_image_into_qgis

logger = logging.getLogger(__name__)

SETTINGS_KEY = "SatelliteLoader"

# Columns shown in the results table
RESULT_COLUMNS = [
    ("id",          "ID",          0),     # hidden
    ("source",      "Fuente",      80),
    ("date",        "Fecha",       90),
    ("scene_id",    "Escena",      160),
    ("cloud_cover_pct", "Nubes %", 65),
    ("resolution_m","Res (m)",     65),
    ("project_name","Proyecto",    100),
    ("file_path",   "Archivo",     0),     # hidden  (used for loading)
]


class SatelliteLoaderDialog(QDialog):
    """Main plugin dialog."""

    def __init__(self, iface, parent=None):
        super().__init__(parent or iface.mainWindow())
        self.iface = iface
        self.db: DBConnection | None = None
        self._results: list[dict] = []

        self.setWindowTitle("Catálogo de Imágenes Satelitales")
        self.setMinimumSize(900, 620)
        self._build_ui()
        self._load_settings()

    # ------------------------------------------------------------------
    # UI Construction
    # ------------------------------------------------------------------
    def _build_ui(self) -> None:
        main_layout = QVBoxLayout(self)
        main_layout.setSpacing(6)

        main_layout.addWidget(self._build_connection_group())
        main_layout.addWidget(self._build_filter_group())

        splitter = QSplitter(Qt.Vertical)
        splitter.addWidget(self._build_results_table())
        splitter.addWidget(self._build_detail_panel())
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 1)
        main_layout.addWidget(splitter, 1)

        main_layout.addLayout(self._build_bottom_buttons())

    # --- Connection group ---
    def _build_connection_group(self) -> QGroupBox:
        grp = QGroupBox("Conexión PostGIS")
        lay = QGridLayout(grp)

        lay.addWidget(QLabel("Host:"),     0, 0)
        self.host_edit = QLineEdit("localhost")
        lay.addWidget(self.host_edit,      0, 1)

        lay.addWidget(QLabel("Puerto:"),   0, 2)
        self.port_spin = QSpinBox()
        self.port_spin.setRange(1, 65535)
        self.port_spin.setValue(5432)
        self.port_spin.setMaximumWidth(80)
        lay.addWidget(self.port_spin,      0, 3)

        lay.addWidget(QLabel("Base de datos:"), 0, 4)
        self.db_edit = QLineEdit("satellite_imagery")
        lay.addWidget(self.db_edit,        0, 5)

        lay.addWidget(QLabel("Usuario:"),  1, 0)
        self.user_edit = QLineEdit("postgres")
        lay.addWidget(self.user_edit,      1, 1)

        lay.addWidget(QLabel("Contraseña:"), 1, 2)
        self.pass_edit = QLineEdit()
        self.pass_edit.setEchoMode(QLineEdit.Password)
        lay.addWidget(self.pass_edit,      1, 3)

        self.save_pass_cb = QCheckBox("Recordar")
        lay.addWidget(self.save_pass_cb,   1, 4)

        self.connect_btn = QPushButton("Conectar")
        self.connect_btn.setDefault(False)
        self.connect_btn.clicked.connect(self._on_connect)
        lay.addWidget(self.connect_btn,    1, 5)

        self.conn_status_lbl = QLabel("Sin conexión")
        self.conn_status_lbl.setStyleSheet("color: gray;")
        lay.addWidget(self.conn_status_lbl, 2, 0, 1, 6)

        return grp

    # --- Filter group ---
    def _build_filter_group(self) -> QGroupBox:
        grp = QGroupBox("Filtros de búsqueda")
        lay = QGridLayout(grp)

        lay.addWidget(QLabel("Fuente:"), 0, 0)
        self.source_combo = QComboBox()
        self.source_combo.addItems(["todas", "sentinel1", "sentinel2", "perusat1", "drone", "other"])
        self.source_combo.setMaximumWidth(120)
        lay.addWidget(self.source_combo, 0, 1)

        lay.addWidget(QLabel("Desde:"), 0, 2)
        self.date_from = QDateEdit()
        self.date_from.setCalendarPopup(True)
        self.date_from.setDate(QDate.currentDate().addYears(-1))
        self.date_from.setDisplayFormat("dd/MM/yyyy")
        lay.addWidget(self.date_from, 0, 3)

        lay.addWidget(QLabel("Hasta:"), 0, 4)
        self.date_to = QDateEdit()
        self.date_to.setCalendarPopup(True)
        self.date_to.setDate(QDate.currentDate())
        self.date_to.setDisplayFormat("dd/MM/yyyy")
        lay.addWidget(self.date_to, 0, 5)

        lay.addWidget(QLabel("Nubes ≤ %:"), 1, 0)
        self.cloud_spin = QDoubleSpinBox()
        self.cloud_spin.setRange(0, 100)
        self.cloud_spin.setValue(100)
        self.cloud_spin.setMaximumWidth(80)
        lay.addWidget(self.cloud_spin, 1, 1)

        lay.addWidget(QLabel("Proyecto:"), 1, 2)
        self.project_edit = QLineEdit()
        self.project_edit.setPlaceholderText("Nombre del proyecto (opcional)")
        lay.addWidget(self.project_edit, 1, 3, 1, 2)

        self.use_extent_cb = QCheckBox("Sólo en extensión visible del mapa")
        lay.addWidget(self.use_extent_cb, 1, 5)

        self.search_btn = QPushButton("Buscar")
        self.search_btn.setEnabled(False)
        self.search_btn.clicked.connect(self._on_search)
        lay.addWidget(self.search_btn, 0, 6, 2, 1)

        return grp

    # --- Results table ---
    def _build_results_table(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)

        self.result_count_lbl = QLabel("0 imágenes")
        lay.addWidget(self.result_count_lbl)

        self.table = QTableWidget()
        self.table.setColumnCount(len(RESULT_COLUMNS))
        self.table.setHorizontalHeaderLabels([c[1] for c in RESULT_COLUMNS])
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setSelectionMode(QTableWidget.SingleSelection)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.setSortingEnabled(True)
        self.table.horizontalHeader().setStretchLastSection(False)
        self.table.horizontalHeader().setSectionResizeMode(
            2, QHeaderView.Stretch)   # stretch "Escena" column
        self.table.verticalHeader().setVisible(False)
        self.table.doubleClicked.connect(self._on_table_double_click)
        self.table.itemSelectionChanged.connect(self._on_row_selected)

        # Hide id and file_path columns
        for i, (key, label, width) in enumerate(RESULT_COLUMNS):
            if width == 0:
                self.table.setColumnHidden(i, True)
            else:
                self.table.setColumnWidth(i, width)

        lay.addWidget(self.table)
        return w

    # --- Detail panel ---
    def _build_detail_panel(self) -> QGroupBox:
        grp = QGroupBox("Detalle de la imagen seleccionada")
        lay = QVBoxLayout(grp)
        self.detail_text = QTextEdit()
        self.detail_text.setReadOnly(True)
        self.detail_text.setMaximumHeight(120)
        fnt = QFont("Courier New", 9)
        self.detail_text.setFont(fnt)
        lay.addWidget(self.detail_text)
        return grp

    # --- Bottom buttons ---
    def _build_bottom_buttons(self) -> QHBoxLayout:
        lay = QHBoxLayout()

        self.load_footprints_btn = QPushButton("Cargar footprints en QGIS")
        self.load_footprints_btn.setEnabled(False)
        self.load_footprints_btn.setToolTip(
            "Agrega la capa vectorial de footprints desde PostGIS")
        self.load_footprints_btn.clicked.connect(self._on_load_footprints)
        lay.addWidget(self.load_footprints_btn)

        self.load_image_btn = QPushButton("Cargar imagen seleccionada")
        self.load_image_btn.setEnabled(False)
        self.load_image_btn.setToolTip("Carga el raster de la fila seleccionada (también con doble clic)")
        self.load_image_btn.clicked.connect(self._on_load_image)
        lay.addWidget(self.load_image_btn)

        lay.addStretch()

        self.summary_btn = QPushButton("Ver resumen")
        self.summary_btn.setEnabled(False)
        self.summary_btn.clicked.connect(self._on_show_summary)
        lay.addWidget(self.summary_btn)

        close_btn = QPushButton("Cerrar")
        close_btn.clicked.connect(self.close)
        lay.addWidget(close_btn)

        return lay

    # ------------------------------------------------------------------
    # Event handlers
    # ------------------------------------------------------------------
    def _on_connect(self) -> None:
        self._save_settings()
        self.db = DBConnection(
            host=self.host_edit.text().strip(),
            port=self.port_spin.value(),
            dbname=self.db_edit.text().strip(),
            user=self.user_edit.text().strip(),
            password=self.pass_edit.text(),
        )
        ok, msg = self.db.test()
        if ok:
            self.conn_status_lbl.setText(f"✔ {msg}")
            self.conn_status_lbl.setStyleSheet("color: green; font-weight: bold;")
            self.search_btn.setEnabled(True)
            self.load_footprints_btn.setEnabled(True)
            self.summary_btn.setEnabled(True)
            self.db.connect()
            self._populate_source_combo()
        else:
            self.conn_status_lbl.setText(f"✖ Error: {msg}")
            self.conn_status_lbl.setStyleSheet("color: red;")
            self.search_btn.setEnabled(False)
            self.load_footprints_btn.setEnabled(False)

    def _on_search(self) -> None:
        if not self.db or not self.db.is_connected:
            QMessageBox.warning(self, "Sin conexión", "Conecte primero a la base de datos.")
            return

        bbox_wkt = None
        if self.use_extent_cb.isChecked():
            ext = self.iface.mapCanvas().extent()
            bbox_wkt = (f"POLYGON(({ext.xMinimum()} {ext.yMinimum()}, "
                        f"{ext.xMaximum()} {ext.yMinimum()}, "
                        f"{ext.xMaximum()} {ext.yMaximum()}, "
                        f"{ext.xMinimum()} {ext.yMaximum()}, "
                        f"{ext.xMinimum()} {ext.yMinimum()}))")

        self._results = self.db.search_images(
            source=self.source_combo.currentText(),
            date_from=self.date_from.date().toString("yyyy-MM-dd"),
            date_to=self.date_to.date().toString("yyyy-MM-dd"),
            max_cloud=self.cloud_spin.value(),
            project=self.project_edit.text().strip() or None,
            bbox_wkt=bbox_wkt,
        )
        self._populate_table(self._results)

    def _on_table_double_click(self, index) -> None:
        self._load_selected_image()

    def _on_row_selected(self) -> None:
        selected = self.table.selectedItems()
        has_sel = bool(selected)
        self.load_image_btn.setEnabled(has_sel)
        if has_sel:
            self._show_detail(self._get_selected_id())

    def _on_load_image(self) -> None:
        self._load_selected_image()

    def _on_load_footprints(self) -> None:
        if not self.db:
            return
        self._load_footprint_layer()

    def _on_show_summary(self) -> None:
        if not self.db:
            return
        rows = self.db.get_summary()
        if not rows:
            QMessageBox.information(self, "Resumen", "La base de datos está vacía.")
            return
        lines = ["Fuente          | Escenas | Más antigua   | Más reciente  | Nubes prom.",
                 "-" * 70]
        for r in rows:
            lines.append(
                f"{r['source']:<16}| {r['total_scenes']:<8}| "
                f"{str(r.get('oldest_date','?')):<14}| "
                f"{str(r.get('newest_date','?')):<14}| "
                f"{r.get('avg_cloud_pct','?')} %"
            )
        QMessageBox.information(self, "Resumen del catálogo", "\n".join(lines))

    # ------------------------------------------------------------------
    # Core logic
    # ------------------------------------------------------------------
    def _load_selected_image(self) -> None:
        img_id = self._get_selected_id()
        if not img_id or not self.db:
            return

        img = self.db.get_image_by_id(img_id)
        if not img:
            QMessageBox.warning(self, "Error", "No se encontró la imagen en la BD.")
            return

        load_image_into_qgis(
            iface=self.iface,
            image_id=str(img["id"]),
            file_path=img["file_path"],
            source=img["source"],
            scene_id=img.get("scene_id"),
            acquisition_date=img.get("acquisition_date"),
        )

    def _load_footprint_layer(self, sql_filter: str = "") -> None:
        """Add the v_footprints_qgis PostGIS view as a vector layer."""
        uri = self.db.get_postgis_uri(
            layer_name="v_footprints_qgis",
            geometry_column="geom",
            key_column="id",
            sql_filter=sql_filter,
        )
        layer = QgsVectorLayer(uri, "Footprints – Imágenes Satelitales", "postgres")
        if not layer.isValid():
            QMessageBox.critical(
                self, "Error",
                "No se pudo cargar la capa de footprints desde PostGIS.\n"
                "Verifique la conexión y que la vista v_footprints_qgis exista.")
            return

        # Style by source using a color map
        self._apply_footprint_style(layer)

        # Add double-click action via QgsAction
        self._add_load_action(layer)

        QgsProject.instance().addMapLayer(layer)
        self.iface.messageBar().pushMessage(
            "Satellite Loader", "Footprints cargados correctamente.",
            level=Qgis.Success, duration=3)

    def _apply_footprint_style(self, layer: QgsVectorLayer) -> None:
        """Color-code footprints by image source."""
        from qgis.core import (
            QgsCategorizedSymbolRenderer, QgsRendererCategory,
            QgsFillSymbol,
        )
        source_colors = {
            "sentinel1":  ("#1a9850", 0.3),
            "sentinel2":  ("#4575b4", 0.3),
            "perusat1":   ("#d73027", 0.3),
            "drone":      ("#fc8d59", 0.4),
            "other":      ("#999999", 0.2),
        }
        categories = []
        for source, (hex_color, alpha) in source_colors.items():
            sym = QgsFillSymbol.createSimple({
                "color": hex_color,
                "outline_color": hex_color,
                "outline_width": "0.5",
                "style": "solid",
            })
            sym.setOpacity(alpha)
            cat = QgsRendererCategory(source, sym, source.capitalize())
            categories.append(cat)

        renderer = QgsCategorizedSymbolRenderer("source", categories)
        layer.setRenderer(renderer)
        layer.triggerRepaint()

    def _add_load_action(self, layer: QgsVectorLayer) -> None:
        """Add a QGIS layer action that loads the image when triggered."""
        from qgis.core import QgsAction, QgsActionManager

        # Python expression action — calls our plugin function via iface
        python_code = """
import sys
from qgis.utils import plugins

plugin = plugins.get('satellite_loader')
if plugin and plugin.dialog:
    dialog = plugin.dialog
    if dialog.db and dialog.db.is_connected:
        img_id = '[% "id" %]'
        img = dialog.db.get_image_by_id(img_id)
        if img:
            from satellite_loader.image_loader import load_image_into_qgis
            load_image_into_qgis(
                iface=dialog.iface,
                image_id=img_id,
                file_path=img['file_path'],
                source=img['source'],
                scene_id=img.get('scene_id'),
                acquisition_date=img.get('acquisition_date'),
            )
        else:
            iface.messageBar().pushMessage('Error', 'Imagen no encontrada en BD', level=2)
    else:
        iface.messageBar().pushMessage('Error', 'Conecte primero a la BD desde el plugin', level=2)
"""
        action = QgsAction(
            QgsAction.GenericPython,
            "Cargar imagen en QGIS",
            python_code,
            "",    # icon
            True,  # capture output
        )
        layer.actions().addAction(action)

    # ------------------------------------------------------------------
    # Table population
    # ------------------------------------------------------------------
    def _populate_table(self, rows: list[dict]) -> None:
        self.table.setSortingEnabled(False)
        self.table.setRowCount(len(rows))

        col_keys = [c[0] for c in RESULT_COLUMNS]
        for r_idx, row in enumerate(rows):
            for c_idx, key in enumerate(col_keys):
                val = row.get(key, "")
                item = QTableWidgetItem(str(val) if val is not None else "")
                item.setFlags(Qt.ItemIsSelectable | Qt.ItemIsEnabled)
                self.table.setItem(r_idx, c_idx, item)

        self.table.setSortingEnabled(True)
        self.result_count_lbl.setText(
            f"{len(rows)} imagen{'es' if len(rows) != 1 else ''} encontrada{'s' if len(rows) != 1 else ''}")

    def _get_selected_id(self) -> str | None:
        selected = self.table.selectedItems()
        if not selected:
            return None
        row = self.table.currentRow()
        id_item = self.table.item(row, 0)  # column 0 = id (hidden)
        return id_item.text() if id_item else None

    def _show_detail(self, img_id: str) -> None:
        if not self.db or not img_id:
            return
        img = self.db.get_image_by_id(img_id)
        if not img:
            return
        meta = img.pop("metadata", {}) or {}
        lines = [f"{k}: {v}" for k, v in img.items() if v is not None]
        if meta:
            lines.append(f"metadata: {json.dumps(meta, ensure_ascii=False, indent=2)}")
        self.detail_text.setPlainText("\n".join(lines))

    # ------------------------------------------------------------------
    # Source combo
    # ------------------------------------------------------------------
    def _populate_source_combo(self) -> None:
        if not self.db:
            return
        sources = self.db.get_sources()
        current = self.source_combo.currentText()
        self.source_combo.clear()
        self.source_combo.addItem("todas")
        self.source_combo.addItems(sources)
        idx = self.source_combo.findText(current)
        if idx >= 0:
            self.source_combo.setCurrentIndex(idx)

    # ------------------------------------------------------------------
    # Settings persistence
    # ------------------------------------------------------------------
    def _save_settings(self) -> None:
        s = QSettings()
        s.beginGroup(SETTINGS_KEY)
        s.setValue("host", self.host_edit.text())
        s.setValue("port", self.port_spin.value())
        s.setValue("dbname", self.db_edit.text())
        s.setValue("user", self.user_edit.text())
        s.setValue("save_pass", self.save_pass_cb.isChecked())
        if self.save_pass_cb.isChecked():
            s.setValue("password", self.pass_edit.text())
        else:
            s.remove("password")
        s.endGroup()

    def _load_settings(self) -> None:
        s = QSettings()
        s.beginGroup(SETTINGS_KEY)
        self.host_edit.setText(s.value("host", "localhost"))
        self.port_spin.setValue(int(s.value("port", 5432)))
        self.db_edit.setText(s.value("dbname", "satellite_imagery"))
        self.user_edit.setText(s.value("user", "postgres"))
        save = s.value("save_pass", False, type=bool)
        self.save_pass_cb.setChecked(save)
        if save:
            self.pass_edit.setText(s.value("password", ""))
        s.endGroup()
