"""
OpenFEA Tetra10 (10-Node Quadratic Isoparametric Tetrahedron) Element
Provides vectorized 4-point Gauss integration and high-order stress recovery.
"""

from typing import Tuple
import numpy as np


class Tetra10Element:
    """10-node quadratic tetrahedral element (4-point Gauss integration)."""

    NODES_PER_ELEM = 10
    DOF_PER_NODE = 3
    DOF_PER_ELEM = 30

    # 4-point Gauss quadrature rule for tetrahedron (degree 2 exact)
    _SQ5 = np.sqrt(5.0)
    _A = (5.0 - _SQ5) / 20.0  # ~0.1381966011250105
    _B = (5.0 + 3.0 * _SQ5) / 20.0  # ~0.5854101966249685
    GAUSS_POINTS = np.array([
        [_A, _A, _A],
        [_B, _A, _A],
        [_A, _B, _A],
        [_A, _A, _B]
    ], dtype=float)
    GAUSS_WEIGHTS = np.array([1.0 / 24.0, 1.0 / 24.0, 1.0 / 24.0, 1.0 / 24.0], dtype=float)

    # Reference coordinates for all 10 nodes
    NODE_REF_COORDS = np.array([
        [0.0, 0.0, 0.0],  # 0
        [1.0, 0.0, 0.0],  # 1
        [0.0, 1.0, 0.0],  # 2
        [0.0, 0.0, 1.0],  # 3
        [0.5, 0.0, 0.0],  # 4 (0-1)
        [0.5, 0.5, 0.0],  # 5 (1-2)
        [0.0, 0.5, 0.0],  # 6 (2-0)
        [0.0, 0.0, 0.5],  # 7 (0-3)
        [0.0, 0.5, 0.5],  # 8 (2-3)
        [0.5, 0.0, 0.5],  # 9 (1-3)
    ], dtype=float)

    @staticmethod
    def shape_derivatives_ref(r: float, s: float, t: float) -> np.ndarray:
        """
        Returns (10, 3) matrix of shape function derivatives w.r.t [r, s, t].
        Matches Gmsh element type 11 node ordering.
        """
        u = 1.0 - r - s - t
        dN_dr = np.array([
            1.0 - 4.0 * u,
            4.0 * r - 1.0,
            0.0,
            0.0,
            4.0 * (u - r),
            4.0 * s,
            -4.0 * s,
            -4.0 * t,
            0.0,
            4.0 * t
        ], dtype=float)

        dN_ds = np.array([
            1.0 - 4.0 * u,
            0.0,
            4.0 * s - 1.0,
            0.0,
            -4.0 * r,
            4.0 * r,
            4.0 * (u - s),
            -4.0 * t,
            4.0 * t,
            0.0
        ], dtype=float)

        dN_dt = np.array([
            1.0 - 4.0 * u,
            0.0,
            0.0,
            4.0 * t - 1.0,
            -4.0 * r,
            0.0,
            -4.0 * s,
            4.0 * (u - t),
            4.0 * s,
            4.0 * r
        ], dtype=float)

        return np.column_stack([dN_dr, dN_ds, dN_dt])

    @classmethod
    def compute_stiffness_matrices(cls, nodes: np.ndarray, elements: np.ndarray, D: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        """
        Vectorized computation of all 10-node element stiffness matrices Ke.
        - nodes: (N_nodes, 3)
        - elements: (N_elem, 10)
        - D: (6, 6) elastic constitutive matrix

        Returns:
        - Ke: (N_elem, 30, 30) stiffness matrices
        - volumes: (N_elem,) element volumes
        """
        N_elem = len(elements)
        if N_elem == 0:
            return np.zeros((0, 30, 30)), np.zeros(0)

        # Coordinate tensor: (N_elem, 10, 3)
        X = nodes[elements]

        Ke = np.zeros((N_elem, 30, 30), dtype=float)
        volumes = np.zeros(N_elem, dtype=float)

        # Precompute reference derivatives for the 4 Gauss points
        dN_ref_list = [cls.shape_derivatives_ref(pt[0], pt[1], pt[2]) for pt in cls.GAUSS_POINTS]

        for g_idx, (w_g, dN_ref) in enumerate(zip(cls.GAUSS_WEIGHTS, dN_ref_list)):
            # Jacobian at Gauss point: J = dN_ref^T * X -> (N_elem, 3, 3)
            J = np.einsum('ai, eaj -> eij', dN_ref, X)
            det_J = np.linalg.det(J)
            inv_J = np.linalg.inv(J)

            # Accumulate volume (sum of w_g * det_J)
            volumes += w_g * det_J

            # Spatial gradients: (N_elem, 10, 3)
            # Chain rule: [grad_x N] = [grad_r N] * J^{-T}
            dN_dx = np.einsum('ai, eji -> eaj', dN_ref, inv_J)

            # Build B matrix: (N_elem, 6, 30)
            B = np.zeros((N_elem, 6, 30), dtype=float)
            for a in range(10):
                bx = dN_dx[:, a, 0]
                by = dN_dx[:, a, 1]
                bz = dN_dx[:, a, 2]
                idx = a * 3

                B[:, 0, idx + 0] = bx
                B[:, 1, idx + 1] = by
                B[:, 2, idx + 2] = bz

                B[:, 3, idx + 0] = by
                B[:, 3, idx + 1] = bx

                B[:, 4, idx + 1] = bz
                B[:, 4, idx + 2] = by

                B[:, 5, idx + 0] = bz
                B[:, 5, idx + 2] = bx

            # Ke_g = w_g * det_J * B^T * D * B
            Bt_D = np.einsum('eij, jk -> eik', np.transpose(B, (0, 2, 1)), D)
            Bt_D_B = np.einsum('eij, ejk -> eik', Bt_D, B)
            scale = (w_g * det_J)[:, np.newaxis, np.newaxis]
            Ke += Bt_D_B * scale

        return Ke, np.abs(volumes)

    @classmethod
    def compute_stresses(cls, nodes: np.ndarray, elements: np.ndarray, D: np.ndarray, u: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        """
        Computes stresses and returns:
        - elem_avg_stresses: (N_elem, 6) average element stress
        - nodal_stresses_per_elem: (N_elem, 10, 6) high-accuracy stress at each of the 10 nodes
        """
        N_elem = len(elements)
        X = nodes[elements]

        # Extract element displacement vectors: (N_elem, 30)
        u_elem = np.zeros((N_elem, 30), dtype=float)
        for a in range(10):
            node_idx = elements[:, a]
            u_elem[:, a * 3 + 0] = u[node_idx * 3 + 0]
            u_elem[:, a * 3 + 1] = u[node_idx * 3 + 1]
            u_elem[:, a * 3 + 2] = u[node_idx * 3 + 2]

        nodal_stresses = np.zeros((N_elem, 10, 6), dtype=float)

        # Evaluate stress at each of the 10 nodes
        for node_idx, ref_coord in enumerate(cls.NODE_REF_COORDS):
            dN_ref = cls.shape_derivatives_ref(ref_coord[0], ref_coord[1], ref_coord[2])
            J = np.einsum('ai, eaj -> eij', dN_ref, X)
            inv_J = np.linalg.inv(J)
            dN_dx = np.einsum('ai, eji -> eaj', dN_ref, inv_J)

            B_node = np.zeros((N_elem, 6, 30), dtype=float)
            for a in range(10):
                bx = dN_dx[:, a, 0]
                by = dN_dx[:, a, 1]
                bz = dN_dx[:, a, 2]
                idx = a * 3
                B_node[:, 0, idx + 0] = bx
                B_node[:, 1, idx + 1] = by
                B_node[:, 2, idx + 2] = bz
                B_node[:, 3, idx + 0] = by
                B_node[:, 3, idx + 1] = bx
                B_node[:, 4, idx + 1] = bz
                B_node[:, 4, idx + 2] = by
                B_node[:, 5, idx + 0] = bz
                B_node[:, 5, idx + 2] = bx

            strains = np.einsum('eij, ej -> ei', B_node, u_elem)
            stresses = np.einsum('ij, ej -> ei', D, strains)
            nodal_stresses[:, node_idx, :] = stresses

        # Element average stress across the 10 nodes
        elem_avg_stresses = np.mean(nodal_stresses, axis=1)

        return elem_avg_stresses, nodal_stresses
