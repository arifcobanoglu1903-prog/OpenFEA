"""
OpenFEA Tetra4 (4-Node Linear Tetrahedron) Element
Provides vectorized element stiffness matrix assembly and stress calculation.
"""

from typing import Tuple
import numpy as np


class Tetra4Element:
    """4-node linear solid tetrahedral element (1 Gauss point, constant strain)."""

    NODES_PER_ELEM = 4
    DOF_PER_NODE = 3
    DOF_PER_ELEM = 12

    @classmethod
    def compute_stiffness_matrices(cls, nodes: np.ndarray, elements: np.ndarray, D: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        """
        Vectorized computation of all element stiffness matrices Ke.
        - nodes: (N_nodes, 3)
        - elements: (N_elem, 4)
        - D: (6, 6) elastic constitutive matrix

        Returns:
        - Ke: (N_elem, 12, 12) stiffness matrices
        - volumes: (N_elem,) element volumes
        """
        N_elem = len(elements)
        if N_elem == 0:
            return np.zeros((0, 12, 12)), np.zeros(0)

        # Coordinate array for all elements: (N_elem, 4, 3)
        pts = nodes[elements]

        # Construct C matrix for each element: (N_elem, 4, 4)
        # Column 0: 1.0, Columns 1-3: x, y, z
        ones = np.ones((N_elem, 4, 1), dtype=float)
        C = np.concatenate([ones, pts], axis=2)  # (N_elem, 4, 4)

        # Invert C for all elements
        inv_C = np.linalg.inv(C)  # (N_elem, 4, 4)
        det_C = np.linalg.det(C)  # 6 * Volume
        volumes = np.abs(det_C) / 6.0

        # Spatial gradients for each node: (N_elem, 4, 3)
        # grad_N[:, i, :] = inv_C[:, 1:, i]
        grad_N = np.transpose(inv_C[:, 1:, :], (0, 2, 1))

        # Build B matrix: (N_elem, 6, 12)
        # For each node a in [0..3]:
        # B_a = [
        #   [dN_a/dx, 0,        0       ],
        #   [0,        dN_a/dy, 0       ],
        #   [0,        0,        dN_a/dz],
        #   [dN_a/dy, dN_a/dx, 0       ],
        #   [0,        dN_a/dz, dN_a/dy ],
        #   [dN_a/dz, 0,        dN_a/dx ]
        # ]
        B = np.zeros((N_elem, 6, 12), dtype=float)
        for a in range(4):
            bx = grad_N[:, a, 0]
            by = grad_N[:, a, 1]
            bz = grad_N[:, a, 2]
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

        # Ke = V * B^T * D * B
        # (N_elem, 12, 6) @ (6, 6) -> (N_elem, 12, 6)
        Bt_D = np.einsum('eij, jk -> eik', np.transpose(B, (0, 2, 1)), D)
        # (N_elem, 12, 6) @ (N_elem, 6, 12) -> (N_elem, 12, 12)
        Bt_D_B = np.einsum('eij, ejk -> eik', Bt_D, B)

        # Scale by volume
        Ke = Bt_D_B * volumes[:, np.newaxis, np.newaxis]

        return Ke, volumes

    @classmethod
    def compute_stresses(cls, nodes: np.ndarray, elements: np.ndarray, D: np.ndarray, u: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        """
        Computes constant element stresses and returns:
        - elem_stresses: (N_elem, 6) [sxx, syy, szz, sxy, syz, szx]
        - nodal_stresses_per_elem: (N_elem, 4, 6) constant stress at each of the 4 nodes
        """
        N_elem = len(elements)
        pts = nodes[elements]
        ones = np.ones((N_elem, 4, 1), dtype=float)
        C = np.concatenate([ones, pts], axis=2)
        inv_C = np.linalg.inv(C)
        grad_N = np.transpose(inv_C[:, 1:, :], (0, 2, 1))

        B = np.zeros((N_elem, 6, 12), dtype=float)
        for a in range(4):
            bx = grad_N[:, a, 0]
            by = grad_N[:, a, 1]
            bz = grad_N[:, a, 2]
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

        # Extract element displacement vectors: (N_elem, 12)
        u_elem = np.zeros((N_elem, 12), dtype=float)
        for a in range(4):
            node_idx = elements[:, a]
            u_elem[:, a * 3 + 0] = u[node_idx * 3 + 0]
            u_elem[:, a * 3 + 1] = u[node_idx * 3 + 1]
            u_elem[:, a * 3 + 2] = u[node_idx * 3 + 2]

        # Strains: eps = B * u_elem -> (N_elem, 6)
        strains = np.einsum('eij, ej -> ei', B, u_elem)
        # Stresses: sigma = D * eps -> (N_elem, 6)
        stresses = np.einsum('ij, ej -> ei', D, strains)

        # Broadcast to 4 nodes
        nodal_stresses = np.repeat(stresses[:, np.newaxis, :], 4, axis=1)
        return stresses, nodal_stresses
