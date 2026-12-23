"""
OpenFEA Postprocessing and Results Summary
Computes displacement magnitudes, reaction force equilibrium, strain energy, and min/max stats.
"""

from dataclasses import dataclass, field
from typing import Dict, Any, Tuple, Optional
import numpy as np
import scipy.sparse as sp

from core.results.stress_recovery import StressFields, StressRecovery
from core.fem.solvers import SolverResult


@dataclass
class EquilibriumCheck:
    sum_fx_applied: float
    sum_fy_applied: float
    sum_fz_applied: float
    sum_rx: float
    sum_ry: float
    sum_rz: float
    error_x: float
    error_y: float
    error_z: float
    error_percent: float
    is_balanced: bool  # True if error_percent < 0.1%


@dataclass
class AnalysisResult:
    nodes: np.ndarray  # (N_nodes, 3)
    elements: np.ndarray  # (N_elem, n_nodes)
    element_type: str
    element_order: int
    u_full: np.ndarray  # (3*N_nodes,)
    ux: np.ndarray
    uy: np.ndarray
    uz: np.ndarray
    u_mag: np.ndarray
    stresses: StressFields
    reactions: np.ndarray  # (N_nodes, 3)
    equilibrium: EquilibriumCheck
    strain_energy: float
    solver_info: SolverResult
    # Min/Max metrics for instant display
    max_von_mises: float
    min_von_mises: float
    max_disp: float
    min_disp: float
    min_fos: float
    max_s1: float
    min_s3: float
    max_vm_node_idx: int
    max_disp_node_idx: int


class PostProcessor:
    """Processes solved displacement vectors into engineering results and metrics."""

    @classmethod
    def process_solution(
        cls,
        nodes: np.ndarray,
        elements: np.ndarray,
        element_type: str,
        element_order: int,
        D: np.ndarray,
        u_full: np.ndarray,
        K_global: sp.csr_matrix,
        F_global: np.ndarray,
        solver_res: SolverResult,
        yield_strength: float = 250.0,
    ) -> AnalysisResult:
        N_nodes = len(nodes)

        # Displacement fields
        ux = u_full[0::3]
        uy = u_full[1::3]
        uz = u_full[2::3]
        u_mag = np.sqrt(ux ** 2 + uy ** 2 + uz ** 2)

        # Stress recovery
        stresses = StressRecovery.compute_all_stresses(
            nodes=nodes,
            elements=elements,
            element_type=element_type,
            D=D,
            u_full=u_full,
            yield_strength=yield_strength,
        )

        # Reaction forces: R = K * u - F
        Ku = K_global.dot(u_full)
        R_full = Ku - F_global
        reactions = np.column_stack([R_full[0::3], R_full[1::3], R_full[2::3]])

        # Equilibrium check
        sum_f = np.array([np.sum(F_global[0::3]), np.sum(F_global[1::3]), np.sum(F_global[2::3])])
        sum_r = np.array([np.sum(reactions[:, 0]), np.sum(reactions[:, 1]), np.sum(reactions[:, 2])])
        imbalance = sum_r + sum_f

        ref_load = np.linalg.norm(sum_f)
        if ref_load < 1e-12:
            # If load sums to zero (e.g. self-equilibrating or pure moment), use sum of absolute loads
            abs_load = np.sum(np.abs(F_global))
            ref_load = abs_load if abs_load > 1e-12 else 1.0

        err_pct = float((np.linalg.norm(imbalance) / ref_load) * 100.0)
        is_balanced = err_pct < 0.1

        equilibrium = EquilibriumCheck(
            sum_fx_applied=float(sum_f[0]),
            sum_fy_applied=float(sum_f[1]),
            sum_fz_applied=float(sum_f[2]),
            sum_rx=float(sum_r[0]),
            sum_ry=float(sum_r[1]),
            sum_rz=float(sum_r[2]),
            error_x=float(abs(imbalance[0])),
            error_y=float(abs(imbalance[1])),
            error_z=float(abs(imbalance[2])),
            error_percent=err_pct,
            is_balanced=is_balanced,
        )

        # Total Strain Energy: U = 0.5 * u^T * K * u
        strain_energy = float(0.5 * np.dot(u_full, Ku))

        # Extrema
        max_vm_idx = int(np.argmax(stresses.von_mises))
        max_disp_idx = int(np.argmax(u_mag))

        return AnalysisResult(
            nodes=nodes,
            elements=elements,
            element_type=element_type,
            element_order=element_order,
            u_full=u_full,
            ux=ux,
            uy=uy,
            uz=uz,
            u_mag=u_mag,
            stresses=stresses,
            reactions=reactions,
            equilibrium=equilibrium,
            strain_energy=strain_energy,
            solver_info=solver_res,
            max_von_mises=float(np.max(stresses.von_mises)),
            min_von_mises=float(np.min(stresses.von_mises)),
            max_disp=float(np.max(u_mag)),
            min_disp=float(np.min(u_mag)),
            min_fos=float(np.min(stresses.factor_of_safety)),
            max_s1=float(np.max(stresses.s1)),
            min_s3=float(np.min(stresses.s3)),
            max_vm_node_idx=max_vm_idx,
            max_disp_node_idx=max_disp_idx,
        )
