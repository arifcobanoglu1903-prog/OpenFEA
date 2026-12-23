"""
OpenFEA Gmsh Mesh Generator Wrapper
Handles 1D/2D/3D meshing, element ordering (linear/quadratic), presets, and B-Rep face mapping.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Tuple, Optional, Any
import os
import numpy as np
import gmsh
from core.meshing.quality import QualityChecker, MeshQualityReport


@dataclass
class MeshOptions:
    preset: str = "Orta"  # "Kaba", "Orta", "İnce", "Çok İnce", "Özel"
    element_type: str = "Tetra10"  # "Tetra4", "Tetra10", "Hex8", "Shell_Tri3", "Shell_Tri6", "Shell_Quad4", "Shell_Quad8"
    element_order: int = 2  # 1 or 2
    min_size: Optional[float] = None
    max_size: Optional[float] = None
    curvature_elements: int = 24  # elements per 2*pi
    local_refinements: List[Dict[str, Any]] = field(default_factory=list)
    # Background size field file or callback
    size_field_file: Optional[str] = None


@dataclass
class MeshData:
    nodes: np.ndarray  # (N_nodes, 3) float64
    elements: np.ndarray  # (N_elements, n_nodes_per_elem) int (0-based indices)
    element_type: str  # "Tetra4", "Tetra10", "Hex8", etc.
    element_order: int
    dim: int  # 3 for solid, 2 for shell
    # Face mapping: face_tag (B-Rep int) -> 1D numpy array of 0-based node indices
    face_to_nodes: Dict[int, np.ndarray] = field(default_factory=dict)
    # Face to 2D surface elements (for consistent surface load/pressure integration)
    # face_tag -> array of 2D element node connectivity (0-based)
    face_to_surface_elements: Dict[int, np.ndarray] = field(default_factory=dict)
    quality: Optional[MeshQualityReport] = None


class GmshMeshGenerator:
    """Controls Gmsh session to produce robust 3D solid and 2D shell meshes."""

    @classmethod
    def generate_mesh(cls, step_path: str, options: Optional[MeshOptions] = None) -> MeshData:
        if options is None:
            options = MeshOptions()

        if not gmsh.isInitialized():
            gmsh.initialize()
        gmsh.option.setNumber("General.Verbosity", 1)
        gmsh.model.add("fem_mesh")

        # Import STEP via OpenCASCADE
        gmsh.model.occ.importShapes(step_path)
        gmsh.model.occ.synchronize()

        # Compute model diagonal for automatic sizing
        xmin, ymin, zmin, xmax, ymax, zmax = gmsh.model.getBoundingBox(-1, -1)
        diag = float(np.sqrt((xmax - xmin) ** 2 + (ymax - ymin) ** 2 + (zmax - zmin) ** 2))
        diag = max(diag, 1.0)

        # Determine element sizing
        if options.preset == "Kaba":
            h_nom = diag / 15.0
            h_min = h_nom / 2.0
            h_max = h_nom * 1.5
        elif options.preset == "Orta":
            h_nom = diag / 30.0
            h_min = h_nom / 2.0
            h_max = h_nom * 1.5
        elif options.preset == "İnce":
            h_nom = diag / 50.0
            h_min = h_nom / 2.5
            h_max = h_nom * 1.2
        elif options.preset == "Çok İnce":
            h_nom = diag / 80.0
            h_min = h_nom / 3.0
            h_max = h_nom * 1.1
        else:  # "Özel"
            h_min = options.min_size if options.min_size is not None else diag / 60.0
            h_max = options.max_size if options.max_size is not None else diag / 25.0

        gmsh.option.setNumber("Mesh.MeshSizeMin", max(h_min, 1e-4))
        gmsh.option.setNumber("Mesh.MeshSizeMax", max(h_max, 1e-3))

        # Curvature refinement
        if options.curvature_elements > 0:
            gmsh.option.setNumber("Mesh.MeshSizeFromCurvature", options.curvature_elements)

        # Set element order
        order = options.element_order
        if "10" in options.element_type or "6" in options.element_type or "8" in options.element_type:
            order = 2
        elif "4" in options.element_type or "3" in options.element_type or "Hex8" in options.element_type:
            order = 1
        gmsh.option.setNumber("Mesh.ElementOrder", order)
        gmsh.option.setNumber("Mesh.SecondOrderLinear", 0)  # Curved second-order elements

        # Apply local face refinements if specified
        field_ids = []
        for i, ref in enumerate(options.local_refinements):
            f_tag = ref.get("face_tag")
            f_size = ref.get("size", h_min)
            f_dist = ref.get("dist", h_nom)
            if f_tag is not None:
                # Restrict size on face
                fid = i + 1
                gmsh.model.mesh.field.add("Distance", fid)
                gmsh.model.mesh.field.setNumbers(fid, "FacesList", [f_tag])

                fid_th = fid + 1000
                gmsh.model.mesh.field.add("Threshold", fid_th)
                gmsh.model.mesh.field.setNumber(fid_th, "InField", fid)
                gmsh.model.mesh.field.setNumber(fid_th, "SizeMin", f_size)
                gmsh.model.mesh.field.setNumber(fid_th, "SizeMax", h_max)
                gmsh.model.mesh.field.setNumber(fid_th, "DistMin", f_dist * 0.2)
                gmsh.model.mesh.field.setNumber(fid_th, "DistMax", f_dist)
                field_ids.append(fid_th)

        if field_ids:
            min_field = 9999
            gmsh.model.mesh.field.add("Min", min_field)
            gmsh.model.mesh.field.setNumbers(min_field, "FieldsList", field_ids)
            gmsh.model.mesh.field.setAsBackgroundMesh(min_field)

        # Is this a 2D shell or 3D solid?
        is_shell = "Shell" in options.element_type
        target_dim = 2 if is_shell else 3

        # Hex8 recombine option
        if options.element_type == "Hex8":
            gmsh.option.setNumber("Mesh.RecombineAll", 1)
            gmsh.option.setNumber("Mesh.Algorithm3D", 1)  # Delaunay / Frontal

        # Generate mesh
        try:
            gmsh.model.mesh.generate(target_dim)
            if order == 2:
                gmsh.model.mesh.setOrder(2)
        except Exception as e:
            # Fallback to standard 3D tetra
            gmsh.option.setNumber("Mesh.RecombineAll", 0)
            gmsh.model.mesh.generate(target_dim)

        # Extract all nodes
        node_tags, coord, _ = gmsh.model.mesh.getNodes()
        nodes = np.array(coord, dtype=float).reshape(-1, 3)
        tag_to_idx = {tag: i for i, tag in enumerate(node_tags)}

        # Extract volume or surface elements
        elements_list = []
        actual_elem_type = options.element_type

        if target_dim == 3:
            # Check 3D elements:
            # 4: 4-node tet, 11: 10-node tet, 5: 8-node hex
            elem_types, elem_tags, elem_node_tags = gmsh.model.mesh.getElements(dim=3)
            for etype, etags, enodes in zip(elem_types, elem_tags, elem_node_tags):
                if etype == 4:  # Tetra4
                    conn = np.array(enodes, dtype=int).reshape(-1, 4)
                    elements_list.append(conn)
                    actual_elem_type = "Tetra4"
                elif etype == 11:  # Tetra10
                    conn = np.array(enodes, dtype=int).reshape(-1, 10)
                    elements_list.append(conn)
                    actual_elem_type = "Tetra10"
                elif etype == 5:  # Hex8
                    conn = np.array(enodes, dtype=int).reshape(-1, 8)
                    elements_list.append(conn)
                    actual_elem_type = "Hex8"
        else:  # Shell 2D
            elem_types, elem_tags, elem_node_tags = gmsh.model.mesh.getElements(dim=2)
            for etype, etags, enodes in zip(elem_types, elem_tags, elem_node_tags):
                if etype == 2:  # Tri3
                    conn = np.array(enodes, dtype=int).reshape(-1, 3)
                    elements_list.append(conn)
                    actual_elem_type = "Shell_Tri3"
                elif etype == 9:  # Tri6
                    conn = np.array(enodes, dtype=int).reshape(-1, 6)
                    elements_list.append(conn)
                    actual_elem_type = "Shell_Tri6"
                elif etype == 3:  # Quad4
                    conn = np.array(enodes, dtype=int).reshape(-1, 4)
                    elements_list.append(conn)
                    actual_elem_type = "Shell_Quad4"
                elif etype == 16:  # Quad8
                    conn = np.array(enodes, dtype=int).reshape(-1, 8)
                    elements_list.append(conn)
                    actual_elem_type = "Shell_Quad8"

        if elements_list:
            raw_elements = np.vstack(elements_list)
            # Map node tags to 0-based indices
            elements = np.vectorize(tag_to_idx.get)(raw_elements)
        else:
            elements = np.zeros((0, 4), dtype=int)

        # Extract B-Rep Face mappings
        face_to_nodes: Dict[int, np.ndarray] = {}
        face_to_surface_elements: Dict[int, np.ndarray] = {}

        surfaces = gmsh.model.getEntities(dim=2)
        for _, s_tag in surfaces:
            # Nodes on this surface (includeBoundary=True to include edges & vertices of face)
            s_node_tags, _, _ = gmsh.model.mesh.getNodes(dim=2, tag=s_tag, includeBoundary=True)
            if len(s_node_tags) > 0:
                s_indices = np.array([tag_to_idx[t] for t in s_node_tags if t in tag_to_idx], dtype=int)
                face_to_nodes[s_tag] = np.unique(s_indices)

            # 2D surface elements on this surface (Tri3/Tri6/Quad4/Quad8)
            s_elem_types, _, s_elem_nodes = gmsh.model.mesh.getElements(dim=2, tag=s_tag)
            s_elem_list = []
            for se_type, se_nodes in zip(s_elem_types, s_elem_nodes):
                if se_type == 2:  # Tri3
                    s_elem_list.append(np.array(se_nodes, dtype=int).reshape(-1, 3))
                elif se_type == 9:  # Tri6
                    # Use corner 3 nodes or all 6 nodes
                    s_elem_list.append(np.array(se_nodes, dtype=int).reshape(-1, 6))
                elif se_type == 3:  # Quad4
                    s_elem_list.append(np.array(se_nodes, dtype=int).reshape(-1, 4))
                elif se_type == 16:  # Quad8
                    s_elem_list.append(np.array(se_nodes, dtype=int).reshape(-1, 8))
            if s_elem_list:
                raw_s_elems = np.vstack(s_elem_list)
                mapped_s_elems = np.vectorize(tag_to_idx.get)(raw_s_elems)
                face_to_surface_elements[s_tag] = mapped_s_elems

        # Evaluate mesh quality
        if "Tetra" in actual_elem_type:
            quality = QualityChecker.evaluate_tetra(nodes, elements)
        else:
            quality = None

        mesh_data = MeshData(
            nodes=nodes,
            elements=elements,
            element_type=actual_elem_type,
            element_order=order,
            dim=target_dim,
            face_to_nodes=face_to_nodes,
            face_to_surface_elements=face_to_surface_elements,
            quality=quality,
        )

        gmsh.finalize()
        return mesh_data
