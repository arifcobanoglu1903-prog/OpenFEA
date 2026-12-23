"""
OpenFEA STEP Geometry Loader and Face Mapper
Integrates with Gmsh OpenCASCADE kernel to extract B-Rep faces and metadata.
"""

from dataclasses import dataclass, field
from typing import List, Dict, Tuple, Optional
import numpy as np
import gmsh


@dataclass
class FaceInfo:
    tag: int
    area: float
    centroid: Tuple[float, float, float]
    normal: Tuple[float, float, float]
    bbox: Tuple[float, float, float, float, float, float]


@dataclass
class GeometryModel:
    filepath: str
    name: str
    bbox: Tuple[float, float, float, float, float, float]
    diag_length: float
    faces: Dict[int, FaceInfo] = field(default_factory=dict)
    # Surface visualization mesh data:
    # nodes: Nx3 coordinates
    # faces_cells: cell connectivity for pyvista
    # face_tags_per_cell: 1D array of face tags corresponding to each cell
    nodes: np.ndarray = field(default_factory=lambda: np.zeros((0, 3)))
    cells: np.ndarray = field(default_factory=lambda: np.zeros(0, dtype=int))
    cell_face_tags: np.ndarray = field(default_factory=lambda: np.zeros(0, dtype=int))


class StepLoader:
    """Handles loading STEP models, querying B-Rep entities, and generating preview mesh."""

    @staticmethod
    def load_step(filepath: str, preview_mesh: bool = True) -> GeometryModel:
        """Loads a STEP file and extracts geometry metadata."""
        if not gmsh.isInitialized():
            gmsh.initialize()
        gmsh.option.setNumber("General.Verbosity", 0)
        gmsh.model.add("step_geometry")

        # Import STEP via OpenCASCADE
        shapes = gmsh.model.occ.importShapes(filepath)
        gmsh.model.occ.synchronize()

        # Get overall bounding box
        # gmsh.model.getBoundingBox(dim, tag)
        xmin, ymin, zmin, xmax, ymax, zmax = gmsh.model.getBoundingBox(-1, -1)
        diag = float(np.sqrt((xmax - xmin) ** 2 + (ymax - ymin) ** 2 + (zmax - zmin) ** 2))

        # Query all 2D surfaces
        surfaces = gmsh.model.getEntities(dim=2)
        faces_dict: Dict[int, FaceInfo] = {}

        for dim, tag in surfaces:
            # Face bounding box
            f_xmin, f_ymin, f_zmin, f_xmax, f_ymax, f_zmax = gmsh.model.getBoundingBox(dim, tag)
            f_bbox = (f_xmin, f_ymin, f_zmin, f_xmax, f_ymax, f_zmax)

            # Center of mass and area
            mass = gmsh.model.occ.getMass(dim, tag)
            com = gmsh.model.occ.getCenterOfMass(dim, tag)
            centroid = (float(com[0]), float(com[1]), float(com[2]))

            # Normal vector at parametric center (u_mid, v_mid)
            param_bounds = gmsh.model.getParametrizationBounds(dim, tag)
            u_mid = 0.5 * (param_bounds[0][0] + param_bounds[1][0])
            v_mid = 0.5 * (param_bounds[0][1] + param_bounds[1][1])
            try:
                # Normal vector
                norm = gmsh.model.getNormal(tag, [u_mid, v_mid])
                norm_vec = np.array(norm[:3], dtype=float)
                norm_len = np.linalg.norm(norm_vec)
                if norm_len > 1e-12:
                    norm_vec /= norm_len
                else:
                    norm_vec = np.array([0.0, 0.0, 1.0])
            except Exception:
                norm_vec = np.array([0.0, 0.0, 1.0])

            faces_dict[tag] = FaceInfo(
                tag=tag,
                area=float(mass),
                centroid=centroid,
                normal=(float(norm_vec[0]), float(norm_vec[1]), float(norm_vec[2])),
                bbox=f_bbox,
            )

        # Generate lightweight surface triangulation preview for visualization
        nodes_arr = np.zeros((0, 3), dtype=float)
        cells_list = []
        cell_tags_list = []

        if preview_mesh and len(surfaces) > 0:
            # Set coarse preview mesh
            gmsh.option.setNumber("Mesh.MeshSizeMin", max(diag / 50.0, 1e-4))
            gmsh.option.setNumber("Mesh.MeshSizeMax", max(diag / 20.0, 1e-3))
            gmsh.model.mesh.generate(2)

            # Extract 2D mesh per surface
            node_tags, coord, _ = gmsh.model.mesh.getNodes()
            coords = np.array(coord, dtype=float).reshape(-1, 3)
            # Map node tags to 0-based indices
            tag_to_idx = {tag: i for i, tag in enumerate(node_tags)}
            nodes_arr = coords

            for dim, tag in surfaces:
                # Triangle elements (type 2)
                elem_types, elem_tags, elem_node_tags = gmsh.model.mesh.getElements(dim=dim, tag=tag)
                for etype, etags, enodes in zip(elem_types, elem_tags, elem_node_tags):
                    if etype == 2:  # 3-node triangle
                        tri_nodes = np.array(enodes).reshape(-1, 3)
                        for tri in tri_nodes:
                            cells_list.extend([3, tag_to_idx[tri[0]], tag_to_idx[tri[1]], tag_to_idx[tri[2]]])
                            cell_tags_list.append(tag)
                    elif etype == 3:  # 4-node quad
                        quad_nodes = np.array(enodes).reshape(-1, 4)
                        for q in quad_nodes:
                            # Split quad into two triangles for robust preview
                            cells_list.extend([3, tag_to_idx[q[0]], tag_to_idx[q[1]], tag_to_idx[q[2]]])
                            cells_list.extend([3, tag_to_idx[q[0]], tag_to_idx[q[2]], tag_to_idx[q[3]]])
                            cell_tags_list.extend([tag, tag])

        import os
        name = os.path.splitext(os.path.basename(filepath))[0]
        model = GeometryModel(
            filepath=filepath,
            name=name,
            bbox=(xmin, ymin, zmin, xmax, ymax, zmax),
            diag_length=diag,
            faces=faces_dict,
            nodes=nodes_arr,
            cells=np.array(cells_list, dtype=int),
            cell_face_tags=np.array(cell_tags_list, dtype=int),
        )

        gmsh.finalize()
        return model
