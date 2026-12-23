"""
OpenFEA Geometry Panel
Handles STEP file import, CAD dimensions display, and B-Rep face list selection.
"""

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QGroupBox, QListWidget, QListWidgetItem, QFileDialog, QMessageBox
)
from PySide6.QtCore import Signal
from typing import Optional, Dict
from core.geometry.step_loader import GeometryModel, StepLoader


class GeometryPanel(QWidget):
    """Panel for importing STEP geometries and managing B-Rep face selections."""

    step_loaded = Signal(GeometryModel)
    selection_changed = Signal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(12)

        # File Import Group
        file_grp = QGroupBox("1. CAD / STEP Modeli İçe Aktar")
        file_layout = QVBoxLayout(file_grp)

        self.btn_load = QPushButton("📁 STEP Dosyası Aç (.step, .stp)")
        self.btn_load.clicked.connect(self._on_open_file)
        file_layout.addWidget(self.btn_load)

        self.lbl_file_name = QLabel("Yüklü Model: Yok")
        self.lbl_file_name.setStyleSheet("font-weight: 600; color: #60a5fa;")
        file_layout.addWidget(self.lbl_file_name)

        self.lbl_dimensions = QLabel("Boyutlar (X, Y, Z): -")
        self.lbl_dimensions.setStyleSheet("font-size: 12px; color: #9ca3af;")
        file_layout.addWidget(self.lbl_dimensions)

        layout.addWidget(file_grp)

        # Face List Group
        face_grp = QGroupBox("B-Rep Yüzey Listesi (Tıkla veya Listeden Seç)")
        face_layout = QVBoxLayout(face_grp)

        self.face_list = QListWidget()
        self.face_list.setSelectionMode(QListWidget.ExtendedSelection)
        self.face_list.itemSelectionChanged.connect(self._on_list_selection_changed)
        face_layout.addWidget(self.face_list)

        btn_row = QHBoxLayout()
        self.btn_clear_sel = QPushButton("Seçimi Temizle")
        self.btn_clear_sel.setObjectName("secondaryButton")
        self.btn_clear_sel.clicked.connect(self.clear_selection)
        btn_row.addWidget(self.btn_clear_sel)

        face_layout.addLayout(btn_row)
        layout.addWidget(face_grp)

        layout.addStretch()

        self.current_model: Optional[GeometryModel] = None

    def _on_open_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            "STEP Dosyası Seç",
            "",
            "CAD STEP Dosyaları (*.step *.stp);;Tüm Dosyalar (*.*)"
        )
        if path:
            self.load_step_path(path)

    def load_step_path(self, path: str):
        try:
            model = StepLoader.load_step(path, preview_mesh=True)
            self.current_model = model
            self.lbl_file_name.setText(f"Yüklü Model: {model.name}.step")

            bbox = model.bbox
            dx = bbox[3] - bbox[0]
            dy = bbox[4] - bbox[1]
            dz = bbox[5] - bbox[2]
            self.lbl_dimensions.setText(f"Boyutlar: {dx:.1f} × {dy:.1f} × {dz:.1f} mm")

            # Populate face list
            self.face_list.clear()
            for tag, f in model.faces.items():
                item = QListWidgetItem(f"Yüzey #{tag}  |  Alan: {f.area:.1f} mm²  |  Normal: ({f.normal[0]:.1f}, {f.normal[1]:.1f}, {f.normal[2]:.1f})")
                item.setData(1000, tag)
                self.face_list.addItem(item)

            self.step_loaded.emit(model)
        except Exception as e:
            QMessageBox.critical(self, "Hata", f"STEP dosyası açılamadı:\n{str(e)}")

    def _on_list_selection_changed(self):
        selected_tags = set()
        for item in self.face_list.selectedItems():
            tag = item.data(1000)
            if tag is not None:
                selected_tags.add(tag)
        self.selection_changed.emit(selected_tags)

    def select_face_by_tag(self, face_tag: int, toggle: bool = False):
        """Called when a face is picked from the 3D viewport."""
        for i in range(self.face_list.count()):
            item = self.face_list.item(i)
            if item.data(1000) == face_tag:
                if toggle:
                    item.setSelected(not item.isSelected())
                else:
                    self.face_list.clearSelection()
                    item.setSelected(True)
                self.face_list.scrollToItem(item)
                break

    def clear_selection(self):
        self.face_list.clearSelection()
        self.selection_changed.emit(set())
