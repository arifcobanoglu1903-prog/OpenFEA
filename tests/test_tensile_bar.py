"""
Test Uniform Tensile Bar (Düzgün Çekme Çubuğu Doğrulaması)
Validates sigma = F/A and delta = FL/AE against analytical solutions.
"""

import os
import sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
import unittest
import numpy as np

from core.geometry.step_loader import StepLoader
from core.meshing.gmsh_wrapper import MeshOptions
from core.fem.materials import MATERIAL_LIBRARY
from core.fem.loads import SurfaceForceLoad
from core.fem.boundary_conditions import BoundaryCondition
from core.fem.solvers import SolverSettings
from core.fem.pipeline import StaticAnalysisPipeline


class TestTensileBar(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        step_dir = os.path.dirname(os.path.abspath(__file__))
        cls.step_path = os.path.join(step_dir, "tensile_bar.step")
        if not os.path.exists(cls.step_path):
            from tests.generate_test_geometries import generate_tensile_bar
            generate_tensile_bar(cls.step_path)

        # Inspect faces to find support face at x=0 and load face at x=100
        geo = StepLoader.load_step(cls.step_path, preview_mesh=False)
        cls.face_x0 = None
        cls.face_xL = None
        for tag, f in geo.faces.items():
            if abs(f.centroid[0]) < 1e-3:
                cls.face_x0 = tag
            elif abs(f.centroid[0] - 100.0) < 1e-3:
                cls.face_xL = tag

        assert cls.face_x0 is not None, "Support face at x=0 not found!"
        assert cls.face_xL is not None, "Load face at x=100 not found!"

    def test_tensile_bar_direct_and_pcg(self):
        mat = MATERIAL_LIBRARY["Yapı Çeliği (S235 / S355)"]
        E = mat.E  # 210000 MPa
        A = 10.0 * 10.0  # 100 mm^2
        L = 100.0  # mm
        F_applied = 10000.0  # N

        analytical_stress = F_applied / A  # 100.0 MPa
        analytical_disp = (F_applied * L) / (A * E)  # ~0.047619 mm

        bcs = [BoundaryCondition(face_tag=self.face_x0, bc_type="Fixed")]
        loads = [SurfaceForceLoad(face_tag=self.face_xL, fx=F_applied, fy=0.0, fz=0.0)]

        for solver_method in ["Direct", "PCG"]:
            mesh_opts = MeshOptions(preset="İnce", element_type="Tetra10")
            solver_opts = SolverSettings(method=solver_method, tolerance=1e-8)

            result, mesh = StaticAnalysisPipeline.run(
                step_path=self.step_path,
                material=mat,
                boundary_conditions=bcs,
                surface_forces=loads,
                mesh_options=mesh_opts,
                solver_settings=solver_opts,
            )

            # Node displacement at load face
            load_face_nodes = mesh.face_to_nodes[self.face_xL]
            computed_disp = float(np.mean(result.ux[load_face_nodes]))
            disp_error_pct = abs(computed_disp - analytical_disp) / analytical_disp * 100.0

            # Mid-span axial stress
            mid_mask = (mesh.nodes[:, 0] > 30.0) & (mesh.nodes[:, 0] < 70.0)
            computed_stress = float(np.mean(result.stresses.nodal_stresses[mid_mask, 0]))
            stress_error_pct = abs(computed_stress - analytical_stress) / analytical_stress * 100.0

            # Reaction balance
            eq = result.equilibrium
            print(f"\n[Tensile Bar ({solver_method})]")
            print(f"  Analitik Sehim:  {analytical_disp:.6f} mm | FEM: {computed_disp:.6f} mm (Hata: {disp_error_pct:.2f}%)")
            print(f"  Analitik Gerilme:{analytical_stress:.2f} MPa | FEM: {computed_stress:.2f} MPa (Hata: {stress_error_pct:.2f}%)")
            print(f"  Reaksiyon Dengesi: Toplam Fx={eq.sum_fx_applied:.1f} N, Toplam Rx={eq.sum_rx:.1f} N (Denge Hatası: {eq.error_percent:.4f}%)")

            # Assertions
            self.assertLess(disp_error_pct, 1.5, f"Displacement error too high for {solver_method}")
            self.assertLess(stress_error_pct, 1.5, f"Stress error too high for {solver_method}")
            self.assertLess(eq.error_percent, 0.05, f"Equilibrium error too high for {solver_method}")
            self.assertTrue(eq.is_balanced)


if __name__ == "__main__":
    unittest.main()
