"""
OpenFEA Results Display & Postprocessing Panel
Controls field selection, deformed shape scaling, clipping planes, and displays equilibrium checks.
"""

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QGroupBox, QComboBox, QSlider, QFrame
)
from PySide6.QtCore import Signal, Qt
from typing import Optional

from core.results.postprocessing import AnalysisResult


class ResultsPanel(QWidget):
    """Panel for visualizing contours, scaling deformations, clipping, and querying points."""

    render_params_changed = Signal(str, float, str, object, float)
    # field_name, warp_factor, cmap, clip_axis, clip_percent

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(12)

        # Result Field Selection Group
        grp_field = QGroupBox("6. Sonuç ve Gerilme Alanı")
        f_layout = QVBoxLayout(grp_field)

        r_f = QHBoxLayout()
        r_f.addWidget(QLabel("Görüntülenen Alan:"))
        self.cmb_field = QComboBox()
        self.cmb_field.addItems([
            "von Mises Gerilmesi (MPa)",
            "Toplam Yer Değiştirme - Sehim (mm)",
            "Ux (X Doğrultusunda Deplasman)",
            "Uy (Y Doğrultusunda Deplasman)",
            "Uz (Z Doğrultusunda Deplasman)",
            "Maks. Asal Gerilme S1 (MPa)",
            "Min. Asal Gerilme S3 (MPa)",
            "Emniyet Katsayısı (FOS)",
        ])
        self.cmb_field.currentIndexChanged.connect(self._emit_params)
        r_f.addWidget(self.cmb_field)
        f_layout.addLayout(r_f)

        r_cmap = QHBoxLayout()
        r_cmap.addWidget(QLabel("Renk Haritası:"))
        self.cmb_cmap = QComboBox()
        self.cmb_cmap.addItems(["turbo", "jet", "viridis", "coolwarm", "plasma"])
        self.cmb_cmap.currentTextChanged.connect(self._emit_params)
        r_cmap.addWidget(self.cmb_cmap)
        f_layout.addLayout(r_cmap)

        # Deformed shape slider
        r_warp = QVBoxLayout()
        w_head = QHBoxLayout()
        w_head.addWidget(QLabel("Deformasyon Ölçek Çarpanı:"))
        self.lbl_warp_val = QLabel("0.0x (Orijinal Şekil)")
        self.lbl_warp_val.setStyleSheet("color: #60a5fa; font-weight: 600;")
        w_head.addWidget(self.lbl_warp_val)
        r_warp.addLayout(w_head)

        self.slider_warp = QSlider(Qt.Horizontal)
        self.slider_warp.setRange(0, 100)
        self.slider_warp.setValue(0)
        self.slider_warp.valueChanged.connect(self._on_warp_changed)
        r_warp.addWidget(self.slider_warp)
        f_layout.addLayout(r_warp)

        # Dynamic Clipping
        r_clip = QVBoxLayout()
        c_head = QHBoxLayout()
        c_head.addWidget(QLabel("Kesit Düzlemi (Clip Plane):"))
        self.cmb_clip_axis = QComboBox()
        self.cmb_clip_axis.addItems(["Yok", "X Ekseni", "Y Ekseni", "Z Ekseni"])
        self.cmb_clip_axis.currentTextChanged.connect(self._emit_params)
        c_head.addWidget(self.cmb_clip_axis)
        r_clip.addLayout(c_head)

        self.slider_clip = QSlider(Qt.Horizontal)
        self.slider_clip.setRange(0, 100)
        self.slider_clip.setValue(50)
        self.slider_clip.valueChanged.connect(self._emit_params)
        r_clip.addWidget(self.slider_clip)
        f_layout.addLayout(r_clip)

        layout.addWidget(grp_field)

        # Equilibrium Check Card Group
        grp_eq = QGroupBox("Otomatik Statik Denge Kontrolü")
        eq_layout = QVBoxLayout(grp_eq)

        self.lbl_eq_loads = QLabel("Uygulanan Yük: -")
        eq_layout.addWidget(self.lbl_eq_loads)

        self.lbl_eq_reactions = QLabel("Mesnet Reaksiyonu: -")
        eq_layout.addWidget(self.lbl_eq_reactions)

        self.lbl_eq_status = QLabel("Denge Durumu: Bekleniyor")
        self.lbl_eq_status.setStyleSheet("font-weight: 700;")
        eq_layout.addWidget(self.lbl_eq_status)

        layout.addWidget(grp_eq)

        # Probe Query Group
        grp_probe = QGroupBox("Noktasal Değer Sorgulama (Prob)")
        pr_layout = QVBoxLayout(grp_probe)
        self.lbl_probe = QLabel("3B modelde herhangi bir noktaya tıklayarak yerel gerilme ve deplasmanı sorgulayabilirsiniz.")
        self.lbl_probe.setWordWrap(True)
        self.lbl_probe.setStyleSheet("color: #9ca3af; font-size: 12px;")
        pr_layout.addWidget(self.lbl_probe)
        layout.addWidget(grp_probe)

        layout.addStretch()

        self.current_result: Optional[AnalysisResult] = None

    def set_result(self, result: AnalysisResult):
        self.current_result = result
        eq = result.equilibrium

        self.lbl_eq_loads.setText(f"Toplam Yük F: ({eq.sum_fx_applied:,.1f}, {eq.sum_fy_applied:,.1f}, {eq.sum_fz_applied:,.1f}) N")
        self.lbl_eq_reactions.setText(f"Toplam Reaksiyon R: ({eq.sum_rx:,.1f}, {eq.sum_ry:,.1f}, {eq.sum_rz:,.1f}) N")

        if eq.is_balanced:
            self.lbl_eq_status.setText(f"✅ DENGEDE (Hata: %{eq.error_percent:.4f} < %0.1)")
            self.lbl_eq_status.setStyleSheet("color: #22c55e; font-weight: 700;")
        else:
            self.lbl_eq_status.setText(f"⚠️ DENGE DIŞI (Hata: %{eq.error_percent:.2f})")
            self.lbl_eq_status.setStyleSheet("color: #ef4444; font-weight: 700;")

        self._emit_params()

    def update_probe_display(self, p_data: dict):
        coords = p_data['coords']
        self.lbl_probe.setText(
            f"Düğüm #{p_data['node_id']}\n"
            f"Konum: ({coords[0]:.1f}, {coords[1]:.1f}, {coords[2]:.1f}) mm\n"
            f"von Mises: {p_data['von_mises']:.2f} MPa\n"
            f"Deplasman: {p_data['disp']:.4f} mm\n"
            f"Emniyet Katsayısı: {p_data['fos']:.2f}"
        )

    def _on_warp_changed(self, val: int):
        if val == 0:
            self.lbl_warp_val.setText("0.0x (Orijinal Şekil)")
        else:
            self.lbl_warp_val.setText(f"{val}x Büyütme")
        self._emit_params()

    def _emit_params(self):
        f_idx = self.cmb_field.currentIndex()
        field_keys = ["von_mises", "u_mag", "ux", "uy", "uz", "s1", "s3", "fos"]
        f_name = field_keys[f_idx]
        warp_val = float(self.slider_warp.value())
        cmap_name = self.cmb_cmap.currentText()

        clip_text = self.cmb_clip_axis.currentText()
        clip_axis = None
        if "X" in clip_text:
            clip_axis = "X"
        elif "Y" in clip_text:
            clip_axis = "Y"
        elif "Z" in clip_text:
            clip_axis = "Z"

        clip_pct = float(self.slider_clip.value())
        self.render_params_changed.emit(f_name, warp_val, cmap_name, clip_axis, clip_pct)
