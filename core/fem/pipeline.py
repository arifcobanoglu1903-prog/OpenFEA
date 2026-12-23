"""
OpenFEA Complete Static Analysis Pipeline
Integrates meshing, assembly, boundary conditions, linear solving, and postprocessing.
"""

from typing import List, Optional, Callable, Dict, Any, Tuple
import numpy as np

from core.geometry.step_loader import StepLoader, GeometryModel
from core.meshing.gmsh_wrapper import GmshMeshGenerator, MeshOptions, MeshData
from core.fem.materials import Material, MATERIAL_LIBRARY
from core.fem.assembly import GlobalAssembler
from core.fem.loads import SurfaceForceLoad, SurfacePressureLoad, GravityLoad, LoadAssembler
from core.fem.boundary_conditions import BoundaryCondition, BoundaryConditionHandler
from core.fem.solvers import LinearSolver, SolverSettings, SolverResult
from core.results.postprocessing import PostProcessor, AnalysisResult


class StaticAnalysisPipeline:
    """End-to-end static elastic analysis runner."""

    @classmethod
    def run(
        cls,
        step_path: str,
        material: Material,
        boundary_conditions: List[BoundaryCondition],
        surface_forces: Optional[List[SurfaceForceLoad]] = None,
        surface_pressures: Optional[List[SurfacePressureLoad]] = None,
        gravity: Optional[GravityLoad] = None,
        mesh_options: Optional[MeshOptions] = None,
        solver_settings: Optional[SolverSettings] = None,
        mesh_data_override: Optional[MeshData] = None,
        progress_cb: Optional[Callable[[str, float], None]] = None,
        solver_cb: Optional[Callable[[int, float], None]] = None,
    ) -> Tuple[AnalysisResult, MeshData]:
        if surface_forces is None:
            surface_forces = []
        if surface_pressures is None:
            surface_pressures = []
        if mesh_options is None:
            mesh_options = MeshOptions()
        if solver_settings is None:
            solver_settings = SolverSettings()

        # Step 1: Mesh Generation
        if mesh_data_override is not None:
            mesh = mesh_data_override
            if progress_cb:
                progress_cb("Mevcut sonlu elemanlar ağı kullanılıyor...", 0.2)
        else:
            if progress_cb:
                progress_cb(f"Mesh üretiliyor ({mesh_options.preset}, {mesh_options.element_type})...", 0.1)
            mesh = GmshMeshGenerator.generate_mesh(step_path, mesh_options)

        num_nodes = len(mesh.nodes)
        num_elem = len(mesh.elements)
        if num_nodes == 0 or num_elem == 0:
            raise RuntimeError("Sonlu elemanlar ağı oluşturulamadı! Model veya mesh ayarlarını kontrol ediniz.")

        if progress_cb:
            progress_cb(f"Mesh tamamlandı ({num_nodes} düğüm, {num_elem} eleman). Rijitlik matrisi monte ediliyor...", 0.3)

        # Step 2: Global Stiffness Matrix Assembly
        D = material.get_elastic_D_matrix_3d()
        K_global, volumes = GlobalAssembler.assemble_stiffness_matrix(
            num_nodes=num_nodes,
            nodes=mesh.nodes,
            elements=mesh.elements,
            element_type=mesh.element_type,
            D=D,
        )

        if progress_cb:
            progress_cb("Yükler ve sınır koşulları uygulanıyor...", 0.5)

        # Step 3: Consistent Load Vector Assembly
        F_global = LoadAssembler.assemble_loads(
            num_nodes=num_nodes,
            nodes=mesh.nodes,
            face_to_nodes=mesh.face_to_nodes,
            face_to_surface_elements=mesh.face_to_surface_elements,
            surface_forces=surface_forces,
            surface_pressures=surface_pressures,
            gravity=gravity,
            element_volumes=volumes,
            elements=mesh.elements,
            density=material.rho,
        )

        # Step 4: Boundary Condition Partitioning (DOF Elimination)
        partition = BoundaryConditionHandler.partition_system(
            K_global=K_global,
            F_global=F_global,
            num_nodes=num_nodes,
            face_to_nodes=mesh.face_to_nodes,
            boundary_conditions=boundary_conditions,
        )

        if progress_cb:
            progress_cb(f"Sistem çözülüyor ({solver_settings.method}, {len(partition.free_dofs)} serbestlik derecesi)...", 0.6)

        # Step 5: Linear Solution
        solver_res = LinearSolver.solve(
            K=partition.K_ff,
            F=partition.F_f,
            settings=solver_settings,
            callback=solver_cb,
        )

        if not solver_res.converged:
            raise RuntimeError(f"Çözücü yakınsamadı: {solver_res.message}")

        if progress_cb:
            progress_cb("Yer değiştirmeler yeniden oluşturuluyor ve gerilmeler hesaplanıyor...", 0.85)

        # Step 6: Reconstruct Full Displacements
        u_full = partition.reconstruct_displacement(solver_res.u)

        # Step 7: Postprocessing & Stress Recovery
        result = PostProcessor.process_solution(
            nodes=mesh.nodes,
            elements=mesh.elements,
            element_type=mesh.element_type,
            element_order=mesh.element_order,
            D=D,
            u_full=u_full,
            K_global=K_global,
            F_global=F_global,
            solver_res=solver_res,
            yield_strength=material.yield_strength,
        )

        if progress_cb:
            progress_cb("Analiz başarıyla tamamlandı!", 1.0)

        return result, mesh
