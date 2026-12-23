"""
OpenFEA Test Geometries Generator
Generates parametric STEP files using Gmsh OpenCASCADE kernel.
"""

import os
import gmsh


def generate_cantilever_beam(output_path: str, length: float = 100.0, height: float = 10.0, width: float = 5.0):
    """
    Generates a rectangular cantilever beam:
    - Origin at (0, 0, 0)
    - Length along X [0, length]
    - Height along Y [0, height]
    - Width along Z [0, width]
    - Face at x=0 (support face)
    - Face at x=length (tip load face)
    """
    gmsh.initialize()
    gmsh.option.setNumber("General.Verbosity", 0)
    gmsh.model.add("cantilever_beam")

    # Add box: x0, y0, z0, dx, dy, dz
    gmsh.model.occ.addBox(0.0, 0.0, 0.0, length, height, width)
    gmsh.model.occ.synchronize()

    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    gmsh.write(output_path)
    gmsh.finalize()
    return output_path


def generate_tensile_bar(output_path: str, length: float = 100.0, height: float = 10.0, width: float = 10.0):
    """
    Generates a uniform square tensile bar:
    - Length along X [0, length]
    - Cross-section 10x10 mm (A = 100 mm^2)
    """
    gmsh.initialize()
    gmsh.option.setNumber("General.Verbosity", 0)
    gmsh.model.add("tensile_bar")

    gmsh.model.occ.addBox(0.0, 0.0, 0.0, length, height, width)
    gmsh.model.occ.synchronize()

    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    gmsh.write(output_path)
    gmsh.finalize()
    return output_path


def generate_plate_with_hole(output_path: str, length: float = 100.0, width: float = 50.0, thickness: float = 2.0, hole_radius: float = 5.0):
    """
    Generates a rectangular plate with a central circular through-hole.
    """
    gmsh.initialize()
    gmsh.option.setNumber("General.Verbosity", 0)
    gmsh.model.add("plate_with_hole")

    plate = gmsh.model.occ.addBox(0.0, 0.0, 0.0, length, width, thickness)
    cylinder = gmsh.model.occ.addCylinder(length / 2.0, width / 2.0, -1.0, 0.0, 0.0, thickness + 2.0, hole_radius)

    gmsh.model.occ.cut([(3, plate)], [(3, cylinder)])
    gmsh.model.occ.synchronize()

    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    gmsh.write(output_path)
    gmsh.finalize()
    return output_path


def generate_l_bracket(output_path: str):
    """
    Generates an L-shaped bracket with sharp interior corner to test singularity detection.
    """
    gmsh.initialize()
    gmsh.option.setNumber("General.Verbosity", 0)
    gmsh.model.add("l_bracket")

    # Base: 60 x 20 x 20
    b1 = gmsh.model.occ.addBox(0.0, 0.0, 0.0, 60.0, 20.0, 20.0)
    # Vertical arm: 20 x 60 x 20
    b2 = gmsh.model.occ.addBox(0.0, 20.0, 0.0, 20.0, 40.0, 20.0)

    gmsh.model.occ.fuse([(3, b1)], [(3, b2)])
    gmsh.model.occ.synchronize()

    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    gmsh.write(output_path)
    gmsh.finalize()
    return output_path


def generate_all(target_dir: str):
    os.makedirs(target_dir, exist_ok=True)
    f1 = generate_cantilever_beam(os.path.join(target_dir, "cantilever_beam.step"))
    f2 = generate_tensile_bar(os.path.join(target_dir, "tensile_bar.step"))
    f3 = generate_plate_with_hole(os.path.join(target_dir, "plate_with_hole.step"))
    f4 = generate_l_bracket(os.path.join(target_dir, "l_bracket.step"))
    print(f"Generated test STEP files:\n  {f1}\n  {f2}\n  {f3}\n  {f4}")


if __name__ == "__main__":
    import sys
    target = os.path.dirname(os.path.abspath(__file__))
    generate_all(target)
