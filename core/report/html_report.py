"""
OpenFEA Professional Engineering HTML Report Generator
Generates self-contained, print-ready HTML reports with embedded CSS styling and data tables.
"""

import os
from datetime import datetime
from typing import Optional, Dict, Any

from core.results.postprocessing import AnalysisResult
from core.fem.materials import Material
from core.meshing.gmsh_wrapper import MeshData
from core.fem.error_estimator import AdaptiveConvergenceReport


class HtmlReportGenerator:
    """Generates complete FEA static analysis engineering reports in HTML."""

    @classmethod
    def generate_report(
        cls,
        filepath: str,
        model_name: str,
        material: Material,
        result: AnalysisResult,
        mesh: MeshData,
        adaptive_report: Optional[AdaptiveConvergenceReport] = None,
        notes: str = "",
    ) -> str:
        os.makedirs(os.path.dirname(os.path.abspath(filepath)), exist_ok=True)
        now_str = datetime.now().strftime("%d.%m.%Y %H:%M:%S")

        eq = result.equilibrium
        q = mesh.quality
        min_sicn_str = f"{q.min_sicn:.3f}" if q else "-"
        max_ar_str = f"{q.max_aspect_ratio:.2f}" if q else "-"
        q_status_str = q.quality_status if q else "Geçerli"

        # Adaptive table HTML
        adaptive_html = ""
        if adaptive_report and len(adaptive_report.steps) > 1:
            rows = ""
            for s in adaptive_report.steps:
                rows += f"""
                <tr>
                    <td>{s.iteration}</td>
                    <td>{s.num_nodes}</td>
                    <td>{s.num_elements}</td>
                    <td>{s.max_disp:.4f} mm</td>
                    <td>{s.delta_disp_pct:.2f}%</td>
                    <td>{s.max_von_mises:.1f} MPa</td>
                    <td>{s.p95_von_mises:.1f} MPa</td>
                    <td>{s.strain_energy:.2f} N·mm</td>
                    <td><span class="badge {'badge-success' if s.is_converged else 'badge-info'}">{'Yakınsadı' if s.is_converged else 'Devam'}</span></td>
                </tr>
                """
            sing_warning = ""
            if adaptive_report.singularity_detected:
                sing_warning = """
                <div class="alert alert-warning">
                    <strong>⚠️ Gerilme Tekilliği Uyarısı:</strong> Yerel köşe/mesnet tekilliği tespit edildi. 
                    Maksimum gerilme yerine toplam enerji ve %95 persentil gerilme yakınsama kriteri olarak doğrulanmıştır.
                </div>
                """
            adaptive_html = f"""
            <div class="section">
                <h2>5. h-Uyarlamalı (Adaptive) Mesh Yakınsama Geçmişi</h2>
                {sing_warning}
                <table>
                    <thead>
                        <tr>
                            <th>Adım</th>
                            <th>Düğümler</th>
                            <th>Elemanlar</th>
                            <th>Maks. Sehim</th>
                            <th>Δ Sehim</th>
                            <th>Maks. Gerilme</th>
                            <th>%95 Gerilme</th>
                            <th>Şekil Değ. Enerjisi</th>
                            <th>Durum</th>
                        </tr>
                    </thead>
                    <tbody>
                        {rows}
                    </tbody>
                </table>
                <p><strong>Özet:</strong> {adaptive_report.summary_message}</p>
            </div>
            """

        html_content = f"""<!DOCTYPE html>
<html lang="tr">
<head>
    <meta charset="UTF-8">
    <title>OpenFEA Statik Mukavemet Analiz Raporu - {model_name}</title>
    <style>
        body {{
            font-family: 'Segoe UI', -apple-system, BlinkMacSystemFont, Roboto, Helvetica, Arial, sans-serif;
            color: #2c3e50;
            background-color: #f8fafc;
            margin: 0;
            padding: 24px;
            line-height: 1.6;
        }}
        .container {{
            max-width: 960px;
            margin: 0 auto;
            background: #ffffff;
            padding: 40px;
            border-radius: 8px;
            box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.1), 0 2px 4px -1px rgba(0, 0, 0, 0.06);
        }}
        .header {{
            border-bottom: 2px solid #3b82f6;
            padding-bottom: 16px;
            margin-bottom: 24px;
            display: flex;
            justify-content: space-between;
            align-items: center;
        }}
        .header h1 {{
            margin: 0;
            color: #1e3a8a;
            font-size: 24px;
        }}
        .header .meta {{
            text-align: right;
            font-size: 13px;
            color: #64748b;
        }}
        .section {{
            margin-bottom: 28px;
        }}
        h2 {{
            color: #1e40af;
            font-size: 18px;
            border-left: 4px solid #3b82f6;
            padding-left: 10px;
            margin-top: 0;
            margin-bottom: 14px;
        }}
        table {{
            width: 100%;
            border-collapse: collapse;
            margin-bottom: 16px;
            font-size: 14px;
        }}
        th, td {{
            padding: 10px 12px;
            text-align: left;
            border-bottom: 1px solid #e2e8f0;
        }}
        th {{
            background-color: #f1f5f9;
            color: #475569;
            font-weight: 600;
        }}
        tr:hover {{
            background-color: #f8fafc;
        }}
        .badge {{
            display: inline-block;
            padding: 4px 8px;
            border-radius: 4px;
            font-size: 12px;
            font-weight: 600;
        }}
        .badge-success {{
            background-color: #dcfce7;
            color: #15803d;
        }}
        .badge-danger {{
            background-color: #fee2e2;
            color: #b91c1c;
        }}
        .badge-info {{
            background-color: #e0f2fe;
            color: #0369a1;
        }}
        .alert {{
            padding: 12px 16px;
            border-radius: 6px;
            margin-bottom: 16px;
            font-size: 14px;
        }}
        .alert-warning {{
            background-color: #fef3c7;
            border-left: 4px solid #f59e0b;
            color: #92400e;
        }}
        .card-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 16px;
            margin-bottom: 20px;
        }}
        .card {{
            background: #f8fafc;
            border: 1px solid #e2e8f0;
            border-radius: 6px;
            padding: 14px;
        }}
        .card-label {{
            font-size: 12px;
            color: #64748b;
            margin-bottom: 4px;
        }}
        .card-val {{
            font-size: 20px;
            font-weight: 700;
            color: #0f172a;
        }}
        .card-val.highlight {{
            color: #2563eb;
        }}
        .footer {{
            border-top: 1px solid #e2e8f0;
            padding-top: 16px;
            margin-top: 32px;
            font-size: 12px;
            color: #94a3b8;
            text-align: center;
        }}
        @media print {{
            body {{
                background-color: #ffffff;
                padding: 0;
            }}
            .container {{
                box-shadow: none;
                padding: 0;
            }}
        }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <div>
                <h1>OpenFEA Mühendislik Mukavemet Analiz Raporu</h1>
                <div style="font-size: 14px; color: #475569; margin-top: 4px;">Model: <strong>{model_name}</strong></div>
            </div>
            <div class="meta">
                <div>Rapor Tarihi: {now_str}</div>
                <div>Birim Sistemi: <strong>mm, N, MPa, ton/mm³</strong></div>
                <div>Yazılım: OpenFEA v1.0.0 (Offline)</div>
            </div>
        </div>

        <div class="section">
            <h2>1. Analiz Özeti ve Temel Sonuçlar</h2>
            <div class="card-grid">
                <div class="card">
                    <div class="card-label">Maks. von Mises Gerilmesi</div>
                    <div class="card-val highlight">{result.max_von_mises:.2f} MPa</div>
                </div>
                <div class="card">
                    <div class="card-label">Maks. Yer Değiştirme (Sehim)</div>
                    <div class="card-val highlight">{result.max_disp:.4f} mm</div>
                </div>
                <div class="card">
                    <div class="card-label">Min. Emniyet Katsayısı (FOS)</div>
                    <div class="card-val {'highlight' if result.min_fos >= 1.5 else ''}">{result.min_fos:.2f}</div>
                </div>
                <div class="card">
                    <div class="card-label">Toplam Şekil Değ. Enerjisi</div>
                    <div class="card-val">{result.strain_energy:.2f} N·mm</div>
                </div>
            </div>
        </div>

        <div class="section">
            <h2>2. Malzeme Özellikleri: {material.name}</h2>
            <table>
                <tbody>
                    <tr><td><strong>Elastisite Modülü (E):</strong></td><td>{material.E:,.0f} MPa</td><td><strong>Poisson Oranı (&nu;):</strong></td><td>{material.nu:.2f}</td></tr>
                    <tr><td><strong>Kayma Modülü (G):</strong></td><td>{material.G:,.0f} MPa</td><td><strong>Özkütle (&rho;):</strong></td><td>{material.rho:.2e} ton/mm³</td></tr>
                    <tr><td><strong>Akma Dayanımı (S<sub>y</sub>):</strong></td><td>{material.yield_strength:.1f} MPa</td><td><strong>Çekme Dayanımı (S<sub>u</sub>):</strong></td><td>{material.tensile_strength:.1f} MPa</td></tr>
                </tbody>
            </table>
        </div>

        <div class="section">
            <h2>3. Sonlu Elemanlar Ağı (Mesh) ve Kalite Metrikleri</h2>
            <table>
                <tbody>
                    <tr><td><strong>Eleman Türü:</strong></td><td>{result.element_type} (Derece {result.element_order})</td><td><strong>Kalite Durumu:</strong></td><td><span class="badge badge-success">{q_status_str}</span></td></tr>
                    <tr><td><strong>Toplam Düğüm Sayısı:</strong></td><td>{len(result.nodes):,}</td><td><strong>Toplam Eleman Sayısı:</strong></td><td>{len(result.elements):,}</td></tr>
                    <tr><td><strong>Min. SICN Kalite Faktörü:</strong></td><td>{min_sicn_str}</td><td><strong>Maks. En-Boy Oranı (Aspect Ratio):</strong></td><td>{max_ar_str}</td></tr>
                </tbody>
            </table>
        </div>

        <div class="section">
            <h2>4. Statik Denge ve Reaksiyon Kuvvetleri Kontrolü</h2>
            <table>
                <thead>
                    <tr><th>Eksen</th><th>Uygulanan Dış Yük (N)</th><th>Mesnet Reaksiyonu (N)</th><th>Kalan Rezidü (N)</th></tr>
                </thead>
                <tbody>
                    <tr><td><strong>X Ekseni</strong></td><td>{eq.sum_fx_applied:,.2f}</td><td>{eq.sum_rx:,.2f}</td><td>{eq.error_x:.2e}</td></tr>
                    <tr><td><strong>Y Ekseni</strong></td><td>{eq.sum_fy_applied:,.2f}</td><td>{eq.sum_ry:,.2f}</td><td>{eq.error_y:.2e}</td></tr>
                    <tr><td><strong>Z Ekseni</strong></td><td>{eq.sum_fz_applied:,.2f}</td><td>{eq.sum_rz:,.2f}</td><td>{eq.error_z:.2e}</td></tr>
                </tbody>
            </table>
            <p><strong>Denge Hatası:</strong> %{eq.error_percent:.6f} &mdash; <span class="badge {'badge-success' if eq.is_balanced else 'badge-danger'}">{'DENGEDE (<%0.1)' if eq.is_balanced else 'DENGE DIŞI'}</span></p>
        </div>

        {adaptive_html}

        <div class="footer">
            Bu rapor OpenFEA Offline FEA Çözücüsü tarafından otomatik olarak üretilmiştir. © 2026 OpenFEA Studio.
        </div>
    </div>
</body>
</html>
"""
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(html_content)

        return filepath
