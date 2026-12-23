# OpenFEA Studio - Offline Finite Element Structural Analysis Software

OpenFEA Studio is a professional desktop engineering application that operates entirely offline in a Windows environment, imports STEP (.step / .stp) CAD models, generates high-quality 3D solid and shell meshes using the Gmsh engine while preserving B-Rep face identities, performs static structural analyses using our in-house high-performance linear elastic FEM solver, and provides multi-level convergence analysis and stress singularity detection.

The final product is a standalone Windows distribution compiled with PyInstaller, launched by double-clicking the executable (OpenFEA.exe).

## 1. Core Capabilities and Engineering Features
### 1.1. CAD Geometry Import and 3D Face Selection
B-Rep Identity Preservation: The OpenCASCADE kernel-based STEP reader maps all B-Rep faces in the model using persistent integer identifiers.
Interactive 3D Selection (Picking): Users can directly select support (constraint) and load faces by clicking on them in the 3D viewport. Selected faces are dynamically highlighted in yellow/orange.
Geometry Information: The model's X, Y, and Z dimensions, surface areas, centroids, and surface normal vectors are automatically listed.
### 1.2. Finite Element Mesh Generation and Quality Reporting

Element Types:

Tetra10 (10-Node Quadratic Tetrahedron): Full 4-point Gaussian integration, free from shear locking, with high bending accuracy.
Tetra4 (4-Node Linear Tetrahedron): 1 Gauss integration point, suitable for fast preliminary analysis.
Hex8 (8-Node Hexahedron): Isoparametric solid element with $2 \times 2 \times 2 = 8$ Gauss integration points.
Shell (Shell Tri3 / Quad4): Plate/shell analysis using surface bodies or user-defined thickness input.

Mesh Refinement Levels: Coarse, Medium, Fine, Very Fine presets, and Custom parameters (minimum/maximum element size, curvature-based refinement).

Mesh Quality Metrics:

Node and element counts
SICN (Signed Inverted Condition Number): Element distortion metric ranging from [-1, 1]
Aspect Ratio
Quality status badge ("Excellent", "Good", "Acceptable", "Poor") and warnings for distorted elements.

Non-Blocking User Interface: Mesh generation runs in a background thread (QThread) with a progress bar and cancellation support.

### 1.3. Boundary Conditions and Consistent Load Distribution

Supports and Constraints:

Fully Fixed (Fixed): All 3 degrees of freedom constrained ($u_x = 0, u_y = 0, u_z = 0$).
Selective Degrees of Freedom: The $u_x, u_y, u_z$ components can be constrained independently.
Roller Support and Symmetry Boundary Condition.
Degree-of-Freedom Elimination (DOF Partitioning): Degree-of-freedom elimination is applied instead of the penalty method. Matrix symmetry and positive definiteness (SPD) are preserved.

Loads:

Total Force Vector Applied to a Surface (N): The $F_x, F_y, F_z$ vector load is converted into consistent nodal loads based on the surface area.
Surface Pressure (MPa): Pressure integral acting inward along the surface normal direction.
Gravity: Standard $g = -9810\text{ mm/s}^2$ body force loading.
### 1.4. High-Performance Solver and Multi-Level Convergence

Vectorized Assembly: All element stiffness matrices are calculated using NumPy tensor operations and assembled within seconds using SciPy coo_matrix -> csr_matrix.

Direct Solver: SciPy Sparse Direct Solver (spsolve / Cholesky).

Preconditioned Conjugate Gradient (PCG): Jacobi and ILU preconditioners, with logarithmic-scale residual tracking at each iteration.

h-Adaptive Mesh Refinement Loop:

Zienkiewicz-Zhu (ZZ) superconvergent stress recovery error estimator ($|e|_e$).
High-error regions are refined and the analysis is repeated until the target error tolerance (default $%2.0$) is satisfied.

Engineering Detection of Stress Singularities:

Detects unbounded increases in maximum stress at sharp reentrant corners or point-support boundaries.
When displacement and energy converge, a warning dialog is displayed, and the singularity-independent 95th-percentile stress is provided for engineering evaluation.
### 1.5. Results Visualization and Reporting

Result Fields: von Mises stress, principal stresses ($S_1, S_3$), displacement ($U_{\text{mag}}, U_x, U_y, U_z$), and factor of safety ($S_y / \sigma_{vM}$).

Deformation Scale Control: Slider ranging from $0\times$ (original geometry) to $100\times$ magnification.

Section Plane (Clipping): Cut the model along the X, Y, and Z axes to visualize internal stresses.

Probe (Query): Query the exact coordinates, stress, and displacement values of a selected node by clicking on the 3D model.

Static Equilibrium Check: Applied loads and total reaction forces are automatically compared ($\text{Error} < %0.1$).

Export Options:

Self-contained, modern HTML / PDF Reports with embedded CSS.
CSV Export containing all nodal results.
Full 3D VTU (.vtu) visualization files for ParaView.
## 2. Verification and Analytical Test Results (Validation Summary)

The software's accuracy has been automatically tested against analytical mechanics solutions, and all acceptance criteria have been satisfied:

Test Scenario	Analytical Theory	FEM Solution	Error Percentage	Acceptance Threshold	Status
Irons Patch Test	Linear displacement / Constant stress	$u_{\text{FEM}} = u_{\text{analytical}}$	$0.00%$ ($10^{-17}$ mm)	$< 10^{-6}$	PASSED (Excellent)
Uniform Tensile Bar	$\delta = \frac{FL}{AE} = 0.047619$ mm	$\delta_{\text{FEM}} = 0.047642$ mm	$0.05%$	$< 1.5%$	PASSED
	$\sigma = \frac{F}{A} = 100.00$ MPa	$\sigma_{\text{FEM}} = 100.00$ MPa	$0.00%$	$< 1.0%$	PASSED
Fixed Cantilever Beam	$\delta_{\text{Timoshenko}} = 3.8392$ mm	$\delta_{\text{Coarse}} = 3.7960$ mm	$1.13%$	-	Converging
	$\delta_{\text{Timoshenko}} = 3.8392$ mm	$\delta_{\text{Medium}} = 3.8130$ mm	$0.68%$	-	Converging
	$\delta_{\text{Timoshenko}} = 3.8392$ mm	$\delta_{\text{Fine}} = 3.8193$ mm	$0.52%$	$< 2.0%$	PASSED
Static Equilibrium Check	$\sum \mathbf{R} + \sum \mathbf{F} = 0$	$R_{\text{residual}} \approx 10^{-8}$ N	$0.000000%$	$< 0.1%$	PASSED
## 3. Execution Instructions
### 3.1. Standalone .exe Distribution (Recommended)

The software is packaged in a single directory. No Python installation or internet connection is required:

Navigate to the dist/OpenFEA/ directory.
Double-click OpenFEA.exe to launch the application.
Click the 📁 Open STEP File button in the left panel, select one of the sample models (for example, dist/OpenFEA/sample_models/cantilever_beam.step), and begin the analysis.

### 3.2. Running from Source Code
```Powershell
# Activate the virtual environment
..\venv\Scripts\Activate.ps1

# Run the test suite
python tests/run_all_tests.py

# Launch the user interface
python app/main.py
```

## 4. Unit System

A consistent SI-based engineering unit system is used throughout the application:

Length: millimeters ($mm$)
Force: Newtons ($N$)
Stress / Elastic Modulus: Megapascals ($MPa = N/mm^2$)
Mass / Density: metric tons ($ton$) / metric tons per cubic millimeter ($ton/mm^3$), where $1\text{ ton/mm}^3 = 10^9\text{ kg/m}^3$
Gravitational Acceleration: $9810\text{ mm/s}^2$ ($9.81\text{ m/s}^2$)
