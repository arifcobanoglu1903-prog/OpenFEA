"""
Test Static Equilibrium (Reaksiyon Kuvveti Denge Testi)
Verifies sum(R) + sum(F) == 0 with multi-axial forces, inclined loads, and pressure.
Strict tolerance: equilibrium error < 0.1% per specification.
"""

import os
import sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
import unittest
import numpy as np

from core.geometry.step_loader import StepLoader
from core.meshing.gmsh_wrapper import MeshOptions
from core.fem.materials import MATERIAL_LIBRARY
from core.fem.loads import SurfaceForceLoad, SurfacePressureLoad
from core.fem.boundary_conditions import BoundaryCondition
from core.fem.solvers import SolverSettings
from core.fem.pipeline import StaticAnalysisPipeline


class TestEquilibrium(unittest.TestCase):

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
        cls.face_top = None
        for tag, f in geo.faces.items():
            if abs(f.centroid[0]) < 1e-3:
                cls.face_x0 = tag
            elif abs(f.centroid[0] - 100.0) < 1e-3:
                cls.face_xL = tag
            elif abs(f.centroid[1] - 10.0) < 1e-3:
                cls.face_top = tag

    def test_multiaxial_load_equilibrium(self):
        mat = MATERIAL_LIBRARY["Alüminyum 6061-T6"]
        bcs = [BoundaryCondition(face_tag=self.face_x0, bc_type="Fixed")]

        # Apply multi-axial vector load: F = [2500, -1500, 800] N
        loads = [SurfaceForceLoad(face_tag=self.face_xL, fx=2500.0, fy=-1500.0, fz=800.0)]
        pressures = [SurfacePressureLoad(face_tag=self.face_top, pressure=2.5)]  # 2.5 MPa pressure on top face

        res, mesh = StaticAnalysisPipeline.run(
            step_path=self.step_path,
            material=mat,
            boundary_conditions=bcs,
            surface_forces=loads,
            surface_pressures=pressures,
            mesh_options=MeshOptions(preset="Orta", element_type="Tetra10"),
            solver_settings=SolverSettings(method="Direct"),
        )

        eq = res.equilibrium
        print(f"\n[Multi-axial Equilibrium Test]")
        print(f"  Applied Loads: Fx={eq.sum_fx_applied:.2f} N, Fy={eq.sum_fy_applied:.2f} N, Fz={eq.sum_fz_applied:.2f} N")
        print(f"  Reactions:     Rx={eq.sum_rx:.2f} N, Ry={eq.sum_ry:.2f} N, Rz={eq.sum_rz:.2f} N")
        print(f"  Residual:      dx={eq.error_x:.4e} N, dy={eq.error_y:.4e} N, dz={eq.error_z:.4e} N")
        print(f"  Error Percent: {eq.error_percent:.6f}% (Threshold: < 0.1%)")

        self.assertTrue(eq.is_balanced)
        self.assertLess(eq.error_percent, 0.01)


if __name__ == "__main__":
    unittest.main()
