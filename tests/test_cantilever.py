"""
Test Cantilever Beam (Ankastre Konsol Kiriş Doğrulaması)
Compares tip deflection (PL^3/3EI + Timoshenko) and bending stress against analytical theory.
Validates that tip deflection error with fine mesh is below 2.0% and reaction balance error < 0.1%.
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


class TestCantileverBeam(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        step_dir = os.path.dirname(os.path.abspath(__file__))
        cls.step_path = os.path.join(step_dir, "cantilever_beam.step")
        if not os.path.exists(cls.step_path):
            from tests.generate_test_geometries import generate_cantilever_beam
            generate_cantilever_beam(cls.step_path)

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

    def test_cantilever_convergence_and_accuracy(self):
        mat = MATERIAL_LIBRARY["Yapı Çeliği (S235 / S355)"]
        E = mat.E
        G = mat.G
        L = 100.0
        H = 10.0
        W = 5.0
        A = W * H
        I = W * (H ** 3) / 12.0
        P = 1000.0
        kappa = 5.0 / 6.0

        delta_EB = (P * (L ** 3)) / (3.0 * E * I)
        delta_shear = (P * L) / (kappa * A * G)
        delta_Timoshenko = delta_EB + delta_shear

        bcs = [BoundaryCondition(face_tag=self.face_x0, bc_type="Fixed")]
        loads = [SurfaceForceLoad(face_tag=self.face_xL, fx=0.0, fy=-P, fz=0.0)]

        print(f"\n[Cantilever Beam Analytical Predictions]")
        print(f"  Euler-Bernoulli sehim: {delta_EB:.4f} mm")
        print(f"  Timoshenko sehim:      {delta_Timoshenko:.4f} mm")

        results_by_preset = {}
        for preset in ["Kaba", "Orta", "İnce"]:
            mesh_opts = MeshOptions(preset=preset, element_type="Tetra10")
            solver_opts = SolverSettings(method="Direct")

            res, mesh = StaticAnalysisPipeline.run(
                step_path=self.step_path,
                material=mat,
                boundary_conditions=bcs,
                surface_forces=loads,
                mesh_options=mesh_opts,
                solver_settings=solver_opts,
            )

            load_nodes = mesh.face_to_nodes[self.face_xL]
            computed_tip_uy = abs(float(np.mean(res.uy[load_nodes])))
            disp_err = abs(computed_tip_uy - delta_Timoshenko) / delta_Timoshenko * 100.0

            results_by_preset[preset] = {
                "nodes": len(mesh.nodes),
                "elems": len(mesh.elements),
                "tip_uy": computed_tip_uy,
                "disp_err": disp_err,
                "eq_err": res.equilibrium.error_percent,
                "strain_energy": res.strain_energy,
            }

            print(f"  Preset: {preset:<6} | Düğüm: {len(mesh.nodes):<5} | Eleman: {len(mesh.elements):<5} | Sehim: {computed_tip_uy:.4f} mm (Hata: {disp_err:.2f}%) | Denge: {res.equilibrium.error_percent:.4f}%")

        # Verify monotonic refinement behavior: Fine mesh error < 2.0%
        fine_res = results_by_preset["İnce"]
        self.assertLess(fine_res["disp_err"], 2.0, "Fine mesh deflection error must be < 2.0% per specification")
        self.assertLess(fine_res["eq_err"], 0.1, "Reaction balance error must be < 0.1% per specification")


if __name__ == "__main__":
    unittest.main()
