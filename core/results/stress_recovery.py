"""
OpenFEA Stress Recovery and Nodal Averaging
Computes von Mises, principal stresses (S1, S2, S3), components and Factor of Safety.
"""

from dataclasses import dataclass
from typing import Tuple, Dict, Any
import numpy as np

from core.fem.elements.tetra4 import Tetra4Element
from core.fem.elements.tetra10 import Tetra10Element
from core.fem.elements.hex8 import Hex8Element


@dataclass
class StressFields:
    # Per-node stress components: (N_nodes, 6) [sxx, syy, szz, sxy, syz, szx]
    nodal_stresses: np.ndarray
    # von Mises equivalent stress at each node: (N_nodes,)
    von_mises: np.ndarray
    # Principal stresses at each node: S1 (max), S2 (mid), S3 (min): (N_nodes,)
    s1: np.ndarray
    s2: np.ndarray
    s3: np.ndarray
    # Factor of Safety at each node: (N_nodes,)
    factor_of_safety: np.ndarray
    # Per-element average stresses: (N_elem, 6)
    element_stresses: np.ndarray
    # Element von Mises: (N_elem,)
    element_von_mises: np.ndarray


class StressRecovery:
    """Recovers and smoothes element stresses onto mesh nodes."""

    @classmethod
    def compute_all_stresses(
        cls,
        nodes: np.ndarray,
        elements: np.ndarray,
        element_type: str,
        D: np.ndarray,
        u_full: np.ndarray,
        yield_strength: float = 250.0,
    ) -> StressFields:
        N_nodes = len(nodes)
        N_elem = len(elements)
        nodes_per_elem = elements.shape[1]

        if "Tetra10" in element_type or nodes_per_elem == 10:
            elem_stresses, nodal_elem_stresses = Tetra10Element.compute_stresses(nodes, elements, D, u_full)
        elif "Hex8" in element_type or nodes_per_elem == 8:
            elem_stresses, nodal_elem_stresses = Hex8Element.compute_stresses(nodes, elements, D, u_full)
        else:
            elem_stresses, nodal_elem_stresses = Tetra4Element.compute_stresses(nodes, elements, D, u_full)

        # Smooth / average stresses at global nodes
        # Use volume or count weighted accumulation
        node_stress_accum = np.zeros((N_nodes, 6), dtype=float)
        node_count = np.zeros(N_nodes, dtype=float)

        for a in range(nodes_per_elem):
            n_idx = elements[:, a]
            s_a = nodal_elem_stresses[:, a, :]  # (N_elem, 6)
            np.add.at(node_stress_accum, n_idx, s_a)
            np.add.at(node_count, n_idx, 1.0)

        # Avoid division by zero
        node_count_safe = np.maximum(node_count, 1.0)[:, np.newaxis]
        nodal_stresses = node_stress_accum / node_count_safe

        # Compute von Mises stress for nodes:
        # sxx, syy, szz, sxy, syz, szx
        sxx = nodal_stresses[:, 0]
        syy = nodal_stresses[:, 1]
        szz = nodal_stresses[:, 2]
        sxy = nodal_stresses[:, 3]
        syz = nodal_stresses[:, 4]
        szx = nodal_stresses[:, 5]

        vm_sq = 0.5 * (
            (sxx - syy) ** 2 +
            (syy - szz) ** 2 +
            (szz - sxx) ** 2 +
            6.0 * (sxy ** 2 + syz ** 2 + szx ** 2)
        )
        von_mises = np.sqrt(np.maximum(vm_sq, 0.0))

        # Element von Mises
        es_xx = elem_stresses[:, 0]
        es_yy = elem_stresses[:, 1]
        es_zz = elem_stresses[:, 2]
        es_xy = elem_stresses[:, 3]
        es_yz = elem_stresses[:, 4]
        es_zx = elem_stresses[:, 5]
        e_vm_sq = 0.5 * (
            (es_xx - es_yy) ** 2 +
            (es_yy - es_zz) ** 2 +
            (es_zz - es_xx) ** 2 +
            6.0 * (es_xy ** 2 + es_yz ** 2 + es_zx ** 2)
        )
        elem_von_mises = np.sqrt(np.maximum(e_vm_sq, 0.0))

        # Principal stresses S1 >= S2 >= S3 via eigenvalues of 3x3 symmetric tensor
        # Construct symmetric stress tensors: (N_nodes, 3, 3)
        stress_tensors = np.zeros((N_nodes, 3, 3), dtype=float)
        stress_tensors[:, 0, 0] = sxx
        stress_tensors[:, 1, 1] = syy
        stress_tensors[:, 2, 2] = szz
        stress_tensors[:, 0, 1] = sxy
        stress_tensors[:, 1, 0] = sxy
        stress_tensors[:, 1, 2] = syz
        stress_tensors[:, 2, 1] = syz
        stress_tensors[:, 0, 2] = szx
        stress_tensors[:, 2, 0] = szx

        # np.linalg.eigvalsh returns eigenvalues in ascending order [S3, S2, S1]
        eigvals = np.linalg.eigvalsh(stress_tensors)
        s3 = eigvals[:, 0]
        s2 = eigvals[:, 1]
        s1 = eigvals[:, 2]

        # Factor of Safety = Yield / von_Mises
        fos = np.where(von_mises > 1e-6, yield_strength / von_mises, 99.0)
        fos = np.clip(fos, 0.0, 99.0)

        return StressFields(
            nodal_stresses=nodal_stresses,
            von_mises=von_mises,
            s1=s1,
            s2=s2,
            s3=s3,
            factor_of_safety=fos,
            element_stresses=elem_stresses,
            element_von_mises=elem_von_mises,
        )
