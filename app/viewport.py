"""
OpenFEA 3D Viewport
Integrates PyVistaQt QtInteractor for CAD visualization, surface picking, mesh display, and result contours.
"""

from typing import Optional, Set, Dict, List, Any
import numpy as np
from PySide6.QtWidgets import QWidget, QVBoxLayout
from PySide6.QtCore import Signal
import pyvista as pv
from pyvistaqt import QtInteractor
import vtk

from core.geometry.step_loader import GeometryModel
from core.meshing.gmsh_wrapper import MeshData
from core.results.postprocessing import AnalysisResult


class ViewportWidget(QWidget):
    """Interactive 3D VTK Viewport using PyVistaQt."""

    face_picked = Signal(int)
    probe_picked = Signal(dict)

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        # PyVistaQt Interactor
        self.plotter = QtInteractor(self)
        layout.addWidget(self.plotter.interactor)

        # Visual settings
        self.plotter.set_background("#18181f")
        self.plotter.add_axes(color="#e0e0e0")

        # Internal state
        self.geometry_model: Optional[GeometryModel] = None
        self.mesh_data: Optional[MeshData] = None
        self.analysis_result: Optional[AnalysisResult] = None
        self.selected_faces: Set[int] = set()

        # Actors
        self.geom_actor = None
        self.highlight_actors: Dict[int, Any] = {}
        self.mesh_actor = None
        self.result_actor = None
        self.glyph_actors: List[Any] = []
        self.scalar_bar_actor = None

        # Mode: "geometry", "mesh", "results"
        self.current_mode = "geometry"
        self.active_scalar_field = "von_mises"

        # Enable surface picking
        self.plotter.enable_cell_picking(
            callback=self._on_cell_picked,
            show_message=False,
            show_frustum=False,
            color=None,
        )

    def set_mode(self, mode: str):
        self.current_mode = mode

    def load_geometry(self, model: GeometryModel):
        """Loads and displays the CAD B-Rep surface preview mesh."""
        self.geometry_model = model
        self.mesh_data = None
        self.analysis_result = None
        self.selected_faces.clear()
        self.plotter.clear()
        self.plotter.add_axes(color="#e0e0e0")

        if len(model.nodes) == 0 or len(model.cells) == 0:
            return

        # Build PyVista PolyData for preview
        poly = pv.PolyData(model.nodes, model.cells)
        poly.cell_data["FaceTag"] = model.cell_face_tags

        self.geom_actor = self.plotter.add_mesh(
            poly,
            color="#64748b",
            show_edges=True,
            edge_color="#334155",
            smooth_shading=True,
            specular=0.2,
            pickable=True,
            name="cad_geometry",
        )
        self.plotter.reset_camera()

    def show_mesh(self, mesh: MeshData):
        """Displays 3D volume mesh with visible wireframe edges."""
        self.mesh_data = mesh
        self.plotter.clear()
        self.plotter.add_axes(color="#e0e0e0")

        nodes = mesh.nodes
        elements = mesh.elements
        nodes_per_elem = elements.shape[1]

        if "Tetra10" in mesh.element_type or nodes_per_elem == 10:
            vtk_type = vtk.VTK_QUADRATIC_TETRA
        elif "Hex8" in mesh.element_type or nodes_per_elem == 8:
            vtk_type = vtk.VTK_HEXAHEDRON
        else:
            vtk_type = vtk.VTK_TETRA

        n_elem = len(elements)
        cell_types = np.full(n_elem, vtk_type, dtype=np.uint8)
        padding = np.full((n_elem, 1), nodes_per_elem, dtype=int)
        cells = np.hstack([padding, elements]).ravel()

        grid = pv.UnstructuredGrid(cells, cell_types, nodes)
        self.mesh_actor = self.plotter.add_mesh(
            grid,
            color="#475569",
            show_edges=True,
            edge_color="#94a3b8",
            line_width=1.0,
            opacity=0.9,
            name="volume_mesh",
        )
        self.plotter.reset_camera()

    def show_results(
        self,
        result: AnalysisResult,
        field_name: str = "von_mises",
        warp_factor: float = 0.0,
        cmap: str = "turbo",
        clip_axis: Optional[str] = None,
        clip_percent: float = 50.0,
    ):
        """Visualizes FEA results (contours, deformed shape, clipping)."""
        self.analysis_result = result
        self.active_scalar_field = field_name
        self.plotter.clear()
        self.plotter.add_axes(color="#e0e0e0")

        nodes = result.nodes
        elements = result.elements
        nodes_per_elem = elements.shape[1]

        if "Tetra10" in result.element_type or nodes_per_elem == 10:
            vtk_type = vtk.VTK_QUADRATIC_TETRA
        elif "Hex8" in result.element_type or nodes_per_elem == 8:
            vtk_type = vtk.VTK_HEXAHEDRON
        else:
            vtk_type = vtk.VTK_TETRA

        n_elem = len(elements)
        cell_types = np.full(n_elem, vtk_type, dtype=np.uint8)
        padding = np.full((n_elem, 1), nodes_per_elem, dtype=int)
        cells = np.hstack([padding, elements]).ravel()

        grid = pv.UnstructuredGrid(cells, cell_types, nodes)

        # Assign point fields
        grid.point_data["Displacement"] = np.column_stack([result.ux, result.uy, result.uz])
        grid.point_data["Deplasman (mm)"] = result.u_mag
        grid.point_data["Ux (mm)"] = result.ux
        grid.point_data["Uy (mm)"] = result.uy
        grid.point_data["Uz (mm)"] = result.uz
        grid.point_data["von Mises (MPa)"] = result.stresses.von_mises
        grid.point_data["Asal Gerilme S1 (MPa)"] = result.stresses.s1
        grid.point_data["Asal Gerilme S3 (MPa)"] = result.stresses.s3
        grid.point_data["Emniyet Katsayısı"] = result.stresses.factor_of_safety

        field_title_map = {
            "von_mises": "von Mises (MPa)",
            "u_mag": "Deplasman (mm)",
            "ux": "Ux (mm)",
            "uy": "Uy (mm)",
            "uz": "Uz (mm)",
            "s1": "Asal Gerilme S1 (MPa)",
            "s3": "Asal Gerilme S3 (MPa)",
            "fos": "Emniyet Katsayısı",
        }
        active_title = field_title_map.get(field_name, "von Mises (MPa)")

        # Deformed shape warp
        render_grid = grid
        if warp_factor > 0.0:
            # Automatic auto-scaling: if warp factor slider is 1-100, scale relative to model size
            model_diag = float(np.linalg.norm(np.ptp(nodes, axis=0)))
            max_disp = result.max_disp if result.max_disp > 1e-12 else 1.0
            auto_scale = (model_diag * 0.1) / max_disp
            actual_factor = warp_factor * (auto_scale / 20.0)
            render_grid = grid.warp_by_vector("Displacement", factor=actual_factor)

        # Dynamic clip plane
        if clip_axis in ("X", "Y", "Z"):
            normal_dict = {"X": [1, 0, 0], "Y": [0, 1, 0], "Z": [0, 0, 1]}
            bounds = render_grid.bounds
            axis_idx = {"X": 0, "Y": 2, "Z": 4}[clip_axis]
            min_val = bounds[axis_idx]
            max_val = bounds[axis_idx + 1]
            origin_val = min_val + (max_val - min_val) * (clip_percent / 100.0)
            origin = [0.0, 0.0, 0.0]
            origin[["X", "Y", "Z"].index(clip_axis)] = origin_val
            render_grid = render_grid.clip(normal=normal_dict[clip_axis], origin=origin)

        # Invert colormap for FOS (red is low safety factor, green is high)
        active_cmap = "turbo_r" if field_name == "fos" else cmap

        self.result_actor = self.plotter.add_mesh(
            render_grid,
            scalars=active_title,
            cmap=active_cmap,
            show_edges=True,
            edge_color="#1f2937",
            line_width=0.5,
            scalar_bar_args={
                "title": active_title,
                "color": "#f3f4f6",
                "vertical": True,
                "width": 0.08,
                "height": 0.45,
                "position_x": 0.88,
                "position_y": 0.28,
            },
            name="fea_results",
        )
        self.plotter.reset_camera()

    def set_selected_faces(self, face_tags: Set[int]):
        """Highlights the selected face(s) in orange/yellow in the 3D scene."""
        self.selected_faces = set(face_tags)
        # Clear existing highlight actors
        for act in self.highlight_actors.values():
            self.plotter.remove_actor(act)
        self.highlight_actors.clear()

        if self.geometry_model is None or len(self.selected_faces) == 0:
            return

        poly = pv.PolyData(self.geometry_model.nodes, self.geometry_model.cells)
        cell_tags = self.geometry_model.cell_face_tags

        for f_tag in self.selected_faces:
            mask = cell_tags == f_tag
            if not np.any(mask):
                continue
            # Extract cells for this face
            sub_poly = poly.extract_cells(mask)
            act = self.plotter.add_mesh(
                sub_poly,
                color="#f59e0b",  # Amber / orange highlight
                show_edges=True,
                edge_color="#d97706",
                line_width=2.0,
                name=f"highlight_face_{f_tag}",
            )
            self.highlight_actors[f_tag] = act

    def _on_cell_picked(self, picked_cell):
        """Callback when a cell is clicked in the viewport."""
        if self.current_mode == "geometry" and self.geometry_model is not None:
            # Query clicked point or cell
            picker = self.plotter.picker
            cell_id = picker.GetCellId()
            if cell_id >= 0 and cell_id < len(self.geometry_model.cell_face_tags):
                tag = int(self.geometry_model.cell_face_tags[cell_id])
                if tag > 0:
                    self.face_picked.emit(tag)
        elif self.current_mode == "results" and self.analysis_result is not None:
            # Probe point
            picker = self.plotter.picker
            pos = picker.GetPickPosition()
            if pos is not None:
                # Find nearest node
                dists = np.linalg.norm(self.analysis_result.nodes - np.array(pos), axis=1)
                nearest_idx = int(np.argmin(dists))
                probe_data = {
                    "node_id": nearest_idx + 1,
                    "coords": self.analysis_result.nodes[nearest_idx],
                    "von_mises": self.analysis_result.stresses.von_mises[nearest_idx],
                    "disp": self.analysis_result.u_mag[nearest_idx],
                    "fos": self.analysis_result.stresses.factor_of_safety[nearest_idx],
                }
                self.probe_picked.emit(probe_data)

    def show_load_arrows(self, face_centroids: np.ndarray, force_vectors: np.ndarray, scale: float = 1.0) -> None:
        """Display force load arrows at face centroids."""
        try:
            self.plotter.remove_actor("load_arrows", render=False)
        except Exception:
            pass
        if len(face_centroids) == 0:
            return
        magnitudes = np.linalg.norm(force_vectors, axis=1, keepdims=True)
        magnitudes = np.where(magnitudes < 1e-15, 1.0, magnitudes)
        directions = force_vectors / magnitudes
        pts = pv.PolyData(face_centroids)
        pts["vectors"] = directions * scale
        pts["magnitudes"] = magnitudes.flatten()
        arrows = pts.glyph(orient="vectors", scale="magnitudes", factor=1.0, geom=pv.Arrow())
        self.plotter.add_mesh(arrows, color="#ef4444", name="load_arrows", render=False)
        self.plotter.render()

    def show_support_markers(self, face_centroids: np.ndarray) -> None:
        """Display fixed support cone markers at face centroids."""
        try:
            self.plotter.remove_actor("support_markers", render=False)
        except Exception:
            pass
        if len(face_centroids) == 0:
            return
        pts = pv.PolyData(face_centroids)
        cones = pts.glyph(geom=pv.Cone(), factor=2.0)
        self.plotter.add_mesh(cones, color="#3b82f6", name="support_markers", render=False)
        self.plotter.render()

    def clear_bc_visuals(self) -> None:
        """Remove all boundary condition visualization actors."""
        for actor_name in ["load_arrows", "support_markers"]:
            try:
                self.plotter.remove_actor(actor_name, render=False)
            except Exception:
                pass
        self.plotter.render()

