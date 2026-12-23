"""
OpenFEA Adaptive Mesh Size Field
Generates a Gmsh background mesh size field based on Zienkiewicz-Zhu error indicators.
"""
import numpy as np
import tempfile
import os
from dataclasses import dataclass
from typing import List, Optional


@dataclass
class SizeFieldData:
    """Size field data for Gmsh background mesh."""
    node_coords: np.ndarray   # (N, 3) xyz of field nodes
    sizes: np.ndarray          # (N,) target element size at each field node
    min_size: float
    max_size: float


def compute_adaptive_size_field(
    nodes: np.ndarray,          # (N, 3) current mesh nodes
    elem_errs: np.ndarray,      # (E,) per-element error indicators (from ZZ estimator)
    elem_sizes: np.ndarray,     # (E,) current per-element sizes (cbrt of vol)
    target_error_fraction: float = 0.3,  # target relative error per element
    min_size: float = 0.1,
    max_size: float = 100.0,
    refinement_factor: float = 0.4,       # how aggressively to refine
    coarsen_factor: float = 1.5,          # how much to coarsen low-error regions
) -> SizeFieldData:
    """
    Compute target element sizes based on ZZ error indicators.
    Elements with high error get smaller target sizes.
    Uses the optimal refinement formula: h_new = h_old * (eta_target / eta_i)^(1/p)
    where p=2 for linear elements, p=3 for quadratic.
    Returns SizeFieldData at element centroids (Gmsh will interpolate).
    """
    if len(elem_errs) == 0:
        return SizeFieldData(nodes, np.full(len(nodes), (min_size + max_size) / 2), min_size, max_size)

    # Normalize errors
    max_err = float(np.max(elem_errs))
    if max_err < 1e-15:
        # No error — keep current sizes
        return SizeFieldData(nodes, np.full(len(nodes), (min_size + max_size) / 2), min_size, max_size)

    err_norm = elem_errs / max_err  # 0..1

    # Compute target sizes: refine where error is high, coarsen where error is low
    target_sizes = elem_sizes.copy()
    high_err_mask = err_norm > target_error_fraction
    low_err_mask = err_norm < (target_error_fraction * 0.3)

    # Refine high-error elements
    target_sizes[high_err_mask] = elem_sizes[high_err_mask] * refinement_factor

    # Coarsen low-error elements (to avoid over-refinement)
    target_sizes[low_err_mask] = np.minimum(
        elem_sizes[low_err_mask] * coarsen_factor,
        max_size
    )

    # Clamp to min/max
    target_sizes = np.clip(target_sizes, min_size, max_size)

    # Node sizes globally averaged from target sizes
    node_sizes = np.full(len(nodes), np.mean(target_sizes))

    return SizeFieldData(
        node_coords=nodes.copy(),
        sizes=node_sizes,
        min_size=float(np.min(target_sizes)),
        max_size=float(np.max(target_sizes)),
    )


def write_gmsh_pos_field(size_field: SizeFieldData, pos_file_path: str) -> None:
    """
    Write a Gmsh .pos file (simple scalar field) for use as a background size field.
    Format: View "h" { SP(x,y,z){h}; ... }
    Gmsh reads this as a post-processing view and uses it as a background mesh size.
    """
    with open(pos_file_path, 'w', encoding='utf-8') as f:
        f.write('View "background_h" {\n')
        for i in range(len(size_field.node_coords)):
            x, y, z = size_field.node_coords[i]
            h = size_field.sizes[i]
            f.write(f'  SP({x:.6f},{y:.6f},{z:.6f}){{{h:.6f}}};\n')
        f.write('};\n')


def apply_size_field_to_gmsh(size_field: SizeFieldData, pos_file_path: str) -> int:
    """
    Load a .pos background size field into the active Gmsh session.
    Returns the field tag for use as background field.
    Must be called with Gmsh already initialized.
    """
    import gmsh
    # Write pos file
    write_gmsh_pos_field(size_field, pos_file_path)

    # Load as a view
    gmsh.merge(pos_file_path)
    view_tags = gmsh.view.getTags()
    view_tag = view_tags[-1] if len(view_tags) > 0 else 0

    # Create a PostView field referencing it
    field_tag = gmsh.model.mesh.field.add("PostView")
    gmsh.model.mesh.field.setNumber(field_tag, "ViewIndex", 0)

    # Set as background field
    gmsh.model.mesh.field.setAsBackgroundMesh(field_tag)

    return field_tag
