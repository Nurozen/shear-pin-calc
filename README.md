# Shear Pin & Black Powder Calculator

A small, dependency-free dual-deployment sizing tool for high-power model
rockets. Computes shear-pin counts, ejection pressures, and black-powder
charge masses for the drogue and main sections, given airframe geometry and
flight aerodynamics.

Two equivalent front-ends from the same physics:

- **`shearpin_calc.html`** — single-file web app. Double-click to open in any
  modern browser. No server, no build, no dependencies.
- **`shearpin_calc.py`** — Tkinter desktop app. Requires Python 3.10+ with
  Tk support (on macOS Homebrew: `brew install python-tk@3.13`, then run
  `python3.13 shearpin_calc.py`).

Both UIs are functionally identical: live recalculation, info-modal
explanations for every parameter, advice when a pin count gets impractical,
and a summary strip showing pin restraint vs. demand at a glance.

## What it calculates

For each parachute section (drogue and main):

```
Pressurised area        Ap     = π · (d / 2)²                       [in²]
Pressurised volume      Vp     = Ap · L                              [in³]
Gas force at target P   F_gas  = Ap · P_target                       [lb]
Baseline BP mass        m_bp   = Vp · P_target · 454 / (266 · 3307)  [g]

Drag-separation load    F_drag = q · A · Cd                          [lb]
Pin design load         F_pin  = F_drag · SF                         [lb]
Pins required           n      = ceil( F_pin / f_per_pin )
Total pin restraint     R      = n · f_per_pin                       [lb]

Required pressure       P_new  = (F_gas + F_pin) / Ap                [psi]
Required BP mass        m_bp'  = Vp · P_new · 454 / (266 · 3307)     [g]
```

The BP-mass form is the imperial-units expression of `PV = nRT` for black
powder gas, matching the calculator the original MATLAB script cites
(`rimworld.com/nassarocketry/tools/chargecalc`).

## Origin and reference material

This is a re-implementation of and improvement on:

- **Imperial College London Rocketry — `icl-rocketry/Shearpin-BP-calculator`**
  <https://github.com/icl-rocketry/Shearpin-BP-calculator>
  Original MATLAB live script (`Rec.mlx`) that this tool was first ported
  from. The pressurisation math and BP-mass formula are taken verbatim from
  that source.
- **ICLR Wiki — Shear pin calculations**
  <https://wiki.imperialrocketry.com/Airframe__Recovery/How_To_Recovery/Shear_pin_calculations.html>
  Companion write-up of the rationale behind the original MATLAB analysis.
- **NAR / Rimworld BP charge calculator** *(original site is dead;
  Wayback Machine snapshot from 2020)*
  <https://web.archive.org/web/20201111165643/http://www.rimworld.com/nassarocketry/tools/chargecalc/index.html>
  Independent confirmation of the imperial-units PV = nRT form used for
  BP-mass. Cited by the original MATLAB script.

### Departures from the original

The original analysis sized pins against a single user-supplied axial load
("ascent load" for drogue pins, "drogue deployment shock × safety factor"
for main pins). That over-estimates the actual load at the main joint —
the shock force is applied along the recovery cord, not the airframe axis,
and only a fraction of the rocket's mass hangs from the main joint.
With defaults, the original script returned ~26 nylon 2-56 pins for the main
section of a 6-inch L2 rocket, which is impractical.

This tool instead sizes both drogue and main pins against the **drag-
separation** load case — the physically dominant failure mode for shear pins
in flight:

```
F_drag = q · A · Cd
```

where `q` is the peak dynamic pressure (from OpenRocket / RASAero), `A` is
the section's cross-sectional area, and `Cd` is an effective drag
coefficient (typically 0.6 for the drogue joint, 0.4 for the main joint).
With defaults this returns 3–5 pins per joint, in line with experienced
HPR practice.

The BP-charge math is unchanged from the original.

## Inputs (defaults)

Shared:
| Parameter | Default | Notes |
|---|---|---|
| Shear pin force | 35 lb | 2-56 nylon nominal; 4-40 ≈ 53 lb; 6-32 ≈ 80 lb |
| Max dynamic pressure (q) | 30 000 Pa | ~Mach 0.65 at sea level (typical L2 6-inch) |
| Pin safety factor | 2.0 | |

Per section (drogue / main):
| Parameter | Drogue default | Main default |
|---|---|---|
| Inner diameter | 6 in | 6 in |
| Section length | 13 in | 13 in |
| Target pressure | 15 psi | 15 psi |
| Drag coefficient (Cd) | 0.6 | 0.4 |

## Files

```
shearpin_calc.html   single-file web app
shearpin_calc.py     Tkinter desktop app
README.md            this file
.gitignore
```

## Disclaimer

This is a design-aid tool. It does not replace ground-testing your ejection
charges and shear-pin counts on the actual flight hardware. Always
ground-test before flight, and follow your range's BP-handling rules.

## Licence

No licence specified yet. Source material from
`icl-rocketry/Shearpin-BP-calculator` is published on GitHub without an
explicit licence; treat that portion (the BP-mass and area/volume formulas)
as derived from public reference material. The UI code and drag-separation
re-formulation in this repository are original.
