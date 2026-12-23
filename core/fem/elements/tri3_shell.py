"""
OpenFEA Tri3 Shell Element (DKT - Discrete Kirchhoff Triangle)
Phase 2 stub - full implementation pending.
Currently a placeholder that raises NotImplementedError for shell analysis.
"""
import numpy as np


class Tri3Shell:
    """DKT shell element: 3-node triangle, 6 DOF/node (3 translation + 3 rotation)."""

    NODES_PER_ELEM = 3
    DOF_PER_NODE = 6
    GAUSS_POINTS = 3

    @staticmethod
    def stiffness_matrix(nodes_xyz: np.ndarray, E: float, nu: float, thickness: float) -> np.ndarray:
        """
        Compute 18x18 element stiffness matrix.
        nodes_xyz: (3, 3) array of node coordinates
        Returns: (18, 18) stiffness matrix
        """
        raise NotImplementedError(
            "Kabuk (shell) analizi henüz uygulanmamıştır (Faz 3). "
            "Lütfen 3B katı analizi (Tetra4/Tetra10) kullanınız."
        )

    @staticmethod
    def compute_stresses(nodes_xyz: np.ndarray, displacements: np.ndarray,
                         E: float, nu: float, thickness: float) -> np.ndarray:
        raise NotImplementedError("Shell stresses not implemented in Phase 2.")
