"""
OpenFEA Main Window
Central GUI application orchestrating 3D PyVista viewport, workflow dock panels, and background solving.
"""

import os
import sys
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QDockWidget,
    QTabWidget, QToolBar, QStatusBar, QMessageBox, QLabel
)
from PySide6.QtGui import QAction, QIcon
from PySide6.QtCore import Qt

from app.styles import DARK_THEME_QSS
from app.viewport import ViewportWidget
from app.panels.geometry_panel import GeometryPanel
from app.panels.mesh_panel import MeshPanel
from app.panels.bc_panel import BoundaryConditionsPanel
from app.panels.material_panel import MaterialPanel
from app.panels.solve_panel import SolvePanel
from app.panels.results_panel import ResultsPanel
from app.panels.report_panel import ReportPanel

from core.geometry.step_loader import GeometryModel
from core.meshing.gmsh_wrapper import MeshData
from core.results.postprocessing import AnalysisResult
from core.fem.pipeline import StaticAnalysisPipeline
from core.fem.adaptive_loop import AdaptiveMeshLoop
from core.fem.solvers import SolverSettings
from app.worker import WorkerThread


class MainWindow(QMainWindow):
    """Primary application window for OpenFEA Studio."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("OpenFEA Studio - Offline Sonlu Elemanlar Mukavemet Analizi (Windows 64-bit)")
        self.resize(1366, 850)
        self.setStyleSheet(DARK_THEME_QSS)

        # Central 3D Viewport
        self.viewport = ViewportWidget(self)
        self.setCentralWidget(self.viewport)

        # Connect viewport picking signals
        self.viewport.face_picked.connect(self._on_face_picked)
        self.viewport.probe_picked.connect(self._on_probe_picked)

        # Left Dock Widget containing all panels in a tabbed workflow
        self.dock = QDockWidget("FEA Analiz İş Akışı", self)
        self.dock.setAllowedAreas(Qt.LeftDockWidgetArea | Qt.RightDockWidgetArea)

        self.tabs = QTabWidget()
        self.tabs.setTabPosition(QTabWidget.West)

        # Panels
        self.geom_panel = GeometryPanel()
        self.mesh_panel = MeshPanel()
        self.bc_panel = BoundaryConditionsPanel()
        self.mat_panel = MaterialPanel()
        self.solve_panel = SolvePanel()
        self.results_panel = ResultsPanel()
        self.report_panel = ReportPanel()

        self.tabs.addTab(self.geom_panel, "1. Geometri")
        self.tabs.addTab(self.mesh_panel, "2. Mesh")
        self.tabs.addTab(self.bc_panel, "3. Sınır Koşulları")
        self.tabs.addTab(self.mat_panel, "4. Malzeme")
        self.tabs.addTab(self.solve_panel, "5. Çözücü")
        self.tabs.addTab(self.results_panel, "6. Sonuçlar")
        self.tabs.addTab(self.report_panel, "7. Raporlama")

        self.dock.setWidget(self.tabs)
        self.addDockWidget(Qt.LeftDockWidgetArea, self.dock)

        # Status Bar
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_bar.showMessage("Sistem hazır. Lütfen bir STEP dosyası içe aktarınız.")

        # ToolBar
        self._create_toolbar()

        # Connect internal panel signals
        self._connect_signals()

        # Application state
        self.current_step_path: Optional[str] = None
        self.geometry_model: Optional[GeometryModel] = None
        self.mesh_data: Optional[MeshData] = None
        self.analysis_result: Optional[AnalysisResult] = None
        self.worker: Optional[WorkerThread] = None

    def _create_toolbar(self):
        toolbar = QToolBar("Ana Araç Çubuğu", self)
        toolbar.setMovable(False)
        self.addToolBar(toolbar)

        act_open = QAction("📁 STEP Aç", self)
        act_open.triggered.connect(self.geom_panel._on_open_file)
        toolbar.addAction(act_open)

        act_mesh = QAction("⚙️ Mesh Üret", self)
        act_mesh.triggered.connect(self.mesh_panel._start_meshing)
        toolbar.addAction(act_mesh)

        act_solve = QAction("🚀 Analizi Çöz", self)
        act_solve.triggered.connect(self._trigger_solve)
        toolbar.addAction(act_solve)

        toolbar.addSeparator()

        act_view_cad = QAction("📐 CAD Modu", self)
        act_view_cad.triggered.connect(self._switch_to_cad_mode)
        toolbar.addAction(act_view_cad)

        act_view_mesh = QAction("🕸️ Mesh Modu", self)
        act_view_mesh.triggered.connect(self._switch_to_mesh_mode)
        toolbar.addAction(act_view_mesh)

        act_view_res = QAction("🌈 Sonuç Modu", self)
        act_view_res.triggered.connect(self._switch_to_results_mode)
        toolbar.addAction(act_view_res)

        toolbar.addSeparator()

        act_reset_cam = QAction("🎥 Kamerayı Sıfırla", self)
        act_reset_cam.triggered.connect(self.viewport.plotter.reset_camera)
        toolbar.addAction(act_reset_cam)

    def _connect_signals(self):
        # Geometry panel
        self.geom_panel.step_loaded.connect(self._on_step_loaded)
        self.geom_panel.selection_changed.connect(self._on_face_selection_changed)

        # Mesh panel
        self.mesh_panel.mesh_generated.connect(self._on_mesh_generated)

        # Solve panel button
        self.solve_panel.btn_solve.clicked.connect(self._trigger_solve)

        # Results panel
        self.results_panel.render_params_changed.connect(self._on_render_params_changed)

    def _on_step_loaded(self, model: GeometryModel):
        self.geometry_model = model
        self.current_step_path = model.filepath
        self.mesh_panel.set_step_path(model.filepath)
        self.viewport.set_mode("geometry")
        self.viewport.load_geometry(model)
        self.status_bar.showMessage(f"STEP Modeli Yüklendi: {model.name}. Toplam Yüzey Sayısı: {len(model.faces)}")
        self.tabs.setCurrentWidget(self.geom_panel)

    def _on_face_selection_changed(self, face_tags: set):
        self.viewport.set_selected_faces(face_tags)
        self.bc_panel.set_selected_faces(face_tags)

    def _on_face_picked(self, face_tag: int):
        # Synchronize viewport click with geometry panel list
        self.geom_panel.select_face_by_tag(face_tag, toggle=False)

    def _on_probe_picked(self, probe_data: dict):
        self.results_panel.update_probe_display(probe_data)
        self.status_bar.showMessage(
            f"Prob Seçimi - Düğüm #{probe_data['node_id']} | "
            f"von Mises: {probe_data['von_mises']:.2f} MPa | "
            f"Deplasman: {probe_data['disp']:.4f} mm | "
            f"Emniyet Katsayısı: {probe_data['fos']:.2f}"
        )

    def _on_mesh_generated(self, mesh: MeshData):
        self.mesh_data = mesh
        self.viewport.set_mode("mesh")
        self.viewport.show_mesh(mesh)
        self.status_bar.showMessage(f"Mesh Üretimi Tamamlandı: {len(mesh.nodes):,} Düğüm, {len(mesh.elements):,} Eleman ({mesh.element_type}).")

    def _switch_to_cad_mode(self):
        if self.geometry_model:
            self.viewport.set_mode("geometry")
            self.viewport.load_geometry(self.geometry_model)
            self.status_bar.showMessage("CAD B-Rep Geometri Moduna geçildi.")

    def _switch_to_mesh_mode(self):
        if self.mesh_data:
            self.viewport.set_mode("mesh")
            self.viewport.show_mesh(self.mesh_data)
            self.status_bar.showMessage("Sonlu Elemanlar Ağı (Mesh) Moduna geçildi.")

    def _switch_to_results_mode(self):
        if self.analysis_result:
            self.viewport.set_mode("results")
            self.results_panel._emit_params()
            self.status_bar.showMessage("FEA Mukavemet Sonuçları Moduna geçildi.")

    def _on_render_params_changed(self, field_name: str, warp_factor: float, cmap: str, clip_axis: Optional[str], clip_percent: float):
        if self.analysis_result:
            self.viewport.set_mode("results")
            self.viewport.show_results(
                result=self.analysis_result,
                field_name=field_name,
                warp_factor=warp_factor,
                cmap=cmap,
                clip_axis=clip_axis,
                clip_percent=clip_percent,
            )

    def _trigger_solve(self):
        """Validates inputs and launches either single static pipeline or adaptive loop in worker thread."""
        if not self.current_step_path:
            QMessageBox.warning(self, "Eksik Girdi", "Lütfen önce bir STEP modeli yükleyiniz.")
            self.tabs.setCurrentWidget(self.geom_panel)
            return

        if len(self.bc_panel.boundary_conditions) == 0:
            QMessageBox.warning(
                self,
                "Eksik Sınır Koşulu",
                "Modelde hiçbir mesnet (sabitleme) tanımlanmadı!\n"
                "Statik analiz için rijit cisim hareketini önleyecek en az bir mesnet gereklidir."
            )
            self.tabs.setCurrentWidget(self.bc_panel)
            return

        if len(self.bc_panel.surface_forces) == 0 and len(self.bc_panel.surface_pressures) == 0 and not self.bc_panel.chk_gravity.isChecked():
            QMessageBox.warning(
                self,
                "Eksik Yük",
                "Modelde hiçbir kuvvet veya basınç yükü tanımlanmadı!\n"
                "Lütfen en az bir yüzeye kuvvet, basınç veya yerçekimi uygulayınız."
            )
            self.tabs.setCurrentWidget(self.bc_panel)
            return

        material = self.mat_panel.get_material()
        bcs = list(self.bc_panel.boundary_conditions)
        forces = list(self.bc_panel.surface_forces)
        pressures = list(self.bc_panel.surface_pressures)
        gravity = self.bc_panel.get_gravity_load()

        self.solve_panel.btn_solve.setEnabled(False)
        self.solve_panel.btn_cancel.setEnabled(True)
        self.solve_panel.progress_bar.setVisible(True)
        self.solve_panel.progress_bar.setRange(0, 0)
        self.solve_panel.lbl_status.setText("Durum: Analiz başlatılıyor...")
        self.solve_panel.lbl_singularity_alert.setVisible(False)

        is_adaptive = self.solve_panel.chk_adaptive.isChecked()

        if is_adaptive:
            tol_pct = self.solve_panel.spn_adapt_tol.value()
            max_it = self.solve_panel.spn_adapt_max.value()
            metric = self.solve_panel.cmb_metric.currentText()
            mesh_opts = self.mesh_panel.get_mesh_options()

            self.worker = WorkerThread(
                AdaptiveMeshLoop.run_adaptive_loop,
                step_path=self.current_step_path,
                material=material,
                boundary_conditions=bcs,
                surface_forces=forces,
                surface_pressures=pressures,
                gravity=gravity,
                initial_preset=mesh_opts.preset if mesh_opts.preset != "Özel" else "Kaba",
                element_type=mesh_opts.element_type,
                tolerance_pct=tol_pct,
                max_iterations=max_it,
                stopping_metric=metric,
            )
            self.worker.step_signal.connect(self._on_adaptive_step_received)
        else:
            method_str = "Direct" if "Doğrudan" in self.solve_panel.cmb_method.currentText() else "PCG"
            precond_str = "Jacobi" if "Jacobi" in self.solve_panel.cmb_precond.currentText() else ("ILU" if "ILU" in self.solve_panel.cmb_precond.currentText() else "None")
            solver_settings = SolverSettings(
                method=method_str,
                tolerance=self.solve_panel.spn_tol.value(),
                max_iterations=self.solve_panel.spn_max_iter.value(),
                preconditioner=precond_str,
            )
            mesh_opts = self.mesh_panel.get_mesh_options()

            pcg_residuals = []

            def pcg_cb(it, res):
                pcg_residuals.append(res)
                if it % 5 == 0 or res < solver_settings.tolerance:
                    self.worker.progress_signal.emit(f"PCG İterasyon: {it} (Rezidü: {res:.2e})", 0.6)

            self.worker = WorkerThread(
                StaticAnalysisPipeline.run,
                step_path=self.current_step_path,
                material=material,
                boundary_conditions=bcs,
                surface_forces=forces,
                surface_pressures=pressures,
                gravity=gravity,
                mesh_options=mesh_opts,
                solver_settings=solver_settings,
                solver_cb=pcg_cb,
            )

        self.worker.progress_signal.connect(self._on_solve_progress)
        self.worker.finished_signal.connect(self._on_solve_finished)
        self.worker.error_signal.connect(self._on_solve_error)
        self.worker.start()

    def _on_solve_progress(self, msg: str, val: float):
        self.solve_panel.lbl_status.setText(f"Durum: {msg}")
        self.status_bar.showMessage(msg)

    def _on_adaptive_step_received(self, step_obj):
        self.solve_panel.lbl_status.setText(
            f"Adaptif Adım {step_obj.iteration}: Düğüm={step_obj.num_nodes}, Maks. Gerilme={step_obj.max_von_mises:.1f} MPa"
        )

    def _on_solve_finished(self, output):
        self.solve_panel.btn_solve.setEnabled(True)
        self.solve_panel.btn_cancel.setEnabled(False)
        self.solve_panel.progress_bar.setVisible(False)

        adaptive_report = None
        if len(output) == 3:
            res, mesh, adaptive_report = output
        else:
            res, mesh = output

        self.analysis_result = res
        self.mesh_data = mesh

        # Update Results Panel
        self.results_panel.set_result(res)

        # Update Report Panel
        model_name = self.geometry_model.name if self.geometry_model else "Model"
        self.report_panel.set_data(
            model_name=model_name,
            material=self.mat_panel.get_material(),
            result=res,
            mesh=mesh,
            adaptive_report=adaptive_report,
        )

        # Update Plots
        if adaptive_report:
            self.solve_panel.plot_adaptive_steps(adaptive_report.steps)
            if adaptive_report.singularity_detected:
                self.solve_panel.lbl_singularity_alert.setText(
                    "⚠️ DİKKAT: Gerilme Tekilliği (Singularity) Tespit Edildi!\n"
                    "Keskin iç köşe veya mesnet sınırında yerel gerilme tekdüze artış gösterdi. "
                    "Toplam deformasyon enerjisi ve sehim yakınsamıştır. Değerlendirmede %95 persentil gerilme esas alınmalıdır."
                )
                self.solve_panel.lbl_singularity_alert.setVisible(True)
        else:
            if res.solver_info.residual_history:
                self.solve_panel.plot_pcg_residuals(res.solver_info.residual_history)

        # Automatically display results
        self.tabs.setCurrentWidget(self.results_panel)
        self._switch_to_results_mode()

        eq = res.equilibrium
        self.solve_panel.lbl_status.setText(f"Durum: Çözüm tamamlandı! (Maks. von Mises: {res.max_von_mises:.2f} MPa, Maks. Sehim: {res.max_disp:.4f} mm)")
        self.status_bar.showMessage(
            f"Analiz Tamamlandı! Maks. Gerilme: {res.max_von_mises:.2f} MPa, Maks. Sehim: {res.max_disp:.4f} mm | Denge Hatası: %{eq.error_percent:.4f}"
        )

    def _on_solve_error(self, err_msg: str):
        self.solve_panel.btn_solve.setEnabled(True)
        self.solve_panel.btn_cancel.setEnabled(False)
        self.solve_panel.progress_bar.setVisible(False)
        self.solve_panel.lbl_status.setText("Durum: Hata oluştu.")
        QMessageBox.critical(self, "Analiz Çözücü Hatası", f"Analiz çözümü sırasında hata oluştu:\n{err_msg}")

    def closeEvent(self, event):
        try:
            self.viewport.plotter.close()
        except Exception:
            pass
        event.accept()
