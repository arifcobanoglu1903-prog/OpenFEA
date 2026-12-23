"""
OpenFEA Mesh Quality Assessment
Calculates SICN, Jacobian, Aspect Ratio and detects distorted elements.
"""

from dataclasses import dataclass
from typing import Dict, Any, Tuple
import numpy as np


@dataclass
class MeshQualityReport:
    num_nodes: int
    num_elements: int
    element_type: str
    element_order: int
    min_sicn: float
    avg_sicn: float
    min_jacobian: float
    max_aspect_ratio: float
    avg_aspect_ratio: float
    num_bad_elements: int
    quality_status: str  # "Mükemmel", "İyi", "Kabul Edilebilir", "Kötü"
    warning_message: str = ""


class QualityChecker:
    """Calculates geometric quality metrics for 3D tetra/hex and 2D tri/quad meshes."""

    @staticmethod
    def evaluate_tetra(nodes: np.ndarray, elements: np.ndarray) -> MeshQualityReport:
        """
        Evaluates tetra elements (works for both Tetra4 and corner nodes of Tetra10).
        Elements array: (Nelem, 4) or (Nelem, 10). Uses first 4 corner nodes for geometry.
        """
        n_elem = len(elements)
        n_nodes = len(nodes)
        elem_order = 2 if elements.shape[1] >= 10 else 1
        elem_type = "Tetra10" if elem_order == 2 else "Tetra4"

        if n_elem == 0:
            return MeshQualityReport(
                num_nodes=n_nodes,
                num_elements=0,
                element_type=elem_type,
                element_order=elem_order,
                min_sicn=0.0,
                avg_sicn=0.0,
                min_jacobian=0.0,
                max_aspect_ratio=1.0,
                avg_aspect_ratio=1.0,
                num_bad_elements=0,
                quality_status="Boş Mesh",
            )

        # Extract 4 corner vertices: p0, p1, p2, p3
        v0 = nodes[elements[:, 0]]
        v1 = nodes[elements[:, 1]]
        v2 = nodes[elements[:, 2]]
        v3 = nodes[elements[:, 3]]

        # Edge vectors from v0
        e10 = v1 - v0
        e20 = v2 - v0
        e30 = v3 - v0

        # Signed 6 * Volume = e10 . (e20 x e30)
        cross_23 = np.cross(e20, e30)
        det_J = np.sum(e10 * cross_23, axis=1)  # 6 * Volume

        # All 6 edge lengths
        l01 = np.linalg.norm(e10, axis=1)
        l02 = np.linalg.norm(e20, axis=1)
        l03 = np.linalg.norm(e30, axis=1)
        l12 = np.linalg.norm(v2 - v1, axis=1)
        l23 = np.linalg.norm(v3 - v2, axis=1)
        l31 = np.linalg.norm(v1 - v3, axis=1)

        edges = np.column_stack([l01, l02, l03, l12, l23, l31])
        l_max = np.max(edges, axis=1)
        l_min = np.min(edges, axis=1)
        # Avoid division by zero
        l_min_safe = np.maximum(l_min, 1e-15)
        aspect_ratios = l_max / l_min_safe

        # Root-mean-square edge length
        rms_edge = np.sqrt(np.mean(edges ** 2, axis=1))
        # Ideal regular tetrahedron: Volume = rms^3 / (6 * sqrt(2))
        # SICN (Signed Inverted Condition Number) approximate metric:
        # normalized volume = (6 * sqrt(2) * Vol) / (rms_edge^3)
        # in range [-1, 1], with 1.0 being an ideal regular tetrahedron
        ideal_denom = np.maximum(rms_edge ** 3 / np.sqrt(2), 1e-15)
        sicn = det_J / ideal_denom
        sicn = np.clip(sicn, -1.0, 1.0)

        min_sicn = float(np.min(sicn))
        avg_sicn = float(np.mean(sicn))
        min_jac = float(np.min(det_J / 6.0))
        max_ar = float(np.max(aspect_ratios))
        avg_ar = float(np.mean(aspect_ratios))

        # Bad elements count (SICN < 0.2 or aspect ratio > 10.0 or negative volume)
        bad_mask = (sicn < 0.2) | (aspect_ratios > 10.0) | (det_J <= 0.0)
        num_bad = int(np.sum(bad_mask))

        if min_sicn > 0.5 and max_ar < 5.0 and num_bad == 0:
            status = "Mükemmel"
            warning = ""
        elif min_sicn > 0.3 and max_ar < 8.0:
            status = "İyi"
            warning = ""
        elif min_sicn > 0.1:
            status = "Kabul Edilebilir"
            warning = "Bazı elemanlar hafif bozuk geometriye sahip; sonuçlar kabul edilebilir seviyede."
        else:
            status = "Kötü"
            warning = f"{num_bad} adet bozuk veya aşırı basık eleman tespit edildi! Daha ince mesh veya yerel inceltme önerilir."

        return MeshQualityReport(
            num_nodes=n_nodes,
            num_elements=n_elem,
            element_type=elem_type,
            element_order=elem_order,
            min_sicn=min_sicn,
            avg_sicn=avg_sicn,
            min_jacobian=min_jac,
            max_aspect_ratio=max_ar,
            avg_aspect_ratio=avg_ar,
            num_bad_elements=num_bad,
            quality_status=status,
            warning_message=warning,
        )
