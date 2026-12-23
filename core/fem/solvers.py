"""
OpenFEA Linear Solvers
Provides Direct (spsolve/SuperLU) and Preconditioned Conjugate Gradient (PCG) with live residual tracking.
"""

from dataclasses import dataclass, field
from typing import Callable, List, Optional, Tuple
import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla


@dataclass
class SolverSettings:
    method: str = "Direct"  # "Direct" or "PCG"
    tolerance: float = 1e-8
    max_iterations: int = 2000
    preconditioner: str = "Jacobi"  # "Jacobi", "ILU", "None"


@dataclass
class SolverResult:
    u: np.ndarray  # Displacement solution vector
    converged: bool
    iterations: int
    residual_history: List[float] = field(default_factory=list)
    solve_time: float = 0.0
    message: str = ""


class LinearSolver:
    """Solves K_ff * u_f = F_f with Direct or PCG methods."""

    @classmethod
    def solve(
        cls,
        K: sp.csr_matrix,
        F: np.ndarray,
        settings: Optional[SolverSettings] = None,
        callback: Optional[Callable[[int, float], None]] = None,
    ) -> SolverResult:
        if settings is None:
            settings = SolverSettings()

        import time
        t0 = time.time()

        if settings.method == "Direct":
            return cls._solve_direct(K, F, t0)
        else:
            return cls._solve_pcg(K, F, settings, callback, t0)

    @classmethod
    def _solve_direct(cls, K: sp.csr_matrix, F: np.ndarray, t0: float) -> SolverResult:
        """Direct sparse solve via SciPy spsolve."""
        try:
            # Using splu or spsolve
            u = spla.spsolve(K, F)
            solve_time = time_elapsed = float(np.round(time_time() - t0, 4)) if 'time_time' in globals() else 0.0
            import time
            solve_time = time.time() - t0

            # Compute residual norm
            r = F - K.dot(u)
            norm_f = np.linalg.norm(F)
            rel_res = float(np.linalg.norm(r) / (norm_f if norm_f > 1e-14 else 1.0))

            return SolverResult(
                u=u,
                converged=True,
                iterations=1,
                residual_history=[rel_res],
                solve_time=solve_time,
                message=f"Doğrudan çözücü başarıyla tamamlandı ({solve_time:.3f} saniye).",
            )
        except Exception as e:
            return SolverResult(
                u=np.zeros(len(F)),
                converged=False,
                iterations=0,
                message=f"Doğrudan çözücü hatası: {str(e)}",
            )

    @classmethod
    def _solve_pcg(
        cls,
        K: sp.csr_matrix,
        F: np.ndarray,
        settings: SolverSettings,
        callback: Optional[Callable[[int, float], None]],
        t0: float,
    ) -> SolverResult:
        """
        Preconditioned Conjugate Gradient (PCG) solver with live residual tracking.
        """
        import time
        n = len(F)
        u = np.zeros(n, dtype=float)

        r = F - K.dot(u)
        norm_r0 = np.linalg.norm(r)
        if norm_r0 < 1e-14:
            return SolverResult(
                u=u,
                converged=True,
                iterations=0,
                residual_history=[0.0],
                solve_time=time.time() - t0,
                message="Başlangıç rezidüsü sıfır; çözüm tamamlandı.",
            )

        # Setup Preconditioner M_inv
        if settings.preconditioner == "Jacobi":
            diag = K.diagonal()
            # Replace small/zero diagonal entries with 1.0
            diag_safe = np.where(np.abs(diag) > 1e-12, diag, 1.0)
            inv_diag = 1.0 / diag_safe

            def apply_precond(v: np.ndarray) -> np.ndarray:
                return inv_diag * v

        elif settings.preconditioner == "ILU":
            try:
                ilu = spla.spilu(K, fill_factor=1.0, drop_tol=1e-4)

                def apply_precond(v: np.ndarray) -> np.ndarray:
                    return ilu.solve(v)
            except Exception:
                # Fallback to Jacobi
                diag = K.diagonal()
                diag_safe = np.where(np.abs(diag) > 1e-12, diag, 1.0)
                inv_diag = 1.0 / diag_safe

                def apply_precond(v: np.ndarray) -> np.ndarray:
                    return inv_diag * v
        else:  # None
            def apply_precond(v: np.ndarray) -> np.ndarray:
                return v

        z = apply_precond(r)
        p = z.copy()
        rz = float(np.dot(r, z))

        res_history = [1.0]
        converged = False

        for k in range(1, settings.max_iterations + 1):
            Ap = K.dot(p)
            pAp = float(np.dot(p, Ap))
            if abs(pAp) < 1e-30:
                break

            alpha = rz / pAp
            u += alpha * p
            r -= alpha * Ap

            norm_r = float(np.linalg.norm(r))
            rel_res = norm_r / norm_r0
            res_history.append(rel_res)

            if callback:
                try:
                    callback(k, rel_res)
                except Exception:
                    pass

            if rel_res < settings.tolerance:
                converged = True
                break

            z = apply_precond(r)
            rz_new = float(np.dot(r, z))
            if abs(rz) < 1e-30:
                break

            beta = rz_new / rz
            p = z + beta * p
            rz = rz_new

        solve_time = time.time() - t0
        status_msg = (
            f"PCG {k} iterasyonda yakınsadı (Rezidü: {res_history[-1]:.2e}, Süre: {solve_time:.3f} s)"
            if converged
            else f"PCG {settings.max_iterations} iterasyonda toleransa ulaşamadı (Son rezidü: {res_history[-1]:.2e})"
        )

        return SolverResult(
            u=u,
            converged=converged,
            iterations=k,
            residual_history=res_history,
            solve_time=solve_time,
            message=status_msg,
        )
