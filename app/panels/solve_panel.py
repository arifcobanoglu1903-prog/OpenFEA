"""
OpenFEA Solver & Convergence Panel
Manages Direct vs PCG solvers, h-adaptive refinement loops, and live convergence plots with singularity alerts.
"""

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QGroupBox, QComboBox, QDoubleSpinBox, QSpinBox, QCheckBox, QProgressBar,
    QMessageBox
)
from PySide6.QtCore import Signal
from typing import Optional, List, Dict, Any
import numpy as np

from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure

from core.fem.solvers import SolverSettings
from core.fem.adaptive_loop import AdaptiveMeshLoop
from core.fem.pipeline import StaticAnalysisPipeline
from core.results.postprocessing import AnalysisResult
from core.meshing.gmsh_wrapper import MeshData
from core.fem.materials import Material
from core.fem.boundary_conditions import BoundaryCondition
from core.fem.loads import SurfaceForceLoad, SurfacePressureLoad, GravityLoad
from app.worker import WorkerThread


class SolvePanel(QWidget):
    """Panel for configuring solvers, triggering analysis, and viewing live convergence plots."""

    analysis_finished = Signal(object, object, object)  # (AnalysisResult, MeshData, report)

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(12)

        # Solver Settings Group
        grp_solv = QGroupBox("4. Lineer Çözücü Ayarları")
        s_layout = QVBoxLayout(grp_solv)

        r_method = QHBoxLayout()
        r_method.addWidget(QLabel("Çözücü Yöntemi:"))
        self.cmb_method = QComboBox()
        self.cmb_method.addItems([
            "Doğrudan Çözücü (Direct spsolve / Cholesky)",
            "Önkoşullandırılmış Eşlenik Gradyan (PCG)",
        ])
        self.cmb_method.currentTextChanged.connect(self._on_method_changed)
        r_method.addWidget(self.cmb_method)
        s_layout.addLayout(r_method)

        # PCG specific inputs
        self.grp_pcg = QGroupBox("PCG İterasyon Parametreleri")
        pcg_layout = QVBoxLayout(self.grp_pcg)

        r_tol = QHBoxLayout()
        r_tol.addWidget(QLabel("Rezidü Toleransı:"))
        self.spn_tol = QDoubleSpinBox()
        self.spn_tol.setDecimals(10)
        self.spn_tol.setRange(1e-15, 1e-2)
        self.spn_tol.setValue(1e-8)
        r_tol.addWidget(self.spn_tol)
        pcg_layout.addLayout(r_tol)

        r_maxit = QHBoxLayout()
        r_maxit.addWidget(QLabel("Maks. İterasyon:"))
        self.spn_max_iter = QSpinBox()
        self.spn_max_iter.setRange(10, 50000)
        self.spn_max_iter.setValue(2000)
        r_maxit.addWidget(self.spn_max_iter)
        pcg_layout.addLayout(r_maxit)

        r_pre = QHBoxLayout()
        r_pre.addWidget(QLabel("Önkoşullayıcı (Preconditioner):"))
        self.cmb_precond = QComboBox()
        self.cmb_precond.addItems(["Jacobi (Köşegen Ölçekleme)", "ILU (Incomplete LU)", "Yok (Standart CG)"])
        r_pre.addWidget(self.cmb_precond)
        pcg_layout.addLayout(r_pre)

        s_layout.addWidget(self.grp_pcg)
        self.grp_pcg.setVisible(False)
        layout.addWidget(grp_solv)

        # Adaptive Refinement Loop Group
        grp_adapt = QGroupBox("5. Çok Katmanlı h-Uyarlamalı (Adaptive) Mesh Yakınsama")
        a_layout = QVBoxLayout(grp_adapt)

        self.chk_adaptive = QCheckBox("Adaptif Mesh Yakınsama Döngüsünü Etkinleştir")
        self.chk_adaptive.toggled.connect(self._on_adaptive_toggled)
        a_layout.addWidget(self.chk_adaptive)

        self.grp_adapt_params = QWidget()
        ap_layout = QVBoxLayout(self.grp_adapt_params)
        ap_layout.setContentsMargins(0, 0, 0, 0)

        r_atol = QHBoxLayout()
        r_atol.addWidget(QLabel("Hedef Bağıl Tolerans (%):"))
        self.spn_adapt_tol = QDoubleSpinBox()
        self.spn_adapt_tol.setRange(0.1, 20.0)
        self.spn_adapt_tol.setValue(2.0)
        r_atol.addWidget(self.spn_adapt_tol)
        ap_layout.addLayout(r_atol)

        r_aiter = QHBoxLayout()
        r_aiter.addWidget(QLabel("Maks. Adaptif Adım:"))
        self.spn_adapt_max = QSpinBox()
        self.spn_adapt_max.setRange(2, 6)
        self.spn_adapt_max.setValue(3)
        r_aiter.addWidget(self.spn_adapt_max)
        ap_layout.addLayout(r_aiter)

        r_metric = QHBoxLayout()
        r_metric.addWidget(QLabel("Durdurma Kriteri:"))
        self.cmb_metric = QComboBox()
        self.cmb_metric.addItems(["Deplasman", "Enerji", "von Mises", "Tümü"])
        r_metric.addWidget(self.cmb_metric)
        ap_layout.addLayout(r_metric)

        a_layout.addWidget(self.grp_adapt_params)
        self.grp_adapt_params.setVisible(False)
        layout.addWidget(grp_adapt)

        # Action Buttons
        btn_layout = QHBoxLayout()
        self.btn_solve = QPushButton("🚀 Analizi Başlat (Çöz)")
        self.btn_solve.setStyleSheet("padding: 10px; font-size: 14px;")
        self.btn_solve.clicked.connect(self._start_solve)
        btn_layout.addWidget(self.btn_solve)

        self.btn_cancel = QPushButton("İptal")
        self.btn_cancel.setObjectName("dangerButton")
        self.btn_cancel.setEnabled(False)
        self.btn_cancel.clicked.connect(self._cancel_solve)
        btn_layout.addWidget(self.btn_cancel)
        layout.addLayout(btn_layout)

        # Progress bar & status
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        layout.addWidget(self.progress_bar)

        self.lbl_status = QLabel("Durum: Hazır")
        self.lbl_status.setStyleSheet("color: #9ca3af; font-size: 12px;")
        layout.addWidget(self.lbl_status)

        # Singularity Warning Alert Box
        self.lbl_singularity_alert = QLabel("")
        self.lbl_singularity_alert.setWordWrap(True)
        self.lbl_singularity_alert.setStyleSheet("""
            background-color: #78350f;
            color: #fef3c7;
            border-left: 4px solid #f59e0b;
            padding: 8px 12px;
            border-radius: 4px;
            font-size: 12px;
            font-weight: 600;
        """)
        self.lbl_singularity_alert.setVisible(False)
        layout.addWidget(self.lbl_singularity_alert)

        # Embedded Live Convergence Matplotlib Canvas
        self.figure = Figure(figsize=(4, 2.8), facecolor="#18181f")
        self.canvas = FigureCanvasQTAgg(self.figure)
        self.ax = self.figure.add_subplot(111)
        self._setup_plot_axes("Yakınsama Grafiği (Log Rezidü / Bağıl Değişim)")
        layout.addWidget(self.canvas)

        self.worker: Optional[WorkerThread] = None

    def _setup_plot_axes(self, title: str):
        self.ax.clear()
        self.ax.set_facecolor("#111827")
        self.ax.tick_params(colors="#9ca3af", labelsize=9)
        for spine in self.ax.spines.values():
            spine.set_color("#374151")
        self.ax.set_title(title, color="#e0e0e6", fontsize=10, pad=8)
        self.ax.set_xlabel("İterasyon / Adım", color="#9ca3af", fontsize=9)
        self.ax.set_ylabel("Hata / Rezidü", color="#9ca3af", fontsize=9)
        self.figure.tight_layout()
        self.canvas.draw()

    def _on_method_changed(self, text: str):
        self.grp_pcg.setVisible("PCG" in text)

    def _on_adaptive_toggled(self, checked: bool):
        self.grp_adapt_params.setVisible(checked)

    def _start_solve(self):
        # We will connect inputs from main window
        pass

    def _cancel_solve(self):
        if self.worker and self.worker.isRunning():
            self.worker.cancel()
            self.worker.terminate()
            self.btn_solve.setEnabled(True)
            self.btn_cancel.setEnabled(False)
            self.progress_bar.setVisible(False)
            self.lbl_status.setText("Durum: Kullanıcı tarafından iptal edildi.")

    def plot_pcg_residuals(self, residuals: List[float]):
        """Plots PCG linear convergence history in semi-log scale."""
        self._setup_plot_axes("PCG Lineer Rezidü Yakınsaması (Log Ölçek)")
        x = np.arange(1, len(residuals) + 1)
        y = np.maximum(np.array(residuals), 1e-16)
        self.ax.semilogy(x, y, color="#3b82f6", linewidth=1.8, marker="o", markersize=3)
        self.ax.axhline(self.spn_tol.value(), color="#ef4444", linestyle="--", linewidth=1, label="Hedef Tol")
        self.ax.grid(True, which="both", color="#1f2937", linestyle=":")
        self.ax.legend(facecolor="#18181f", edgecolor="#374151", labelcolor="#e0e0e0", fontsize=8)
        self.figure.tight_layout()
        self.canvas.draw()

    def plot_adaptive_steps(self, steps: List[Any]):
        """Plots adaptive refinement iterations (relative displacement and energy change)."""
        self._setup_plot_axes("Adaptif Mesh Yakınsama Grafiği")
        iters = [s.iteration for s in steps]
        disp_changes = [s.delta_disp_pct for s in steps]
        energy_changes = [s.delta_energy_pct for s in steps]

        self.ax.plot(iters, disp_changes, color="#3b82f6", marker="s", label="Δ Sehim (%)")
        self.ax.plot(iters, energy_changes, color="#10b981", marker="^", label="Δ Enerji (%)")
        self.ax.axhline(self.spn_adapt_tol.value(), color="#ef4444", linestyle="--", label="Hedef Tolerans (%)")
        self.ax.grid(True, color="#1f2937", linestyle=":")
        self.ax.legend(facecolor="#18181f", edgecolor="#374151", labelcolor="#e0e0e0", fontsize=8)
        self.figure.tight_layout()
        self.canvas.draw()
