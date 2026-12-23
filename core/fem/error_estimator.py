"""
OpenFEA Zienkiewicz-Zhu (ZZ) Error Estimator and Singularity Detector
Evaluates element energy norm error, relative percentage error, and detects geometric singularities.
"""

from dataclasses import dataclass, field
from typing import List, Tuple, Dict, Optional
import numpy as np


@dataclass
class AdaptiveIterationStep:
    iteration: int
    num_nodes: int
    num_elements: int
    max_von_mises: float
    p95_von_mises: float  # 95th percentile stress (singularity-independent)
    max_disp: float
    strain_energy: float
    rel_error_percent: float  # ZZ error norm %
    delta_vm_pct: float = 0.0
    delta_disp_pct: float = 0.0
    delta_energy_pct: float = 0.0
    is_converged: bool = False
    singularity_detected: bool = False
    warning: str = ""


@dataclass
class AdaptiveConvergenceReport:
    converged: bool
    final_iteration: int
    steps: List[AdaptiveIterationStep]
    singularity_detected: bool
    summary_message: str


class ErrorEstimator:
    """Calculates Zienkiewicz-Zhu error norm and detects stress singularities."""

    @classmethod
    def estimate_element_errors(
        cls,
        nodes: np.ndarray,
        elements: np.ndarray,
        element_stresses: np.ndarray,
        nodal_stresses: np.ndarray,
        D: np.ndarray,
        element_volumes: np.ndarray,
    ) -> Tuple[np.ndarray, float, float]:
        """
        Calculates ZZ energy norm error for each element.
        - element_stresses: (N_elem, 6)
        - nodal_stresses: (N_nodes, 6) smoothed stresses
        - element_volumes: (N_elem,)

        Returns:
        - elem_energy_errors: (N_elem,) ||e||_e
        - total_error_norm: ||e||
        - rel_error_percent: eta %
        """
        N_elem = len(elements)
        inv_D = np.linalg.inv(D)

        # Compute smoothed element average stress from its nodes
        nodes_per_elem = elements.shape[1]
        elem_smoothed_stresses = np.mean(nodal_stresses[elements], axis=1)  # (N_elem, 6)

        # Stress difference: e_sigma = sigma* - sigma_h
        e_sigma = elem_smoothed_stresses - element_stresses  # (N_elem, 6)

        # e_sigma^T * D^{-1} * e_sigma
        invD_e = np.einsum('ij, ej -> ei', inv_D, e_sigma)
        e_invD_e = np.sum(e_sigma * invD_e, axis=1)  # (N_elem,)
        e_invD_e = np.maximum(e_invD_e, 0.0)

        # ||e||_e^2 = int e^T D^-1 e dV ~ e^T D^-1 e * V_e
        elem_err_sq = e_invD_e * element_volumes
        elem_energy_errors = np.sqrt(elem_err_sq)
        total_err_sq = np.sum(elem_err_sq)
        total_error_norm = float(np.sqrt(total_err_sq))

        # Strain energy: U = 0.5 * sum(sigma_h^T D^-1 sigma_h * V_e)
        invD_s = np.einsum('ij, ej -> ei', inv_D, element_stresses)
        s_invD_s = np.maximum(np.sum(element_stresses * invD_s, axis=1), 0.0)
        total_strain_energy = float(0.5 * np.sum(s_invD_s * element_volumes))

        denom = np.sqrt(2.0 * total_strain_energy + total_err_sq)
        if denom > 1e-12:
            rel_error_pct = float((total_error_norm / denom) * 100.0)
        else:
            rel_error_pct = 0.0

        return elem_energy_errors, total_error_norm, rel_error_pct

    @classmethod
    def check_singularity(
        cls,
        history: List[AdaptiveIterationStep],
    ) -> Tuple[bool, str]:
        """
        Checks whether maximum stress is monotonically increasing/diverging
        while displacement and strain energy have already converged.
        """
        if len(history) < 2:
            return False, ""

        last = history[-1]
        prev = history[-2]

        # Condition for singularity:
        # 1. Strain energy changed by < 1.5%
        # 2. Maximum displacement changed by < 2.0%
        # 3. Maximum von Mises stress INCREASED by > 10.0%
        energy_converged = abs(last.delta_energy_pct) < 1.5
        disp_converged = abs(last.delta_disp_pct) < 2.0
        stress_diverging = last.delta_vm_pct > 10.0

        if energy_converged and disp_converged and stress_diverging:
            msg = (
                "DİKKAT: Gerilme Tekilliği (Singularity) Tespit Edildi!\n"
                "Mesnet kenarı veya keskin köşede maksimum gerilme mesh inceldikçe sınırsız artış gösteriyor. "
                "Toplam şekil değiştirme enerjisi ve deplasmanlar başarıyla yakınsadı. "
                "Mühendislik değerlendirmesi için %95 persentil gerilme (tekillikten arındırılmış) ve deplasman değerleri esas alınmalıdır."
            )
            return True, msg

        return False, ""
