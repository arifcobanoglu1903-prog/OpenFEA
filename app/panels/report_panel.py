"""
OpenFEA Report & Data Export Panel
Handles generating HTML/PDF summary reports, CSV exports, and ParaView VTU files.
"""

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QPushButton, QLabel, QGroupBox, QFileDialog, QMessageBox
)
import webbrowser
import os
from typing import Optional

from core.results.postprocessing import AnalysisResult
from core.meshing.gmsh_wrapper import MeshData
from core.fem.materials import Material
from core.fem.error_estimator import AdaptiveConvergenceReport
from core.report.html_report import HtmlReportGenerator
from core.report.csv_exporter import CsvExporter
from core.report.vtu_exporter import VtuExporter


class ReportPanel(QWidget):
    """Panel for exporting engineering reports, CSV datasets, and VTU visualization grids."""

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(14)

        grp_exp = QGroupBox("7. Raporlama ve Dışa Aktarma")
        e_layout = QVBoxLayout(grp_exp)

        # HTML / PDF
        self.btn_html = QPushButton("📄 HTML / PDF Analiz Raporu Oluştur")
        self.btn_html.setStyleSheet("padding: 8px; font-weight: 600;")
        self.btn_html.clicked.connect(self._export_html)
        e_layout.addWidget(self.btn_html)

        lbl_html_info = QLabel("Girdiler, mesh kalitesi, statik denge tablosu ve sonuç özetlerini içeren profesyonel rapor.")
        lbl_html_info.setWordWrap(True)
        lbl_html_info.setStyleSheet("color: #9ca3af; font-size: 11px; margin-bottom: 8px;")
        e_layout.addWidget(lbl_html_info)

        # CSV
        self.btn_csv = QPushButton("📊 Düğüm Sonuçlarını CSV Olarak Aktar (.csv)")
        self.btn_csv.setObjectName("secondaryButton")
        self.btn_csv.clicked.connect(self._export_csv)
        e_layout.addWidget(self.btn_csv)

        lbl_csv_info = QLabel("Her düğümün koordinatları, deplasmanları, gerilmeleri ve reaksiyon kuvvetleri tablosu.")
        lbl_csv_info.setWordWrap(True)
        lbl_csv_info.setStyleSheet("color: #9ca3af; font-size: 11px; margin-bottom: 8px;")
        e_layout.addWidget(lbl_csv_info)

        # VTU / ParaView
        self.btn_vtu = QPushButton("🔬 ParaView İçin 3B Ağ Dosyası Aktar (.vtu)")
        self.btn_vtu.setObjectName("secondaryButton")
        self.btn_vtu.clicked.connect(self._export_vtu)
        e_layout.addWidget(self.btn_vtu)

        lbl_vtu_info = QLabel("ParaView veya VTK uyumlu görselleştiriciler için tam 3B hacim ağı ve alan verileri.")
        lbl_vtu_info.setWordWrap(True)
        lbl_vtu_info.setStyleSheet("color: #9ca3af; font-size: 11px;")
        e_layout.addWidget(lbl_vtu_info)

        layout.addWidget(grp_exp)
        layout.addStretch()

        self.current_result: Optional[AnalysisResult] = None
        self.current_mesh: Optional[MeshData] = None
        self.current_material: Optional[Material] = None
        self.current_adaptive_report: Optional[AdaptiveConvergenceReport] = None
        self.model_name = "Model"

    def set_data(
        self,
        model_name: str,
        material: Material,
        result: AnalysisResult,
        mesh: MeshData,
        adaptive_report: Optional[AdaptiveConvergenceReport] = None,
    ):
        self.model_name = model_name
        self.current_material = material
        self.current_result = result
        self.current_mesh = mesh
        self.current_adaptive_report = adaptive_report

    def _export_html(self):
        if not self.current_result:
            QMessageBox.warning(self, "Uyarı", "Henüz tamamlanmış bir analiz sonucu bulunmuyor.")
            return

        default_name = f"{self.model_name}_Rapor.html"
        path, _ = QFileDialog.getSaveFileName(self, "HTML Raporunu Kaydet", default_name, "HTML Dosyaları (*.html)")
        if path:
            HtmlReportGenerator.generate_report(
                filepath=path,
                model_name=self.model_name,
                material=self.current_material,
                result=self.current_result,
                mesh=self.current_mesh,
                adaptive_report=self.current_adaptive_report,
            )
            webbrowser.open(os.path.abspath(path))
            QMessageBox.information(self, "Başarılı", f"Rapor başarıyla oluşturuldu ve tarayıcıda açıldı:\n{path}")

    def _export_csv(self):
        if not self.current_result:
            QMessageBox.warning(self, "Uyarı", "Henüz tamamlanmış bir analiz sonucu bulunmuyor.")
            return

        default_name = f"{self.model_name}_Nodals.csv"
        path, _ = QFileDialog.getSaveFileName(self, "CSV Dosyasını Kaydet", default_name, "CSV Dosyaları (*.csv)")
        if path:
            CsvExporter.export_nodal_results(path, self.current_result)
            QMessageBox.information(self, "Başarılı", f"Düğüm sonuçları başarıyla CSV formatında kaydedildi:\n{path}")

    def _export_vtu(self):
        if not self.current_result:
            QMessageBox.warning(self, "Uyarı", "Henüz tamamlanmış bir analiz sonucu bulunmuyor.")
            return

        default_name = f"{self.model_name}_Results.vtu"
        path, _ = QFileDialog.getSaveFileName(self, "VTU Dosyasını Kaydet", default_name, "ParaView VTU (*.vtu)")
        if path:
            VtuExporter.export_vtu(path, self.current_result)
            QMessageBox.information(self, "Başarılı", f"ParaView 3B sonuç dosyası başarıyla kaydedildi:\n{path}")
