"""
OpenFEA Load Definitions and Consistent Nodal Load Assembly
Handles surface total force, surface normal pressure, and gravity loads.
"""

from dataclasses import dataclass, field
from typing import List, Dict, Optional, Tuple
import numpy as np


@dataclass
class SurfaceForceLoad:
    face_tag: int
    fx: float = 0.0  # N
    fy: float = 0.0  # N
    fz: float = 0.0  # N


@dataclass
class SurfacePressureLoad:
    face_tag: int
    pressure: float = 0.0  # MPa (positive is compressive, acting inward along -normal)


@dataclass
class GravityLoad:
    gx: float = 0.0  # mm/s^2 (e.g. 0)
    gy: float = -9810.0  # mm/s^2 (-9.81 m/s^2 = -9810 mm/s^2)
    gz: float = 0.0  # mm/s^2


class LoadAssembler:
    """Computes consistent nodal load vectors for 3D FEA."""

    @classmethod
    def assemble_loads(
        cls,
        num_nodes: int,
        nodes: np.ndarray,
        face_to_nodes: Dict[int, np.ndarray],
        face_to_surface_elements: Dict[int, np.ndarray],
        surface_forces: List[SurfaceForceLoad],
        surface_pressures: List[SurfacePressureLoad],
        gravity: Optional[GravityLoad] = None,
        element_volumes: Optional[np.ndarray] = None,
        elements: Optional[np.ndarray] = None,
        density: float = 7.85e-9,  # ton/mm^3
    ) -> np.ndarray:
        """
        Assembles the global load vector F of size (3 * num_nodes,).
        """
        F = np.zeros(num_nodes * 3, dtype=float)

        # 1. Surface total forces
        for sf in surface_forces:
            f_tag = sf.face_tag
            force_vec = np.array([sf.fx, sf.fy, sf.fz], dtype=float)
            if np.linalg.norm(force_vec) == 0.0:
                continue

            surf_elems = face_to_surface_elements.get(f_tag)
            surf_nodes = face_to_nodes.get(f_tag)

            if surf_nodes is None or len(surf_nodes) == 0:
                continue

            # Compute tributary area per node on this face
            node_weights = cls._compute_surface_node_weights(nodes, surf_elems, surf_nodes)
            total_weight = np.sum(node_weights)
            if total_weight > 0:
                node_weights /= total_weight
            else:
                node_weights = np.ones(len(surf_nodes)) / len(surf_nodes)

            for n_idx, w in zip(surf_nodes, node_weights):
                F[n_idx * 3 + 0] += force_vec[0] * w
                F[n_idx * 3 + 1] += force_vec[1] * w
                F[n_idx * 3 + 2] += force_vec[2] * w

        # 2. Surface normal pressure
        for sp in surface_pressures:
            f_tag = sp.face_tag
            p_val = sp.pressure  # MPa
            if abs(p_val) == 0.0:
                continue

            surf_elems = face_to_surface_elements.get(f_tag)
            surf_nodes = face_to_nodes.get(f_tag)
            if surf_elems is None or len(surf_elems) == 0:
                continue

            # Integrate p * (-normal) * N over each 2D surface element
            cls._apply_pressure_on_surface(F, nodes, surf_elems, p_val)

        # 3. Gravity body load
        if gravity is not None and element_volumes is not None and elements is not None:
            g_vec = np.array([gravity.gx, gravity.gy, gravity.gz], dtype=float)
            if np.linalg.norm(g_vec) > 0.0:
                nodes_per_elem = elements.shape[1]
                # Element mass = density * volume
                elem_masses = density * element_volumes  # tons
                # Weight force per element = mass * g [ton * mm/s^2 = N]
                elem_force = elem_masses[:, np.newaxis] * g_vec[np.newaxis, :] / float(nodes_per_elem)
                for a in range(nodes_per_elem):
                    n_indices = elements[:, a]
                    np.add.at(F, n_indices * 3 + 0, elem_force[:, 0])
                    np.add.at(F, n_indices * 3 + 1, elem_force[:, 1])
                    np.add.at(F, n_indices * 3 + 2, elem_force[:, 2])

        return F

    @classmethod
    def _compute_surface_node_weights(cls, nodes: np.ndarray, surf_elems: Optional[np.ndarray], surf_nodes: np.ndarray) -> np.ndarray:
        """Computes tributary surface area weights for nodes on a face."""
        if surf_elems is None or len(surf_elems) == 0:
            return np.ones(len(surf_nodes), dtype=float)

        node_map = {n_idx: i for i, n_idx in enumerate(surf_nodes)}
        weights = np.zeros(len(surf_nodes), dtype=float)

        elem_size = surf_elems.shape[1]
        for elem in surf_elems:
            # Tri3 or Tri6
            if elem_size in (3, 6):
                # Corner nodes 0, 1, 2
                p0, p1, p2 = nodes[elem[0]], nodes[elem[1]], nodes[elem[2]]
                area = 0.5 * np.linalg.norm(np.cross(p1 - p0, p2 - p0))
                sub_w = area / float(elem_size)
                for n_idx in elem:
                    if n_idx in node_map:
                        weights[node_map[n_idx]] += sub_w
            elif elem_size in (4, 8):
                # Quad4 or Quad8
                p0, p1, p2, p3 = nodes[elem[0]], nodes[elem[1]], nodes[elem[2]], nodes[elem[3]]
                area = 0.5 * (np.linalg.norm(np.cross(p1 - p0, p2 - p0)) + np.linalg.norm(np.cross(p2 - p0, p3 - p0)))
                sub_w = area / float(elem_size)
                for n_idx in elem:
                    if n_idx in node_map:
                        weights[node_map[n_idx]] += sub_w

        return weights

    @classmethod
    def _apply_pressure_on_surface(cls, F: np.ndarray, nodes: np.ndarray, surf_elems: np.ndarray, pressure: float):
        """
        Integrates pressure over surface elements and accumulates directly into F.
        Positive pressure acts inward along -normal (compressive).
        """
        elem_size = surf_elems.shape[1]
        for elem in surf_elems:
            # Corner nodes
            p0 = nodes[elem[0]]
            p1 = nodes[elem[1]]
            p2 = nodes[elem[2]]

            # Normal vector = (p1 - p0) x (p2 - p0)
            cross_prod = np.cross(p1 - p0, p2 - p0)
            norm_len = np.linalg.norm(cross_prod)
            if norm_len < 1e-14:
                continue

            area = 0.5 * norm_len
            normal = cross_prod / norm_len

            # Inward force: dF = -pressure * normal * area
            dF = -pressure * normal * area

            # Distribute consistently to nodes of this surface element
            node_share = dF / float(elem_size)
            for n_idx in elem:
                F[n_idx * 3 + 0] += node_share[0]
                F[n_idx * 3 + 1] += node_share[1]
                F[n_idx * 3 + 2] += node_share[2]
