"""
OpenFEA Material Configuration Panel
Provides standard engineering materials and custom property inputs (E, nu, rho, Sy, Su).
"""

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QGroupBox, QComboBox, QDoubleSpinBox
)
from PySide6.QtCore import Signal
from core.fem.materials import Material, MATERIAL_LIBRARY


class MaterialPanel(QWidget):
    """Panel for selecting preset materials or defining custom constitutive properties."""

    material_changed = Signal(Material)

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(12)

        grp = QGroupBox("3. Malzeme Tanımı ve Özellikleri")
        g_layout = QVBoxLayout(grp)

        # Preset Selector
        r_mat = QHBoxLayout()
        r_mat.addWidget(QLabel("Malzeme Kütüphanesi:"))
        self.cmb_mat = QComboBox()
        self.cmb_mat.addItems(list(MATERIAL_LIBRARY.keys()) + ["Özel Malzeme Tanımı..."])
        self.cmb_mat.currentTextChanged.connect(self._on_material_selected)
        r_mat.addWidget(self.cmb_mat)
        g_layout.addLayout(r_mat)

        # E
        r_e = QHBoxLayout()
        r_e.addWidget(QLabel("Elastisite Modülü E (MPa):"))
        self.spn_e = QDoubleSpinBox()
        self.spn_e.setRange(100.0, 2e6)
        self.spn_e.setValue(210000.0)
        self.spn_e.setSingleStep(1000.0)
        r_e.addWidget(self.spn_e)
        g_layout.addLayout(r_e)

        # Poisson
        r_nu = QHBoxLayout()
        r_nu.addWidget(QLabel("Poisson Oranı ν:"))
        self.spn_nu = QDoubleSpinBox()
        self.spn_nu.setRange(0.01, 0.49)
        self.spn_nu.setValue(0.30)
        self.spn_nu.setSingleStep(0.01)
        r_nu.addWidget(self.spn_nu)
        g_layout.addLayout(r_nu)

        # Density
        r_rho = QHBoxLayout()
        r_rho.addWidget(QLabel("Özkütle ρ (ton/mm³):"))
        self.spn_rho = QDoubleSpinBox()
        self.spn_rho.setDecimals(10)
        self.spn_rho.setRange(1e-12, 1e-4)
        self.spn_rho.setValue(7.85e-9)
        r_rho.addWidget(self.spn_rho)
        g_layout.addLayout(r_rho)

        # Yield Strength
        r_sy = QHBoxLayout()
        r_sy.addWidget(QLabel("Akma Dayanımı Sy (MPa):"))
        self.spn_sy = QDoubleSpinBox()
        self.spn_sy.setRange(1.0, 5000.0)
        self.spn_sy.setValue(250.0)
        r_sy.addWidget(self.spn_sy)
        g_layout.addLayout(r_sy)

        # Tensile Strength
        r_su = QHBoxLayout()
        r_su.addWidget(QLabel("Çekme Dayanımı Su (MPa):"))
        self.spn_su = QDoubleSpinBox()
        self.spn_su.setRange(1.0, 5000.0)
        self.spn_su.setValue(400.0)
        r_su.addWidget(self.spn_su)
        g_layout.addLayout(r_su)

        # Calculated G
        self.lbl_shear_mod = QLabel("Hesaplanan Kayma Modülü G: 80,769 MPa")
        self.lbl_shear_mod.setStyleSheet("font-size: 12px; color: #9ca3af;")
        g_layout.addWidget(self.lbl_shear_mod)

        layout.addWidget(grp)
        layout.addStretch()

        self._on_material_selected(self.cmb_mat.currentText())

    def _on_material_selected(self, name: str):
        if name in MATERIAL_LIBRARY:
            m = MATERIAL_LIBRARY[name]
            self.spn_e.setValue(m.E)
            self.spn_nu.setValue(m.nu)
            self.spn_rho.setValue(m.rho)
            self.spn_sy.setValue(m.yield_strength)
            self.spn_su.setValue(m.tensile_strength)
            self.lbl_shear_mod.setText(f"Hesaplanan Kayma Modülü G: {m.G:,.0f} MPa")
            self.material_changed.emit(m)

    def get_material(self) -> Material:
        name = self.cmb_mat.currentText()
        return Material(
            name=name if name != "Özel Malzeme Tanımı..." else "Özel Malzeme",
            E=self.spn_e.value(),
            nu=self.spn_nu.value(),
            rho=self.spn_rho.value(),
            yield_strength=self.spn_sy.value(),
            tensile_strength=self.spn_su.value(),
        )
