# Scope and Limitations (`v1.0.0-sim`)

## Status

**Monte Carlo-Screened In-Silico POC — Uncalibrated Surrogate (Hardware Coupon / VNA Pending)**

This repository is intended for reproducible architecture screening, trade-off visualization, and pre-lab framing. It does **not** claim production qualification or physical verification of any connector, coating, or RF launch.

## Key Surrogate Assumptions & Caveats

1. **Lumped RF Impedance Model:** The `eff_eps_r` blend and `launch_comp` factor (`1.57x` nominal) are simplified screening approximations for controlled ground-return spacing, cavity clearance, and pad trimming. Physical verification requires 3D EM simulation and calibrated VNA/TDR de-embedding on launch coupons.
2. **Baseline Power Trade-Off:** The top dual-gate graded interposer candidate lowers resistance drift (`delta_r_mohm`: **0.071 vs. 0.100 mOhm**) compared to the ungraded clamped elastic shim, while increasing peak Joule heating slightly (**35.780 vs. 31.247 mW** at **5.0 A**).
3. **Monte Carlo Centering Shift:** Across 500 samples (`+/-5%` perturbation on `force_n0`, `clamp_shield`, and `launch_comp`), dual-gate yield is **100.0%**. However, the nominal Z<sub>0</sub> mismatch (**0.088%**) shifts to **2.328% (p50)** and **4.732% (p95)** under coupled scatter.
4. **Dry-Interface Dust Physics:** Omitting wet grease eliminates oil-assisted grit paste in open/R&W slots, but van der Waals forces, capillary moisture, and triboelectric charging on adjacent insulators can still attract fine particulates.
5. **Graphene Film Boundary:** Few-layer graphene is modeled with a defect-drift term reflecting pinhole/galvanic risk on reactive substrates and flake sweep-out under cyclic micro-slip.

## Pending Physical Validation Gates (Out of Scope for `v1.0.0-sim`)

* **Stage 1 — Contact Resistance & Wear:** 4-wire Kelvin resistance logging under controlled micro-displacement cycling, plus microscope/SEM wear-track and galvanic-edge inspection on flat coupons.
* **Stage 2 — RF / High-Speed Signal Integrity:** VNA S-parameter / TDR return-loss and insertion-loss sweep across the target bandwidth to replace `launch_comp` with an empirical factor.
