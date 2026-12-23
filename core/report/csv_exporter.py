"""
OpenFEA CSV Results Exporter
Exports nodal displacements, stresses, and factor of safety to CSV format.
"""

import csv
import os
import numpy as np
from core.results.postprocessing import AnalysisResult


class CsvExporter:
    """Exports node and element results to comma-separated values (CSV)."""

    @classmethod
    def export_nodal_results(cls, filepath: str, result: AnalysisResult):
        os.makedirs(os.path.dirname(os.path.abspath(filepath)), exist_ok=True)
        nodes = result.nodes
        ux = result.ux
        uy = result.uy
        uz = result.uz
        umag = result.u_mag
        vm = result.stresses.von_mises
        s1 = result.stresses.s1
        s2 = result.stresses.s2
        s3 = result.stresses.s3
        fos = result.stresses.factor_of_safety
        rx = result.reactions[:, 0]
        ry = result.reactions[:, 1]
        rz = result.reactions[:, 2]

        with open(filepath, mode="w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow([
                "Node_ID",
                "X_mm", "Y_mm", "Z_mm",
                "Ux_mm", "Uy_mm", "Uz_mm", "Umag_mm",
                "vonMises_MPa", "S1_MPa", "S2_MPa", "S3_MPa", "FOS",
                "Rx_N", "Ry_N", "Rz_N"
            ])
            for i in range(len(nodes)):
                writer.writerow([
                    i + 1,
                    f"{nodes[i, 0]:.4f}", f"{nodes[i, 1]:.4f}", f"{nodes[i, 2]:.4f}",
                    f"{ux[i]:.6e}", f"{uy[i]:.6e}", f"{uz[i]:.6e}", f"{umag[i]:.6e}",
                    f"{vm[i]:.3f}", f"{s1[i]:.3f}", f"{s2[i]:.3f}", f"{s3[i]:.3f}", f"{fos[i]:.2f}",
                    f"{rx[i]:.4e}", f"{ry[i]:.4e}", f"{rz[i]:.4e}"
                ])
