"""
OpenFEA Global Sparse Stiffness Matrix Assembly
High-performance vectorized COO-to-CSR assembly for 3D solid elements.
"""

from typing import Tuple
import numpy as np
import scipy.sparse as sp

from core.fem.elements.tetra4 import Tetra4Element
from core.fem.elements.tetra10 import Tetra10Element
from core.fem.elements.hex8 import Hex8Element


class GlobalAssembler:
    """Assembles global stiffness matrix K from element matrices."""

    @classmethod
    def assemble_stiffness_matrix(
        cls,
        num_nodes: int,
        nodes: np.ndarray,
        elements: np.ndarray,
        element_type: str,
        D: np.ndarray,
    ) -> Tuple[sp.csr_matrix, np.ndarray]:
        """
        Computes all element stiffness matrices and assembles K_global in CSR format.

        Returns:
        - K_global: (3*num_nodes, 3*num_nodes) scipy.sparse.csr_matrix
        - volumes: (N_elem,) element volumes
        """
        N_elem = len(elements)
        nodes_per_elem = elements.shape[1]
        total_dofs = num_nodes * 3

        if "Tetra10" in element_type:
            Ke, volumes = Tetra10Element.compute_stiffness_matrices(nodes, elements, D)
            dof_per_elem = 30
        elif "Tetra4" in element_type:
            Ke, volumes = Tetra4Element.compute_stiffness_matrices(nodes, elements, D)
            dof_per_elem = 12
        elif "Hex8" in element_type:
            Ke, volumes = Hex8Element.compute_stiffness_matrices(nodes, elements, D)
            dof_per_elem = 24
        else:
            # Default to Tetra10 if 10 nodes, else Tetra4
            if nodes_per_elem == 10:
                Ke, volumes = Tetra10Element.compute_stiffness_matrices(nodes, elements, D)
                dof_per_elem = 30
            elif nodes_per_elem == 8:
                Ke, volumes = Hex8Element.compute_stiffness_matrices(nodes, elements, D)
                dof_per_elem = 24
            else:
                Ke, volumes = Tetra4Element.compute_stiffness_matrices(nodes, elements, D)
                dof_per_elem = 12

        # Fast vectorized global index construction
        # For each element, construct its 1D list of global DOF indices:
        # node_idx * 3 + [0, 1, 2]
        dofs_e = np.zeros((N_elem, dof_per_elem), dtype=np.int32)
        for a in range(nodes_per_elem):
            dofs_e[:, a * 3 + 0] = elements[:, a] * 3 + 0
            dofs_e[:, a * 3 + 1] = elements[:, a] * 3 + 1
            dofs_e[:, a * 3 + 2] = elements[:, a] * 3 + 2

        # Rows: repeat each row entry across columns
        # (N_elem, d, 1) -> broadcast to (N_elem, d, d)
        rows = np.repeat(dofs_e[:, :, np.newaxis], dof_per_elem, axis=2).reshape(-1)
        # Cols: repeat columns across rows
        cols = np.repeat(dofs_e[:, np.newaxis, :], dof_per_elem, axis=1).reshape(-1)
        data = Ke.reshape(-1)

        K_global = sp.coo_matrix((data, (rows, cols)), shape=(total_dofs, total_dofs), dtype=float).tocsr()
        return K_global, volumes
