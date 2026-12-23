"""
OpenFEA Boundary Conditions & Loads Panel
Enables defining fixed/sliding/symmetry supports, surface vector forces, and normal pressure.
"""

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QGroupBox, QComboBox, QDoubleSpinBox, QCheckBox, QListWidget, QListWidgetItem,
    QTabWidget, QMessageBox
)
from PySide6.QtCore import Signal
from typing import List, Set, Optional

from core.fem.boundary_conditions import BoundaryCondition
from core.fem.loads import SurfaceForceLoad, SurfacePressureLoad, GravityLoad


class BoundaryConditionsPanel(QWidget):
    """Panel for configuring supports and applied mechanical loads."""

    bcs_changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(12)

        # Selected Faces Indicator
        self.lbl_selected_faces = QLabel("3B Görünümden Seçili Yüzey: Yok")
        self.lbl_selected_faces.setStyleSheet("font-weight: 700; color: #f59e0b;")
        layout.addWidget(self.lbl_selected_faces)

        # Tabs for Support vs Load
        tabs = QTabWidget()

        # TAB 1: SUPPORTS
        tab_sup = QWidget()
        sup_layout = QVBoxLayout(tab_sup)

        r_type = QHBoxLayout()
        r_type.addWidget(QLabel("Mesnet Türü:"))
        self.cmb_sup_type = QComboBox()
        self.cmb_sup_type.addItems([
            "Tam Ankastre (3 DOF Sabit)",
            "Seçmeli Serbestlik (Ux/Uy/Uz)",
            "Kayıcı Mesnet (Normal Serbest)",
            "Simetri Mesnedi",
        ])
        self.cmb_sup_type.currentTextChanged.connect(self._on_sup_type_changed)
        r_type.addWidget(self.cmb_sup_type)
        sup_layout.addLayout(r_type)

        self.grp_dof = QGroupBox("Kilitlenecek Serbestlik Dereceleri")
        dof_layout = QHBoxLayout(self.grp_dof)
        self.chk_ux = QCheckBox("Ux (X Serbestliği)")
        self.chk_ux.setChecked(True)
        self.chk_uy = QCheckBox("Uy (Y Serbestliği)")
        self.chk_uy.setChecked(True)
        self.chk_uz = QCheckBox("Uz (Z Serbestliği)")
        self.chk_uz.setChecked(True)
        dof_layout.addWidget(self.chk_ux)
        dof_layout.addWidget(self.chk_uy)
        dof_layout.addWidget(self.chk_uz)
        sup_layout.addWidget(self.grp_dof)
        self.grp_dof.setEnabled(False)

        self.btn_add_support = QPushButton("➕ Seçili Yüzeye Mesnet Ekle")
        self.btn_add_support.clicked.connect(self._add_support)
        sup_layout.addWidget(self.btn_add_support)
        sup_layout.addStretch()
        tabs.addTab(tab_sup, "Mesnetler (Sabitleme)")

        # TAB 2: LOADS
        tab_load = QWidget()
        load_layout = QVBoxLayout(tab_load)

        r_ltype = QHBoxLayout()
        r_ltype.addWidget(QLabel("Yük Türü:"))
        self.cmb_load_type = QComboBox()
        self.cmb_load_type.addItems([
            "Yüzeye Toplam Kuvvet Vektörü (N)",
            "Yüzeye Normal Basınç (MPa)",
        ])
        self.cmb_load_type.currentTextChanged.connect(self._on_load_type_changed)
        r_ltype.addWidget(self.cmb_load_type)
        load_layout.addLayout(r_ltype)

        # Force inputs
        self.grp_force = QGroupBox("Kuvvet Bileşenleri [N]")
        f_layout = QVBoxLayout(self.grp_force)

        r_fx = QHBoxLayout()
        r_fx.addWidget(QLabel("Fx (N):"))
        self.spn_fx = QDoubleSpinBox()
        self.spn_fx.setRange(-1e9, 1e9)
        self.spn_fx.setValue(0.0)
        r_fx.addWidget(self.spn_fx)
        f_layout.addLayout(r_fx)

        r_fy = QHBoxLayout()
        r_fy.addWidget(QLabel("Fy (N):"))
        self.spn_fy = QDoubleSpinBox()
        self.spn_fy.setRange(-1e9, 1e9)
        self.spn_fy.setValue(-1000.0)
        r_fy.addWidget(self.spn_fy)
        f_layout.addLayout(r_fy)

        r_fz = QHBoxLayout()
        r_fz.addWidget(QLabel("Fz (N):"))
        self.spn_fz = QDoubleSpinBox()
        self.spn_fz.setRange(-1e9, 1e9)
        self.spn_fz.setValue(0.0)
        r_fz.addWidget(self.spn_fz)
        f_layout.addLayout(r_fz)

        load_layout.addWidget(self.grp_force)

        # Pressure inputs
        self.grp_pressure = QGroupBox("Yüzey Normal Basıncı [MPa]")
        p_layout = QHBoxLayout(self.grp_pressure)
        p_layout.addWidget(QLabel("Basınç p (MPa):"))
        self.spn_pressure = QDoubleSpinBox()
        self.spn_pressure.setRange(0.0, 10000.0)
        self.spn_pressure.setValue(1.0)
        p_layout.addWidget(self.spn_pressure)
        load_layout.addWidget(self.grp_pressure)
        self.grp_pressure.setVisible(False)

        # Gravity
        self.chk_gravity = QCheckBox("Standart Yerçekimi Ekle (g = -9810 mm/s²)")
        load_layout.addWidget(self.chk_gravity)

        self.btn_add_load = QPushButton("➕ Seçili Yüzeye Yük Ekle")
        self.btn_add_load.clicked.connect(self._add_load)
        load_layout.addWidget(self.btn_add_load)
        load_layout.addStretch()
        tabs.addTab(tab_load, "Yükler (Kuvvet / Basınç)")

        layout.addWidget(tabs)

        # Defined Conditions List Group
        list_grp = QGroupBox("Tanımlı Sınır Koşulları ve Yükler")
        list_layout = QVBoxLayout(list_grp)

        self.bc_list_widget = QListWidget()
        list_layout.addWidget(self.bc_list_widget)

        self.btn_delete_bc = QPushButton("🗑️ Seçili Koşulu Sil")
        self.btn_delete_bc.setObjectName("dangerButton")
        self.btn_delete_bc.clicked.connect(self._delete_selected)
        list_layout.addWidget(self.btn_delete_bc)

        layout.addWidget(list_grp)

        # Internal collections
        self.selected_face_tags: Set[int] = set()
        self.boundary_conditions: List[BoundaryCondition] = []
        self.surface_forces: List[SurfaceForceLoad] = []
        self.surface_pressures: List[SurfacePressureLoad] = []

    def set_selected_faces(self, face_tags: Set[int]):
        self.selected_face_tags = set(face_tags)
        if len(self.selected_face_tags) == 0:
            self.lbl_selected_faces.setText("3B Görünümden Seçili Yüzey: Yok")
        else:
            tags_str = ", ".join(f"#{t}" for t in sorted(self.selected_face_tags))
            self.lbl_selected_faces.setText(f"Seçili Yüzeyler: {tags_str}")

    def _on_sup_type_changed(self, text: str):
        self.grp_dof.setEnabled("Seçmeli" in text)
        if "Ankastre" in text:
            self.chk_ux.setChecked(True)
            self.chk_uy.setChecked(True)
            self.chk_uz.setChecked(True)
        elif "Kayıcı" in text or "Simetri" in text:
            self.chk_ux.setChecked(True)
            self.chk_uy.setChecked(False)
            self.chk_uz.setChecked(False)

    def _on_load_type_changed(self, text: str):
        is_force = "Kuvvet" in text
        self.grp_force.setVisible(is_force)
        self.grp_pressure.setVisible(not is_force)

    def _add_support(self):
        if len(self.selected_face_tags) == 0:
            QMessageBox.warning(self, "Uyarı", "Lütfen önce 3B ekrandan veya listeden en az bir yüzey seçiniz.")
            return

        text = self.cmb_sup_type.currentText()
        bc_type = "Fixed" if "Ankastre" in text else "Selective"

        for f_tag in sorted(self.selected_face_tags):
            bc = BoundaryCondition(
                face_tag=f_tag,
                name=f"Mesnet (Yüzey #{f_tag})",
                bc_type=bc_type,
                fix_ux=self.chk_ux.isChecked(),
                fix_uy=self.chk_uy.isChecked(),
                fix_uz=self.chk_uz.isChecked(),
            )
            self.boundary_conditions.append(bc)
            item = QListWidgetItem(f"🔒 [Mesnet] Yüzey #{f_tag}: {bc_type} (Ux={bc.fix_ux}, Uy={bc.fix_uy}, Uz={bc.fix_uz})")
            item.setData(1001, ("bc", len(self.boundary_conditions) - 1))
            self.bc_list_widget.addItem(item)

        self.bcs_changed.emit()

    def _add_load(self):
        if len(self.selected_face_tags) == 0:
            QMessageBox.warning(self, "Uyarı", "Lütfen önce 3B ekrandan veya listeden en az bir yüzey seçiniz.")
            return

        is_force = "Kuvvet" in self.cmb_load_type.currentText()
        for f_tag in sorted(self.selected_face_tags):
            if is_force:
                fx = self.spn_fx.value()
                fy = self.spn_fy.value()
                fz = self.spn_fz.value()
                f_load = SurfaceForceLoad(face_tag=f_tag, fx=fx, fy=fy, fz=fz)
                self.surface_forces.append(f_load)
                item = QListWidgetItem(f"⬇️ [Kuvvet] Yüzey #{f_tag}: F=({fx:.0f}, {fy:.0f}, {fz:.0f}) N")
                item.setData(1001, ("force", len(self.surface_forces) - 1))
                self.bc_list_widget.addItem(item)
            else:
                p_val = self.spn_pressure.value()
                p_load = SurfacePressureLoad(face_tag=f_tag, pressure=p_val)
                self.surface_pressures.append(p_load)
                item = QListWidgetItem(f"🗜️ [Basınç] Yüzey #{f_tag}: p={p_val:.2f} MPa")
                item.setData(1001, ("pressure", len(self.surface_pressures) - 1))
                self.bc_list_widget.addItem(item)

        self.bcs_changed.emit()

    def _delete_selected(self):
        row = self.bc_list_widget.currentRow()
        if row < 0:
            return
        item = self.bc_list_widget.takeItem(row)
        kind, idx = item.data(1001)

        # Clear and rebuild list
        if kind == "bc":
            self.boundary_conditions.pop(idx)
        elif kind == "force":
            self.surface_forces.pop(idx)
        elif kind == "pressure":
            self.surface_pressures.pop(idx)

        self._refresh_list_items()
        self.bcs_changed.emit()

    def _refresh_list_items(self):
        self.bc_list_widget.clear()
        for i, bc in enumerate(self.boundary_conditions):
            item = QListWidgetItem(f"🔒 [Mesnet] Yüzey #{bc.face_tag}: {bc.bc_type} (Ux={bc.fix_ux}, Uy={bc.fix_uy}, Uz={bc.fix_uz})")
            item.setData(1001, ("bc", i))
            self.bc_list_widget.addItem(item)
        for i, f in enumerate(self.surface_forces):
            item = QListWidgetItem(f"⬇️ [Kuvvet] Yüzey #{f.face_tag}: F=({f.fx:.0f}, {f.fy:.0f}, {f.fz:.0f}) N")
            item.setData(1001, ("force", i))
            self.bc_list_widget.addItem(item)
        for i, p in enumerate(self.surface_pressures):
            item = QListWidgetItem(f"🗜️ [Basınç] Yüzey #{p.face_tag}: p={p.pressure:.2f} MPa")
            item.setData(1001, ("pressure", i))
            self.bc_list_widget.addItem(item)

    def get_gravity_load(self) -> Optional[GravityLoad]:
        if self.chk_gravity.isChecked():
            return GravityLoad(gx=0.0, gy=-9810.0, gz=0.0)
        return None
