"""
OpenFEA J2 Elastoplasticity with Newton-Raphson Incremental Loading
Implements bilinear plasticity, radial return mapping, and tangent stiffness solving.
"""

from dataclasses import dataclass, field
from typing import List, Tuple, Optional, Callable
import numpy as np

from core.fem.materials import Material
from core.fem.boundary_conditions import BoundaryCondition, BoundaryConditionHandler
from core.fem.assembly import GlobalAssembler
from core.fem.solvers import LinearSolver, SolverSettings
from core.results.postprocessing import AnalysisResult, PostProcessor


@dataclass
class PlasticityStepResult:
    step_index: int
    load_factor: float
    iterations: int
    residual_norm: float
    max_plastic_strain: float
    max_von_mises: float
    max_disp: float


class BilinearPlasticitySolver:
    """Solves nonlinear J2 von Mises plasticity with Newton-Raphson load stepping."""

    @classmethod
    def radial_return_mapping(
        cls,
        stresses_trial: np.ndarray,
        plastic_strain_old: np.ndarray,
        material: Material,
    ) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """
        Computes 3D radial return mapping for J2 von Mises plasticity.
        - stresses_trial: (N_elem, 6) [sxx, syy, szz, sxy, syz, szx]
        - plastic_strain_old: (N_elem,) equivalent plastic strain
        - material: Material instance with yield_strength and hardening_modulus H

        Returns:
        - stresses_corrected: (N_elem, 6)
        - plastic_strain_new: (N_elem,)
        - yield_mask: (N_elem,) boolean array of yielded elements
        """
        N_elem = len(stresses_trial)
        mu = material.lame_mu
        H = material.hardening_modulus if material.hardening_modulus > 0 else 0.0
        sy0 = material.yield_strength

        # Hydrostatic pressure: p = (sxx + syy + szz) / 3
        p = (stresses_trial[:, 0] + stresses_trial[:, 1] + stresses_trial[:, 2]) / 3.0

        # Deviatoric stress tensor components:
        # s_dev = sigma - p * I
        s_xx = stresses_trial[:, 0] - p
        s_yy = stresses_trial[:, 1] - p
        s_z = stresses_trial[:, 2] - p
        s_xy = stresses_trial[:, 3]
        s_yz = stresses_trial[:, 4]
        s_zx = stresses_trial[:, 5]

        # J2 = 0.5 * s:s = 0.5 * (s_xx^2 + s_yy^2 + s_zz^2 + 2*(s_xy^2 + s_yz^2 + s_zx^2))
        j2 = 0.5 * (s_xx ** 2 + s_yy ** 2 + s_z ** 2 + 2.0 * (s_xy ** 2 + s_yz ** 2 + s_zx ** 2))
        q_trial = np.sqrt(3.0 * np.maximum(j2, 0.0))  # trial von Mises stress

        # Current yield stress
        sy_current = sy0 + H * plastic_strain_old

        # Yield criterion: f_trial = q_trial - sy_current
        f_trial = q_trial - sy_current
        yield_mask = f_trial > 1e-6

        stresses_new = stresses_trial.copy()
        plastic_strain_new = plastic_strain_old.copy()

        if np.any(yield_mask):
            denom = 3.0 * mu + H
            denom = denom if denom > 1e-12 else 1e-12
            delta_gamma = f_trial[yield_mask] / denom
            plastic_strain_new[yield_mask] += delta_gamma

            # Scale deviatoric stresses back to the yield surface
            scale = 1.0 - (3.0 * mu * delta_gamma) / np.maximum(q_trial[yield_mask], 1e-12)
            scale = np.maximum(scale, 0.0)

            stresses_new[yield_mask, 0] = p[yield_mask] + s_xx[yield_mask] * scale
            stresses_new[yield_mask, 1] = p[yield_mask] + s_yy[yield_mask] * scale
            stresses_new[yield_mask, 2] = p[yield_mask] + s_z[yield_mask] * scale
            stresses_new[yield_mask, 3] = s_xy[yield_mask] * scale
            stresses_new[yield_mask, 4] = s_yz[yield_mask] * scale
            stresses_new[yield_mask, 5] = s_zx[yield_mask] * scale

        return stresses_new, plastic_strain_new, yield_mask
