"""
OpenFEA Mesh Settings & Generation Panel
Controls mesh presets, element orders, custom refinement, and displays quality reports.
"""

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QGroupBox, QComboBox, QDoubleSpinBox, QSpinBox, QProgressBar, QMessageBox
)
from PySide6.QtCore import Signal
from typing import Optional

from core.meshing.gmsh_wrapper import GmshMeshGenerator, MeshOptions, MeshData
from app.worker import WorkerThread


class MeshPanel(QWidget):
    """Panel for mesh parameters, asynchronous generation, and quality reporting."""

    mesh_generated = Signal(MeshData)

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(12)

        # Settings Group
        settings_grp = QGroupBox("2. Sonlu Elemanlar Ağı (Mesh) Ayarları")
        s_layout = QVBoxLayout(settings_grp)

        # Preset
        row1 = QHBoxLayout()
        row1.addWidget(QLabel("Detay Seviyesi:"))
        self.cmb_preset = QComboBox()
        self.cmb_preset.addItems(["Kaba", "Orta", "İnce", "Çok İnce", "Özel"])
        self.cmb_preset.setCurrentText("Orta")
        self.cmb_preset.currentTextChanged.connect(self._on_preset_changed)
        row1.addWidget(self.cmb_preset)
        s_layout.addLayout(row1)

        # Element Type
        row2 = QHBoxLayout()
        row2.addWidget(QLabel("Eleman Türü:"))
        self.cmb_elem_type = QComboBox()
        self.cmb_elem_type.addItems([
            "Tetra10 (2. Derece Katı - Önerilen)",
            "Tetra4 (1. Derece Katı)",
            "Hex8 (Hekzahedral Recombine)",
            "Shell_Tri3 (Yüzey/Kabuk Üçgen)",
            "Shell_Quad4 (Yüzey/Kabuk Dörtgen)",
        ])
        row2.addWidget(self.cmb_elem_type)
        s_layout.addLayout(row2)

        # Custom controls (hidden unless "Özel" is selected)
        self.grp_custom = QGroupBox("Özel Boyutlandırma Parametreleri")
        c_layout = QVBoxLayout(self.grp_custom)

        r_min = QHBoxLayout()
        r_min.addWidget(QLabel("Min. Eleman Boyutu (mm):"))
        self.spn_min_size = QDoubleSpinBox()
        self.spn_min_size.setRange(0.01, 1000.0)
        self.spn_min_size.setValue(1.0)
        r_min.addWidget(self.spn_min_size)
        c_layout.addLayout(r_min)

        r_max = QHBoxLayout()
        r_max.addWidget(QLabel("Maks. Eleman Boyutu (mm):"))
        self.spn_max_size = QDoubleSpinBox()
        self.spn_max_size.setRange(0.01, 1000.0)
        self.spn_max_size.setValue(5.0)
        r_max.addWidget(self.spn_max_size)
        c_layout.addLayout(r_max)

        r_curv = QHBoxLayout()
        r_curv.addWidget(QLabel("Eğrilik İnceltmesi (Daire başına):"))
        self.spn_curv = QSpinBox()
        self.spn_curv.setRange(8, 72)
        self.spn_curv.setValue(24)
        r_curv.addWidget(self.spn_curv)
        c_layout.addLayout(r_curv)

        self.grp_custom.setVisible(False)
        s_layout.addWidget(self.grp_custom)

        # Generate & Cancel Buttons
        btn_layout = QHBoxLayout()
        self.btn_generate = QPushButton("⚙️ Mesh Üret")
        self.btn_generate.clicked.connect(self._start_meshing)
        btn_layout.addWidget(self.btn_generate)

        self.btn_cancel = QPushButton("İptal")
        self.btn_cancel.setObjectName("dangerButton")
        self.btn_cancel.setEnabled(False)
        self.btn_cancel.clicked.connect(self._cancel_meshing)
        btn_layout.addWidget(self.btn_cancel)
        s_layout.addLayout(btn_layout)

        # Progress bar
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        s_layout.addWidget(self.progress_bar)

        layout.addWidget(settings_grp)

        # Quality Report Group
        self.grp_quality = QGroupBox("Mesh Kalite Raporu")
        q_layout = QVBoxLayout(self.grp_quality)

        self.lbl_nodes_elems = QLabel("Düğüm Sayısı: -  |  Eleman Sayısı: -")
        q_layout.addWidget(self.lbl_nodes_elems)

        self.lbl_sicn = QLabel("Min. SICN Kalitesi: - (İdeal: 1.0)")
        q_layout.addWidget(self.lbl_sicn)

        self.lbl_ar = QLabel("Maks. En-Boy Oranı (Aspect Ratio): -")
        q_layout.addWidget(self.lbl_ar)

        self.lbl_status = QLabel("Kalite Durumu: -")
        self.lbl_status.setStyleSheet("font-weight: 600;")
        q_layout.addWidget(self.lbl_status)

        layout.addWidget(self.grp_quality)
        layout.addStretch()

        self.current_step_path: Optional[str] = None
        self.worker: Optional[WorkerThread] = None

    def set_step_path(self, path: str):
        self.current_step_path = path

    def _on_preset_changed(self, text: str):
        self.grp_custom.setVisible(text == "Özel")

    def get_mesh_options(self) -> MeshOptions:
        preset = self.cmb_preset.currentText()
        text_elem = self.cmb_elem_type.currentText()
        if "Tetra10" in text_elem:
            elem_type = "Tetra10"
        elif "Tetra4" in text_elem:
            elem_type = "Tetra4"
        elif "Hex8" in text_elem:
            elem_type = "Hex8"
        elif "Tri3" in text_elem:
            elem_type = "Shell_Tri3"
        elif "Quad4" in text_elem:
            elem_type = "Shell_Quad4"
        else:
            elem_type = "Tetra10"

        opts = MeshOptions(preset=preset, element_type=elem_type)
        if preset == "Özel":
            opts.min_size = self.spn_min_size.value()
            opts.max_size = self.spn_max_size.value()
            opts.curvature_elements = self.spn_curv.value()
        return opts

    def _start_meshing(self):
        if not self.current_step_path:
            QMessageBox.warning(self, "Uyarı", "Lütfen önce bir STEP dosyası yükleyiniz.")
            return

        opts = self.get_mesh_options()
        self.btn_generate.setEnabled(False)
        self.btn_cancel.setEnabled(True)
        self.progress_bar.setVisible(True)
        self.progress_bar.setRange(0, 0)  # indeterminate pulse

        self.worker = WorkerThread(GmshMeshGenerator.generate_mesh, self.current_step_path, opts)
        self.worker.finished_signal.connect(self._on_mesh_finished)
        self.worker.error_signal.connect(self._on_mesh_error)
        self.worker.start()

    def _cancel_meshing(self):
        if self.worker and self.worker.isRunning():
            self.worker.cancel()
            self.worker.terminate()
            self._reset_ui()
            QMessageBox.information(self, "Bilgi", "Mesh üretimi iptal edildi.")

    def _on_mesh_finished(self, mesh: MeshData):
        self._reset_ui()
        # Update Quality Labels
        self.lbl_nodes_elems.setText(f"Düğüm Sayısı: {len(mesh.nodes):,}  |  Eleman Sayısı: {len(mesh.elements):,}")
        q = mesh.quality
        if q:
            self.lbl_sicn.setText(f"Min. SICN Kalitesi: {q.min_sicn:.3f}  (Ort: {q.avg_sicn:.3f})")
            self.lbl_ar.setText(f"Maks. En-Boy Oranı: {q.max_aspect_ratio:.2f}  (Ort: {q.avg_aspect_ratio:.2f})")
            color_map = {
                "Mükemmel": "#22c55e",
                "İyi": "#3b82f6",
                "Kabul Edilebilir": "#f59e0b",
                "Kötü": "#ef4444",
            }
            c = color_map.get(q.quality_status, "#e2e8f0")
            self.lbl_status.setText(f"Kalite Durumu: {q.quality_status}")
            self.lbl_status.setStyleSheet(f"font-weight: 700; color: {c};")

            if q.num_bad_elements > 0 and q.warning_message:
                QMessageBox.warning(self, "Mesh Kalite Uyarısı", q.warning_message)

        self.mesh_generated.emit(mesh)

    def _on_mesh_error(self, err_msg: str):
        self._reset_ui()
        QMessageBox.critical(self, "Mesh Hatası", f"Mesh üretimi sırasında bir hata oluştu:\n{err_msg}")

    def _reset_ui(self):
        self.btn_generate.setEnabled(True)
        self.btn_cancel.setEnabled(False)
        self.progress_bar.setVisible(False)
