"""
Patch Test (Irons Sabit Gerilme / Şekil Değiştirme Patch Testi)
Applies a known linear displacement field on boundary nodes of a multi-element patch
and verifies that interior nodes reproduce the exact displacement field and constant stress field.
"""

import os
import sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
import unittest
import numpy as np

from core.geometry.step_loader import StepLoader
from core.meshing.gmsh_wrapper import GmshMeshGenerator, MeshOptions
from core.fem.materials import MATERIAL_LIBRARY
from core.fem.boundary_conditions import BoundaryCondition, BoundaryConditionHandler
from core.fem.assembly import GlobalAssembler
from core.fem.solvers import LinearSolver, SolverSettings
from core.results.stress_recovery import StressRecovery


class TestPatch(unittest.TestCase):

    def test_tetra10_patch_test(self):
        # Generate a small mesh of a unit box [0, 10] x [0, 10] x [0, 10]
        step_dir = os.path.dirname(os.path.abspath(__file__))
        step_path = os.path.join(step_dir, "tensile_bar.step")
        if not os.path.exists(step_path):
            from tests.generate_test_geometries import generate_tensile_bar
            generate_tensile_bar(step_path)

        mesh_opts = MeshOptions(preset="Kaba", element_type="Tetra10")
        mesh = GmshMeshGenerator.generate_mesh(step_path, mesh_opts)

        mat = MATERIAL_LIBRARY["Yapı Çeliği (S235 / S355)"]
        D = mat.get_elastic_D_matrix_3d()

        # Define an arbitrary linear displacement field:
        # u(x, y, z) = 1e-3 * (1.5*x + 0.5*y - 0.2*z + 1.0)
        # v(x, y, z) = 1e-3 * (-0.3*x + 2.0*y + 0.4*z + 2.0)
        # w(x, y, z) = 1e-3 * (0.8*x - 0.6*y + 1.2*z - 0.5)
        scale = 1e-4
        A_disp = scale * np.array([
            [1.5,  0.5, -0.2],
            [-0.3, 2.0,  0.4],
            [0.8, -0.6,  1.2],
        ])
        b_disp = scale * np.array([1.0, 2.0, -0.5])

        # Exact displacement at all nodes
        u_exact_nodes = (A_disp @ mesh.nodes.T).T + b_disp  # (N_nodes, 3)
        u_exact_full = u_exact_nodes.reshape(-1)

        # Exact constant strain vector: [exx, eyy, ezz, gxy, gyz, gzx]
        exx = A_disp[0, 0]
        eyy = A_disp[1, 1]
        ezz = A_disp[2, 2]
        gxy = A_disp[0, 1] + A_disp[1, 0]
        gyz = A_disp[1, 2] + A_disp[2, 1]
        gzx = A_disp[2, 0] + A_disp[0, 2]
        strain_exact = np.array([exx, eyy, ezz, gxy, gyz, gzx])
        stress_exact = D @ strain_exact

        # Identify boundary nodes (nodes belonging to any external face)
        bnd_nodes = set()
        for f_tag, f_nodes in mesh.face_to_nodes.items():
            bnd_nodes.update(f_nodes)
        bnd_nodes = np.array(sorted(bnd_nodes), dtype=int)

        # Assemble stiffness matrix
        K_global, _ = GlobalAssembler.assemble_stiffness_matrix(
            num_nodes=len(mesh.nodes),
            nodes=mesh.nodes,
            elements=mesh.elements,
            element_type=mesh.element_type,
            D=D,
        )

        # Prescribe displacements on all boundary nodes
        total_dofs = len(mesh.nodes) * 3
        is_free = np.ones(total_dofs, dtype=bool)
        prescribed_dict = {}
        for n_idx in bnd_nodes:
            for d in range(3):
                dof = n_idx * 3 + d
                prescribed_dict[dof] = u_exact_full[dof]
                is_free[dof] = False

        free_dofs = np.where(is_free)[0]
        prescribed_dofs = np.array(sorted(prescribed_dict.keys()), dtype=int)
        prescribed_vals = np.array([prescribed_dict[d] for d in prescribed_dofs], dtype=float)

        K_ff = K_global[free_dofs, :][:, free_dofs].tocsr()
        K_fp = K_global[free_dofs, :][:, prescribed_dofs].tocsr()
        F_f = -K_fp.dot(prescribed_vals)

        solver_res = LinearSolver.solve(K_ff, F_f, SolverSettings(method="Direct"))
        self.assertTrue(solver_res.converged)

        u_computed_full = np.zeros(total_dofs, dtype=float)
        u_computed_full[free_dofs] = solver_res.u
        u_computed_full[prescribed_dofs] = prescribed_vals

        # Compare computed displacements at interior nodes
        disp_diff = np.max(np.abs(u_computed_full - u_exact_full))

        # Check stresses inside elements
        stresses = StressRecovery.compute_all_stresses(
            nodes=mesh.nodes,
            elements=mesh.elements,
            element_type=mesh.element_type,
            D=D,
            u_full=u_computed_full,
        )
        stress_diff = np.max(np.abs(stresses.element_stresses - stress_exact[np.newaxis, :]))

        print(f"\n[Patch Test Results]")
        print(f"  Interior Nodes Count: {len(free_dofs) // 3}")
        print(f"  Max Displacement Error: {disp_diff:.2e} mm")
        print(f"  Max Constant Stress Error: {stress_diff:.2e} MPa")

        self.assertLess(disp_diff, 1e-7, "Patch test failed: displacement field mismatch")
        self.assertLess(stress_diff, 1e-4, "Patch test failed: constant stress state mismatch")


if __name__ == "__main__":
    unittest.main()
