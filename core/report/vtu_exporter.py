"""
OpenFEA ParaView VTU/VTK Exporter
Exports full 3D unstructured grid mesh and fields for ParaView post-processing.
"""

import os
import numpy as np
import pyvista as pv
import vtk
from core.results.postprocessing import AnalysisResult


class VtuExporter:
    """Exports 3D solid FEA results to VTK Unstructured Grid (.vtu)."""

    @classmethod
    def export_vtu(cls, filepath: str, result: AnalysisResult):
        os.makedirs(os.path.dirname(os.path.abspath(filepath)), exist_ok=True)
        nodes = result.nodes
        elements = result.elements
        elem_type = result.element_type
        nodes_per_elem = elements.shape[1]

        # Determine VTK cell type
        if "Tetra10" in elem_type or nodes_per_elem == 10:
            vtk_type = vtk.VTK_QUADRATIC_TETRA  # 24
        elif "Hex8" in elem_type or nodes_per_elem == 8:
            vtk_type = vtk.VTK_HEXAHEDRON  # 12
        else:
            vtk_type = vtk.VTK_TETRA  # 10

        # Construct PyVista cell array: [n_nodes, id0, id1, ..., n_nodes, ...]
        n_elem = len(elements)
        cell_types = np.full(n_elem, vtk_type, dtype=np.uint8)
        padding = np.full((n_elem, 1), nodes_per_elem, dtype=int)
        cells = np.hstack([padding, elements]).ravel()

        grid = pv.UnstructuredGrid(cells, cell_types, nodes)

        # Attach Point Data (Nodal Results)
        grid.point_data["Displacement"] = np.column_stack([result.ux, result.uy, result.uz])
        grid.point_data["Displacement_Magnitude"] = result.u_mag
        grid.point_data["von_Mises_Stress"] = result.stresses.von_mises
        grid.point_data["Principal_Stress_S1"] = result.stresses.s1
        grid.point_data["Principal_Stress_S2"] = result.stresses.s2
        grid.point_data["Principal_Stress_S3"] = result.stresses.s3
        grid.point_data["Factor_of_Safety"] = result.stresses.factor_of_safety
        grid.point_data["Reactions"] = result.reactions

        # Attach Cell Data (Element Stresses)
        if len(result.stresses.element_von_mises) == n_elem:
            grid.cell_data["Element_von_Mises"] = result.stresses.element_von_mises

        grid.save(filepath)
        return filepath
