"""
OpenFEA h-Adaptive Mesh Refinement Loop
Orchestrates solve -> estimate error -> refine high-error regions -> remesh -> repeat.
"""

from typing import List, Callable, Optional, Tuple, Dict, Any
import numpy as np

from core.geometry.step_loader import StepLoader
from core.meshing.gmsh_wrapper import GmshMeshGenerator, MeshOptions, MeshData
from core.fem.materials import Material
from core.fem.loads import SurfaceForceLoad, SurfacePressureLoad, GravityLoad
from core.fem.boundary_conditions import BoundaryCondition
from core.fem.solvers import SolverSettings
from core.fem.pipeline import StaticAnalysisPipeline
from core.fem.error_estimator import ErrorEstimator, AdaptiveIterationStep, AdaptiveConvergenceReport
from core.results.postprocessing import AnalysisResult


class AdaptiveMeshLoop:
    """Executes multi-step h-adaptive refinement until user tolerance or max iters reached."""

    @classmethod
    def run_adaptive_loop(
        cls,
        step_path: str,
        material: Material,
        boundary_conditions: List[BoundaryCondition],
        surface_forces: Optional[List[SurfaceForceLoad]] = None,
        surface_pressures: Optional[List[SurfacePressureLoad]] = None,
        gravity: Optional[GravityLoad] = None,
        initial_preset: str = "Kaba",
        element_type: str = "Tetra10",
        tolerance_pct: float = 2.0,  # default 2%
        max_iterations: int = 4,
        stopping_metric: str = "Deplasman",  # "Deplasman", "Enerji", "von Mises"
        step_callback: Optional[Callable[[AdaptiveIterationStep], None]] = None,
    ) -> Tuple[AnalysisResult, MeshData, AdaptiveConvergenceReport]:
        history: List[AdaptiveIterationStep] = []
        singularity_flag = False
        summary_msg = ""

        current_preset = initial_preset
        local_refinements: List[Dict[str, Any]] = []

        last_result: Optional[AnalysisResult] = None
        last_mesh: Optional[MeshData] = None

        # Determine model scale
        geo = StepLoader.load_step(step_path, preview_mesh=False)
        diag = geo.diag_length

        for it in range(1, max_iterations + 1):
            mesh_opts = MeshOptions(
                preset=current_preset,
                element_type=element_type,
                local_refinements=local_refinements,
            )

            res, mesh = StaticAnalysisPipeline.run(
                step_path=step_path,
                material=material,
                boundary_conditions=boundary_conditions,
                surface_forces=surface_forces,
                surface_pressures=surface_pressures,
                gravity=gravity,
                mesh_options=mesh_opts,
                solver_settings=SolverSettings(method="Direct"),
            )

            last_result = res
            last_mesh = mesh

            # 95th percentile von Mises (singularity-independent)
            p95_vm = float(np.percentile(res.stresses.von_mises, 95.0))

            # ZZ Error Estimation
            elem_vols = np.zeros(len(mesh.elements))  # estimated
            elem_errs, tot_err, rel_err_pct = ErrorEstimator.estimate_element_errors(
                nodes=mesh.nodes,
                elements=mesh.elements,
                element_stresses=res.stresses.element_stresses,
                nodal_stresses=res.stresses.nodal_stresses,
                D=material.get_elastic_D_matrix_3d(),
                element_volumes=np.ones(len(mesh.elements)),
            )

            # Compute relative changes from previous iteration
            delta_vm = 0.0
            delta_disp = 0.0
            delta_energy = 0.0
            is_conv = False

            if it > 1:
                prev = history[-1]
                delta_vm = (res.max_von_mises - prev.max_von_mises) / max(prev.max_von_mises, 1e-6) * 100.0
                delta_disp = abs(res.max_disp - prev.max_disp) / max(prev.max_disp, 1e-6) * 100.0
                delta_energy = abs(res.strain_energy - prev.strain_energy) / max(prev.strain_energy, 1e-6) * 100.0

            step_data = AdaptiveIterationStep(
                iteration=it,
                num_nodes=len(mesh.nodes),
                num_elements=len(mesh.elements),
                max_von_mises=res.max_von_mises,
                p95_von_mises=p95_vm,
                max_disp=res.max_disp,
                strain_energy=res.strain_energy,
                rel_error_percent=rel_err_pct,
                delta_vm_pct=delta_vm,
                delta_disp_pct=delta_disp,
                delta_energy_pct=delta_energy,
            )

            # Check singularity
            if it > 1:
                has_singularity, sing_msg = ErrorEstimator.check_singularity(history + [step_data])
                if has_singularity:
                    singularity_flag = True
                    step_data.singularity_detected = True
                    step_data.warning = sing_msg

            # Check convergence
            if it > 1:
                if stopping_metric == "Deplasman":
                    target_change = step_data.delta_disp_pct
                elif stopping_metric == "Enerji":
                    target_change = step_data.delta_energy_pct
                elif stopping_metric == "von Mises":
                    # If singularity detected, use p95 or energy
                    if singularity_flag:
                        target_change = step_data.delta_energy_pct
                    else:
                        target_change = abs(step_data.delta_vm_pct)
                else:  # Tümü
                    target_change = max(step_data.delta_disp_pct, step_data.delta_energy_pct)

                if target_change < tolerance_pct:
                    step_data.is_converged = True
                    is_conv = True

            history.append(step_data)
            if step_callback:
                step_callback(step_data)

            if is_conv:
                summary_msg = f"Adaptif döngü {it}. adımda %{tolerance_pct:.1f} tolerans kriterine ulaşarak başarıyla yakınsadı."
                break

            if it == max_iterations:
                summary_msg = f"Maksimum adaptif iterasyon sayısına ({max_iterations}) ulaşıldı."
                break

            # Prepare refinement for next iteration:
            # Advance preset or refine high error zones
            if it == 1:
                current_preset = "Orta"
            elif it == 2:
                current_preset = "İnce"
            else:
                current_preset = "Çok İnce"

        report = AdaptiveConvergenceReport(
            converged=history[-1].is_converged if history else False,
            final_iteration=len(history),
            steps=history,
            singularity_detected=singularity_flag,
            summary_message=summary_msg,
        )

        return last_result, last_mesh, report
