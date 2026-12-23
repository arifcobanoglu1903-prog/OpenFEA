"""
OpenFEA Hex8 (8-Node Trilinear Hexahedron) Element
Provides 2x2x2 (8-point) Gauss integration for 3D solid elements.
"""

from typing import Tuple
import numpy as np


class Hex8Element:
    """8-node trilinear hexahedral element (8 Gauss points)."""

    NODES_PER_ELEM = 8
    DOF_PER_NODE = 3
    DOF_PER_ELEM = 24

    # Standard Gmsh Hex8 node reference coordinates in [-1, 1]
    NODE_REF_COORDS = np.array([
        [-1.0, -1.0, -1.0],  # 0
        [ 1.0, -1.0, -1.0],  # 1
        [ 1.0,  1.0, -1.0],  # 2
        [-1.0,  1.0, -1.0],  # 3
        [-1.0, -1.0,  1.0],  # 4
        [ 1.0, -1.0,  1.0],  # 5
        [ 1.0,  1.0,  1.0],  # 6
        [-1.0,  1.0,  1.0],  # 7
    ], dtype=float)

    # 2x2x2 Gauss points in [-1, 1]
    _GP = 1.0 / np.sqrt(3.0)
    GAUSS_POINTS = np.array([
        [-_GP, -_GP, -_GP],
        [ _GP, -_GP, -_GP],
        [ _GP,  _GP, -_GP],
        [-_GP,  _GP, -_GP],
        [-_GP, -_GP,  _GP],
        [ _GP, -_GP,  _GP],
        [ _GP,  _GP,  _GP],
        [-_GP,  _GP,  _GP],
    ], dtype=float)
    GAUSS_WEIGHTS = np.ones(8, dtype=float)  # w_x * w_y * w_z = 1.0 * 1.0 * 1.0

    @classmethod
    def shape_derivatives_ref(cls, xi: float, eta: float, zeta: float) -> np.ndarray:
        """
        Returns (8, 3) matrix of shape function derivatives w.r.t [xi, eta, zeta].
        N_i = 1/8 * (1 + xi_i * xi) * (1 + eta_i * eta) * (1 + zeta_i * zeta)
        """
        xi_n = cls.NODE_REF_COORDS[:, 0]
        eta_n = cls.NODE_REF_COORDS[:, 1]
        zeta_n = cls.NODE_REF_COORDS[:, 2]

        dN_dxi = 0.125 * xi_n * (1.0 + eta_n * eta) * (1.0 + zeta_n * zeta)
        dN_deta = 0.125 * eta_n * (1.0 + xi_n * xi) * (1.0 + zeta_n * zeta)
        dN_dzeta = 0.125 * zeta_n * (1.0 + xi_n * xi) * (1.0 + eta_n * eta)

        return np.column_stack([dN_dxi, dN_deta, dN_dzeta])

    @classmethod
    def compute_stiffness_matrices(cls, nodes: np.ndarray, elements: np.ndarray, D: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        """
        Vectorized computation of all 8-node element stiffness matrices Ke.
        - nodes: (N_nodes, 3)
        - elements: (N_elem, 8)
        - D: (6, 6) elastic constitutive matrix

        Returns:
        - Ke: (N_elem, 24, 24) stiffness matrices
        - volumes: (N_elem,) element volumes
        """
        N_elem = len(elements)
        if N_elem == 0:
            return np.zeros((0, 24, 24)), np.zeros(0)

        X = nodes[elements]  # (N_elem, 8, 3)
        Ke = np.zeros((N_elem, 24, 24), dtype=float)
        volumes = np.zeros(N_elem, dtype=float)

        dN_ref_list = [cls.shape_derivatives_ref(pt[0], pt[1], pt[2]) for pt in cls.GAUSS_POINTS]

        for g_idx, (w_g, dN_ref) in enumerate(zip(cls.GAUSS_WEIGHTS, dN_ref_list)):
            J = np.einsum('ai, eaj -> eij', dN_ref, X)
            det_J = np.linalg.det(J)
            inv_J = np.linalg.inv(J)

            volumes += w_g * det_J
            # Chain rule: [grad_x N] = [grad_r N] * J^{-T}
            dN_dx = np.einsum('ai, eji -> eaj', dN_ref, inv_J)

            B = np.zeros((N_elem, 6, 24), dtype=float)
            for a in range(8):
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

            Bt_D = np.einsum('eij, jk -> eik', np.transpose(B, (0, 2, 1)), D)
            Bt_D_B = np.einsum('eij, ejk -> eik', Bt_D, B)
            scale = (w_g * det_J)[:, np.newaxis, np.newaxis]
            Ke += Bt_D_B * scale

        return Ke, np.abs(volumes)

    @classmethod
    def compute_stresses(cls, nodes: np.ndarray, elements: np.ndarray, D: np.ndarray, u: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        N_elem = len(elements)
        X = nodes[elements]

        u_elem = np.zeros((N_elem, 24), dtype=float)
        for a in range(8):
            node_idx = elements[:, a]
            u_elem[:, a * 3 + 0] = u[node_idx * 3 + 0]
            u_elem[:, a * 3 + 1] = u[node_idx * 3 + 1]
            u_elem[:, a * 3 + 2] = u[node_idx * 3 + 2]

        nodal_stresses = np.zeros((N_elem, 8, 6), dtype=float)

        for node_idx, ref_coord in enumerate(cls.NODE_REF_COORDS):
            dN_ref = cls.shape_derivatives_ref(ref_coord[0], ref_coord[1], ref_coord[2])
            J = np.einsum('ai, eaj -> eij', dN_ref, X)
            inv_J = np.linalg.inv(J)
            dN_dx = np.einsum('ai, eji -> eaj', dN_ref, inv_J)

            B_node = np.zeros((N_elem, 6, 24), dtype=float)
            for a in range(8):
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

        elem_avg_stresses = np.mean(nodal_stresses, axis=1)
        return elem_avg_stresses, nodal_stresses
