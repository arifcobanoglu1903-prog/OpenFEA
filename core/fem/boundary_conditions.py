"""
OpenFEA Boundary Conditions and Serbestlik (DOF) Eliminasyonu
Handles Fixed (Tam Ankastre), Selective DOFs, Sliding, and Symmetry supports.
"""

from dataclasses import dataclass, field
from typing import List, Dict, Set, Tuple, Optional
import numpy as np
import scipy.sparse as sp


@dataclass
class BoundaryCondition:
    face_tag: int
    name: str = "Mesnet"
    bc_type: str = "Fixed"  # "Fixed", "Selective", "Sliding", "Symmetry"
    fix_ux: bool = True
    fix_uy: bool = True
    fix_uz: bool = True
    prescribed_val: Tuple[float, float, float] = (0.0, 0.0, 0.0)


@dataclass
class PartitionedSystem:
    K_ff: sp.csr_matrix
    F_f: np.ndarray
    free_dofs: np.ndarray
    prescribed_dofs: np.ndarray
    prescribed_vals: np.ndarray
    total_dofs: int

    def reconstruct_displacement(self, u_f: np.ndarray) -> np.ndarray:
        """Reconstructs full displacement vector u of length total_dofs."""
        u_full = np.zeros(self.total_dofs, dtype=float)
        u_full[self.free_dofs] = u_f
        u_full[self.prescribed_dofs] = self.prescribed_vals
        return u_full


class BoundaryConditionHandler:
    """Manages boundary conditions and performs DOF partitioning/elimination."""

    @classmethod
    def partition_system(
        cls,
        K_global: sp.csr_matrix,
        F_global: np.ndarray,
        num_nodes: int,
        face_to_nodes: Dict[int, np.ndarray],
        boundary_conditions: List[BoundaryCondition],
    ) -> PartitionedSystem:
        """
        Partitions the system K * u = F by eliminating prescribed DOFs.
        K_ff * u_f = F_f - K_fp * u_p
        """
        total_dofs = num_nodes * 3
        prescribed_dict: Dict[int, float] = {}

        for bc in boundary_conditions:
            f_nodes = face_to_nodes.get(bc.face_tag)
            if f_nodes is None or len(f_nodes) == 0:
                continue

            for n_idx in f_nodes:
                dof_x = n_idx * 3 + 0
                dof_y = n_idx * 3 + 1
                dof_z = n_idx * 3 + 2

                if bc.bc_type == "Fixed":
                    prescribed_dict[dof_x] = bc.prescribed_val[0]
                    prescribed_dict[dof_y] = bc.prescribed_val[1]
                    prescribed_dict[dof_z] = bc.prescribed_val[2]
                elif bc.bc_type in ("Selective", "Sliding", "Symmetry"):
                    if bc.fix_ux:
                        prescribed_dict[dof_x] = bc.prescribed_val[0]
                    if bc.fix_uy:
                        prescribed_dict[dof_y] = bc.prescribed_val[1]
                    if bc.fix_uz:
                        prescribed_dict[dof_z] = bc.prescribed_val[2]

        # All prescribed DOFs
        if len(prescribed_dict) == 0:
            raise ValueError(
                "Modelde hiçbir mesnet (sabitleme) tanımlanmadı! "
                "Statik analiz için rijit cisim hareketini önleyecek en az bir mesnet gereklidir."
            )

        prescribed_dofs = np.array(sorted(prescribed_dict.keys()), dtype=int)
        prescribed_vals = np.array([prescribed_dict[d] for d in prescribed_dofs], dtype=float)

        # Free DOFs mask
        is_free = np.ones(total_dofs, dtype=bool)
        is_free[prescribed_dofs] = False
        free_dofs = np.where(is_free)[0]

        if len(free_dofs) == 0:
            raise ValueError("Tüm serbestlik dereceleri kilitlendi! Çözülecek serbest serbestlik kalmadı.")

        # Partition stiffness matrix: K_ff and K_fp
        # Using fast SciPy sparse indexing
        K_ff = K_global[free_dofs, :][:, free_dofs].tocsr()

        F_f = F_global[free_dofs].copy()
        if np.any(prescribed_vals != 0.0):
            K_fp = K_global[free_dofs, :][:, prescribed_dofs].tocsr()
            F_f -= K_fp.dot(prescribed_vals)

        return PartitionedSystem(
            K_ff=K_ff,
            F_f=F_f,
            free_dofs=free_dofs,
            prescribed_dofs=prescribed_dofs,
            prescribed_vals=prescribed_vals,
            total_dofs=total_dofs,
        )

    @classmethod
    def compute_reaction_forces(cls, K_global: sp.csr_matrix, u_full: np.ndarray, F_global: np.ndarray) -> np.ndarray:
        """
        Computes the complete reaction force vector: R = K * u - F_applied.
        """
        Ku = K_global.dot(u_full)
        R = Ku - F_global
        return R
