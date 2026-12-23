"""
OpenFEA Quad4 Shell Element (Mindlin-Reissner)
Phase 2 stub - full implementation pending.
"""
import numpy as np


class Quad4Shell:
    """Mindlin-Reissner shell element: 4-node quad, 5 DOF/node."""

    NODES_PER_ELEM = 4
    DOF_PER_NODE = 5
    GAUSS_POINTS = 4

    @staticmethod
    def stiffness_matrix(nodes_xyz: np.ndarray, E: float, nu: float, thickness: float) -> np.ndarray:
        """
        Compute 20x20 element stiffness matrix.
        nodes_xyz: (4, 3) array of node coordinates
        Returns: (20, 20) stiffness matrix
        """
        raise NotImplementedError(
            "Quad4 kabuk analizi henüz uygulanmamıştır (Faz 3). "
            "Lütfen 3B katı analizi kullanınız."
        )

    @staticmethod
    def compute_stresses(nodes_xyz: np.ndarray, displacements: np.ndarray,
                         E: float, nu: float, thickness: float) -> np.ndarray:
        raise NotImplementedError("Quad4 shell stresses not implemented in Phase 2.")
