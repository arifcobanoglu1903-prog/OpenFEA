"""
OpenFEA Material Properties and Constitutive Matrices
Provides standard engineering materials (mm, N, MPa, ton/mm^3) and isotropic D matrices.
"""

from dataclasses import dataclass
from typing import Dict, Optional
import numpy as np


@dataclass
class Material:
    name: str
    E: float          # Young's modulus [MPa = N/mm^2]
    nu: float         # Poisson's ratio [-]
    rho: float        # Density [ton/mm^3 = 1000 kg / (1000 mm)^3 = 1e-6 kg/mm^3]
    yield_strength: float    # Yield strength Sy [MPa]
    tensile_strength: float  # Ultimate tensile strength Su [MPa]
    hardening_modulus: float = 0.0  # Tangent plastic modulus Et [MPa] for bilinear plasticity

    @property
    def G(self) -> float:
        """Shear modulus G [MPa]"""
        return self.E / (2.0 * (1.0 + self.nu))

    @property
    def bulk_modulus(self) -> float:
        """Bulk modulus K [MPa]"""
        return self.E / (3.0 * (1.0 - 2.0 * self.nu))

    @property
    def lame_lambda(self) -> float:
        """Lamé parameter lambda [MPa]"""
        return (self.E * self.nu) / ((1.0 + self.nu) * (1.0 - 2.0 * self.nu))

    @property
    def lame_mu(self) -> float:
        """Lamé parameter mu (shear modulus) [MPa]"""
        return self.G

    def get_elastic_D_matrix_3d(self) -> np.ndarray:
        """
        Returns 6x6 isotropic elasticity constitutive matrix D for 3D solid.
        Stress vector order: [sigma_xx, sigma_yy, sigma_zz, tau_xy, tau_yz, tau_zx]
        Strain vector order: [eps_xx, eps_yy, eps_zz, gamma_xy, gamma_yz, gamma_zx]
        """
        l = self.lame_lambda
        m = self.lame_mu
        D = np.array([
            [l + 2.0 * m, l,           l,           0.0, 0.0, 0.0],
            [l,           l + 2.0 * m, l,           0.0, 0.0, 0.0],
            [l,           l,           l + 2.0 * m, 0.0, 0.0, 0.0],
            [0.0,         0.0,         0.0,         m,   0.0, 0.0],
            [0.0,         0.0,         0.0,         0.0, m,   0.0],
            [0.0,         0.0,         0.0,         0.0, 0.0, m  ],
        ], dtype=float)
        return D

    def get_plane_stress_D_matrix(self) -> np.ndarray:
        """
        Returns 3x3 plane stress constitutive matrix D for 2D/shell membrane.
        Stress vector: [sigma_xx, sigma_yy, tau_xy]
        Strain vector: [eps_xx, eps_yy, gamma_xy]
        """
        factor = self.E / (1.0 - self.nu ** 2)
        D = factor * np.array([
            [1.0,     self.nu, 0.0],
            [self.nu, 1.0,     0.0],
            [0.0,     0.0,     (1.0 - self.nu) / 2.0]
        ], dtype=float)
        return D


MATERIAL_LIBRARY: Dict[str, Material] = {
    "Yapı Çeliği (S235 / S355)": Material(
        name="Yapı Çeliği (S235 / S355)",
        E=210000.0,
        nu=0.30,
        rho=7.85e-9,
        yield_strength=250.0,
        tensile_strength=400.0,
        hardening_modulus=2100.0,
    ),
    "Alüminyum 6061-T6": Material(
        name="Alüminyum 6061-T6",
        E=70000.0,
        nu=0.33,
        rho=2.70e-9,
        yield_strength=276.0,
        tensile_strength=310.0,
        hardening_modulus=700.0,
    ),
    "Paslanmaz Çelik (AISI 304)": Material(
        name="Paslanmaz Çelik (AISI 304)",
        E=193000.0,
        nu=0.29,
        rho=8.00e-9,
        yield_strength=215.0,
        tensile_strength=505.0,
        hardening_modulus=1930.0,
    ),
    "Titanyum Alaşımı (Ti-6Al-4V)": Material(
        name="Titanyum Alaşımı (Ti-6Al-4V)",
        E=114000.0,
        nu=0.34,
        rho=4.43e-9,
        yield_strength=880.0,
        tensile_strength=950.0,
        hardening_modulus=1140.0,
    ),
    "Gri Dökme Demir": Material(
        name="Gri Dökme Demir",
        E=110000.0,
        nu=0.25,
        rho=7.20e-9,
        yield_strength=150.0,
        tensile_strength=220.0,
        hardening_modulus=0.0,
    ),
}
