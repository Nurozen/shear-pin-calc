"""Shear pin & black powder calculator.

Port of icl-rocketry/Shearpin-BP-calculator (MATLAB Rec.mlx) to Python
with a Tkinter UI. Calculations use imperial units (in, lb, psi, grams)
to match the original; SI inputs (Newtons) are auto-converted.

Formulas (per the original MATLAB script):
    Ap = pi * (d/2)^2                       [in^2]
    Vp = Ap * l                             [in^3]
    F_req = Ap * dp                         [lb]
    bp_mass = Vp * dp * 454 / (266 * 3307)  [g]   (PV=nRT, imperial)
    n_pins = F_load / F_per_pin
    F_new = F_req + F_load
    p_new = F_new / Ap
    bp_new = Vp * p_new * 454 / (266 * 3307)
"""

from __future__ import annotations

import math
import tkinter as tk
from dataclasses import dataclass
from tkinter import ttk

LB_PER_N = 1.0 / 4.44822
PSI_PER_PA = 1.0 / 6894.76
BP_CONST_NUM = 454.0
BP_CONST_DEN = 266.0 * 3307.0


# ----- core math --------------------------------------------------------

@dataclass
class SectionResult:
    area_in2: float
    volume_in3: float
    f_gas_lb: float
    bp_baseline_g: float
    drag_load_lb: float
    pin_load_lb: float
    pins_raw: float
    pins_ceil: int
    restraint_lb: float
    f_new_lb: float
    p_new_psi: float
    bp_new_g: float


def calc_section(
    diameter_in: float,
    length_in: float,
    target_psi: float,
    q_pa: float,
    cd: float,
    safety_factor: float,
    f_per_pin: float,
) -> SectionResult:
    area = math.pi * (diameter_in / 2.0) ** 2
    volume = area * length_in
    f_gas = area * target_psi
    bp_base = volume * target_psi * BP_CONST_NUM / BP_CONST_DEN

    q_psi = q_pa * PSI_PER_PA
    drag_load = q_psi * area * cd
    pin_load = drag_load * safety_factor

    pins_raw = pin_load / f_per_pin if f_per_pin else 0.0
    pins_ceil = math.ceil(pins_raw) if math.isfinite(pins_raw) else 0
    restraint = pins_ceil * f_per_pin
    f_new = f_gas + pin_load
    p_new = f_new / area if area else 0.0
    bp_new = volume * p_new * BP_CONST_NUM / BP_CONST_DEN
    return SectionResult(
        area_in2=area,
        volume_in3=volume,
        f_gas_lb=f_gas,
        bp_baseline_g=bp_base,
        drag_load_lb=drag_load,
        pin_load_lb=pin_load,
        pins_raw=pins_raw,
        pins_ceil=pins_ceil,
        restraint_lb=restraint,
        f_new_lb=f_new,
        p_new_psi=p_new,
        bp_new_g=bp_new,
    )


# ----- UI ---------------------------------------------------------------

PALETTE = {
    "bg": "#0f1722",
    "panel": "#17202f",
    "panel_alt": "#1d2738",
    "border": "#2a3650",
    "text": "#e7ecf3",
    "muted": "#8a96ad",
    "accent": "#ff8a3d",
    "accent_dim": "#b85f25",
    "ok": "#5ad19a",
    "warn": "#f5c451",
}


INFO = {
    "diameter": (
        "Inner Diameter",
        "The inside diameter of the airframe tube at the pressurised section "
        "(coupler ID, not outer tube OD).\n\n"
        "WHY IT MATTERS\n"
        "Sets the pressurised cross-sectional area  Ap = π·(d/2)².  Area drives "
        "both the force the gas can exert on the bulkhead (F = Ap·P) and the "
        "internal volume that must be filled with hot gas.\n\n"
        "TYPICAL VALUES\n"
        "  • 38 mm minimum-diameter sustainers:  ~1.5 in\n"
        "  • 54 mm class:                        ~2.15 in\n"
        "  • 4-inch airframe:                    ~3.9 in\n"
        "  • 6-inch airframe:                    ~5.9 in  (default)\n\n"
        "TIP\n"
        "Measure the inside of the coupler with calipers — wall thickness on "
        "fiberglass / phenolic tubes makes the ID noticeably smaller than the "
        "nominal OD."
    ),
    "length": (
        "Section Length",
        "Distance from the ejection charge bulkhead to the first obstruction "
        "the gas must push against — usually the base of the nose cone or the "
        "shoulder of the next coupler.\n\n"
        "WHY IT MATTERS\n"
        "Combined with diameter, sets the volume that needs to reach the target "
        "pressure:  Vp = Ap · L.  Doubling the length doubles the BP charge.\n\n"
        "HOW TO MEASURE\n"
        "With the rocket assembled, measure from the top face of the e-bay "
        "bulkhead (where the charge well sits) to the bottom of whatever seals "
        "the section. Don't include space inside the nose cone if it isn't "
        "sealed off — that volume gets pressurised too.\n\n"
        "GOTCHA\n"
        "Vent / pressure-equalisation holes don't reduce effective volume "
        "appreciably — the burn is faster than the bleed-down."
    ),
    "target_p": (
        "Target Pressure",
        "Desired peak gauge pressure inside the section at the moment of "
        "separation.\n\n"
        "WHY IT MATTERS\n"
        "Used together with diameter and length to compute the baseline BP mass "
        "via the imperial form of the ideal-gas relation used by the original "
        "MATLAB script:\n"
        "    BP (g) = Vp · P · 454 / (266 · 3307)\n\n"
        "TYPICAL VALUES\n"
        "  • 15 psi  — community baseline for reliable separation (default)\n"
        "  • 10 psi  — light couplers, low-friction joints\n"
        "  • 20 psi  — heavy/long sections, tight friction-fit shoulders\n\n"
        "NOTE\n"
        "This is the pressure needed before shear-pin load is added. The tool "
        "automatically uprates pressure and BP mass to also break the pins."
    ),
    "pin": (
        "Shear Pin Force",
        "Force at which a single shear pin fails in single shear, in "
        "pounds-force. Pick the value that matches the pin you actually plan "
        "to install.\n\n"
        "WHY IT MATTERS\n"
        "Number of pins required = applied load / per-pin shear force.  Lower "
        "per-pin force → more pins required for the same load.\n\n"
        "TYPICAL VALUES (nylon screws)\n"
        "  • 2-56 nylon — ~35 lbf  (default; finer pin-count quantisation)\n"
        "  • 4-40 nylon — ~53 lbf  (stronger per hole, coarser quantisation)\n"
        "  • 6-32 nylon — ~80 lbf  (larger rockets / high shock loads)\n"
        "  • Brass/steel — much higher; avoid as shear pins (fail unpredictably)\n\n"
        "WHERE THE NUMBER COMES FROM\n"
        "Tensile strength of nylon 6/6 (~12 kpsi) × single-shear area of the "
        "minor diameter. Per-batch values drift ±15% with supplier and humidity.\n\n"
        "TIP\n"
        "If the calc returns more than ~8 pins for the size you picked, switch "
        "to a larger pin rather than drilling extra holes."
    ),
    "q": (
        "Max Dynamic Pressure (q)",
        "Peak aerodynamic pressure on the airframe during flight, in pascals. "
        "Sets how hard the airflow tries to drag-separate the joints — the "
        "primary load case for shear pins.\n\n"
        "WHY IT MATTERS\n"
        "Drag-separation force on a joint = q · A · Cd · SF. Both drogue and "
        "main pins are sized to hold this load.\n\n"
        "WHERE IT COMES FROM\n"
        "OpenRocket / RASAero reports max-Q directly. Or compute from peak "
        "velocity:\n"
        "    q = ½ · ρ · v²\n"
        "with ρ ≈ 1.225 kg/m³ at sea level (conservative; using sea-level ρ "
        "overestimates q at altitude, which is safe).\n\n"
        "TYPICAL VALUES\n"
        "  • Mach 0.5 @ sea level — ~18 kPa\n"
        "  • Mach 0.7 @ sea level — ~36 kPa  (typical L2 6\" rocket)\n"
        "  • Mach 1.0 @ sea level — ~71 kPa\n"
        "  • Mach 1.5 @ 2 km alt  — ~120 kPa\n\n"
        "Default 30,000 Pa covers most subsonic HPR flights."
    ),
    "cd": (
        "Drag Coefficient (Cd)",
        "Effective drag coefficient for the airframe forward of this joint — "
        "the bit that tries to drag-separate.\n\n"
        "WHY IT MATTERS\n"
        "Drag-separation force = q · A · Cd. The per-section Cd captures "
        "which surfaces ahead of the joint are exposed to the airflow.\n\n"
        "DEFAULTS\n"
        "  • Main joint (nose cone)  — Cd ≈ 0.4. Only the nose-cone shape is "
        "forward, so this is just nose-cone drag.\n"
        "  • Drogue joint            — Cd ≈ 0.6. Everything forward of this "
        "joint (e-bay + main bay + nose cone) drives the load — higher Cd "
        "because more wetted surface and larger forward mass.\n\n"
        "ADJUST IF\n"
        "  • Boat-tail or unusual nose-cone shape → tune main Cd 0.3–0.6.\n"
        "  • Long upper section with fins ahead of drogue joint → bump "
        "drogue Cd to 0.7–0.8.\n"
        "  • Short minimum-diameter sustainer → 0.3–0.4."
    ),
    "sf": (
        "Pin Safety Factor",
        "Multiplier applied to the computed drag-separation load when sizing "
        "pin count. Applied to both drogue and main pins.\n\n"
        "WHY IT MATTERS\n"
        "Required pin load = q · A · Cd · SF.\n"
        "Raising SF makes the joint harder to accidentally separate, at the "
        "cost of more pins (more holes) and a larger BP charge to overcome "
        "them.\n\n"
        "TYPICAL VALUES\n"
        "  • 1.5  — minimal margin, well-characterised aero\n"
        "  • 2.0  — common default (recommended)\n"
        "  • 2.5–3.0 — uncertain aero, prior premature-separation incidents"
    ),
}


def show_info_modal(parent, title: str, body: str) -> None:
    """Open a modal dialog with a parameter explanation."""
    win = tk.Toplevel(parent)
    win.title(title)
    win.configure(bg=PALETTE["panel"])
    win.transient(parent.winfo_toplevel())
    win.resizable(False, False)

    container = tk.Frame(win, bg=PALETTE["panel"], padx=20, pady=18)
    container.pack(fill="both", expand=True)

    tk.Label(
        container, text=title, bg=PALETTE["panel"], fg=PALETTE["accent"],
        font=("Helvetica Neue", 16, "bold"), anchor="w", justify="left",
    ).pack(anchor="w", pady=(0, 10))

    text = tk.Text(
        container, width=64, height=max(10, body.count("\n") + 4),
        bg=PALETTE["panel_alt"], fg=PALETTE["text"],
        insertbackground=PALETTE["accent"],
        font=("Helvetica Neue", 11),
        wrap="word", relief="flat", padx=14, pady=12,
        highlightthickness=1, highlightbackground=PALETTE["border"],
    )
    text.insert("1.0", body)

    # Bold-style the ALL-CAPS section headings.
    text.tag_configure("heading", foreground=PALETTE["warn"],
                       font=("Helvetica Neue", 10, "bold"))
    for line_no, line in enumerate(body.splitlines(), start=1):
        stripped = line.strip()
        if stripped and stripped == stripped.upper() and any(c.isalpha() for c in stripped) and len(stripped) <= 40:
            text.tag_add("heading", f"{line_no}.0", f"{line_no}.end")

    text.configure(state="disabled")
    text.pack(fill="both", expand=True)

    btn_row = tk.Frame(container, bg=PALETTE["panel"])
    btn_row.pack(fill="x", pady=(14, 0))
    close_btn = tk.Button(
        btn_row, text="Close", command=win.destroy,
        bg=PALETTE["accent"], fg="#1a1306", activebackground=PALETTE["accent_dim"],
        activeforeground="#1a1306", relief="flat",
        font=("Helvetica Neue", 11, "bold"), padx=18, pady=6, cursor="hand2",
        borderwidth=0, highlightthickness=0,
    )
    close_btn.pack(side="right")

    win.bind("<Escape>", lambda _e: win.destroy())
    win.update_idletasks()

    # Center over parent.
    root = parent.winfo_toplevel()
    px = root.winfo_rootx() + root.winfo_width() // 2 - win.winfo_width() // 2
    py = root.winfo_rooty() + root.winfo_height() // 2 - win.winfo_height() // 2
    win.geometry(f"+{max(px,0)}+{max(py,0)}")

    win.grab_set()
    close_btn.focus_set()


class LabeledEntry(ttk.Frame):
    """Label + info button + entry + unit suffix."""

    def __init__(self, master, label, unit, default, on_change,
                 width=10, hint="", info=None):
        super().__init__(master, style="Card.TFrame")
        self.var = tk.StringVar(value=str(default))
        self.var.trace_add("write", lambda *_: on_change())

        head = ttk.Frame(self, style="Card.TFrame")
        head.grid(row=0, column=0, sticky="ew", padx=(10, 8), pady=(8, 2))

        ttk.Label(head, text=label, style="Field.TLabel").pack(side="left")
        if info is not None:
            info_btn = tk.Label(
                head, text=" ⓘ ", cursor="hand2",
                bg=PALETTE["panel_alt"], fg=PALETTE["muted"],
                font=("Helvetica Neue", 11, "bold"),
            )
            info_btn.pack(side="left", padx=(4, 0))
            info_btn.bind("<Enter>", lambda _e, w=info_btn: w.configure(fg=PALETTE["accent"]))
            info_btn.bind("<Leave>", lambda _e, w=info_btn: w.configure(fg=PALETTE["muted"]))
            info_btn.bind(
                "<Button-1>",
                lambda _e, title=info[0], body=info[1]: show_info_modal(self, title, body),
            )

        entry = ttk.Entry(self, textvariable=self.var, width=width, style="Field.TEntry",
                          justify="right")
        entry.grid(row=0, column=1, sticky="e", padx=(0, 6), pady=(8, 2))

        unit_lbl = ttk.Label(self, text=unit, style="Unit.TLabel", width=4, anchor="w")
        unit_lbl.grid(row=0, column=2, sticky="w", padx=(0, 10), pady=(8, 2))

        if hint:
            hint_lbl = ttk.Label(self, text=hint, style="Hint.TLabel")
            hint_lbl.grid(row=1, column=0, columnspan=3, sticky="w",
                          padx=10, pady=(0, 8))
        else:
            ttk.Frame(self, height=6, style="Card.TFrame").grid(row=1, column=0)

        self.columnconfigure(0, weight=1)

    def get_float(self, default=0.0) -> float:
        try:
            return float(self.var.get())
        except (ValueError, TypeError):
            return default


class ResultRow(ttk.Frame):
    def __init__(self, master, label, unit, accent=False, big=False):
        super().__init__(master, style="Card.TFrame")
        self.unit = unit
        self._default_style = "ResultBig.TLabel" if big else (
            "ResultAccent.TLabel" if accent else "Result.TLabel"
        )
        ttk.Label(self, text=label, style="ResultLabel.TLabel").grid(
            row=0, column=0, sticky="w", padx=(12, 8), pady=4
        )
        self.value_lbl = ttk.Label(self, text="—", style=self._default_style, anchor="e")
        self.value_lbl.grid(row=0, column=1, sticky="e", padx=(0, 4), pady=4)
        ttk.Label(self, text=unit, style="Unit.TLabel", width=5, anchor="w").grid(
            row=0, column=2, sticky="w", padx=(0, 12), pady=4
        )
        self.columnconfigure(1, weight=1)

    def set_value(self, value: float, fmt="{:.3f}"):
        self.value_lbl.configure(text=fmt.format(value), style=self._default_style)

    def set_pin_value(self, raw: float, warn_threshold: int = 8):
        n = math.ceil(raw) if math.isfinite(raw) else 0
        text = f"{n}   (calc {raw:.2f})"
        warn = n >= warn_threshold
        self.value_lbl.configure(
            text=text,
            style="ResultWarn.TLabel" if warn else self._default_style,
        )


class SectionPanel(ttk.Frame):
    """Inputs + results for one parachute section (drogue or main)."""

    def __init__(self, master, title, defaults, on_change):
        super().__init__(master, style="Section.TFrame")
        self.on_change = on_change

        header = ttk.Frame(self, style="Header.TFrame")
        header.pack(fill="x", padx=0, pady=0)
        ttk.Label(header, text=title, style="SectionTitle.TLabel").pack(
            side="left", padx=16, pady=10
        )

        body = ttk.Frame(self, style="Section.TFrame")
        body.pack(fill="both", expand=True, padx=14, pady=(8, 14))

        # Inputs
        in_card = ttk.Frame(body, style="Card.TFrame")
        in_card.pack(fill="x", pady=(0, 10))
        ttk.Label(in_card, text="GEOMETRY & TARGET", style="GroupLabel.TLabel").pack(
            anchor="w", padx=12, pady=(10, 4)
        )
        self.diameter = LabeledEntry(
            in_card, "Inner diameter", "in", defaults["d"], on_change,
            hint="Tube I.D. of the pressurised section.",
            info=INFO["diameter"],
        )
        self.diameter.pack(fill="x", padx=4)
        self.length = LabeledEntry(
            in_card, "Section length", "in", defaults["l"], on_change,
            hint="Distance between bulkhead and nose-cone / coupler.",
            info=INFO["length"],
        )
        self.length.pack(fill="x", padx=4)
        self.target_p = LabeledEntry(
            in_card, "Target pressure", "psi", defaults["p"], on_change,
            hint="15 psi is the typical baseline target.",
            info=INFO["target_p"],
        )
        self.target_p.pack(fill="x", padx=4)
        self.cd = LabeledEntry(
            in_card, "Drag coefficient", "Cd", defaults["cd"], on_change,
            hint=defaults["cd_hint"],
            info=INFO["cd"],
        )
        self.cd.pack(fill="x", padx=4, pady=(0, 8))

        # Results
        out_card = ttk.Frame(body, style="Card.TFrame")
        out_card.pack(fill="x", pady=(0, 0))
        ttk.Label(out_card, text="RESULTS", style="GroupLabel.TLabel").pack(
            anchor="w", padx=12, pady=(10, 4)
        )

        self.r_area = ResultRow(out_card, "Pressurised area", "in²")
        self.r_area.pack(fill="x", padx=4)
        self.r_volume = ResultRow(out_card, "Pressurised volume", "in³")
        self.r_volume.pack(fill="x", padx=4)
        self.r_fgas = ResultRow(out_card, "Gas force at target pressure", "lb")
        self.r_fgas.pack(fill="x", padx=4)
        self.r_bpbase = ResultRow(out_card, "Baseline BP charge", "g")
        self.r_bpbase.pack(fill="x", padx=4, pady=(0, 6))

        ttk.Separator(out_card).pack(fill="x", padx=12, pady=4)

        ttk.Label(out_card, text="WITH SHEAR-PIN LOAD", style="GroupLabel.TLabel").pack(
            anchor="w", padx=12, pady=(2, 4)
        )
        self.r_dragload = ResultRow(out_card, "Drag-separation load", "lb")
        self.r_dragload.pack(fill="x", padx=4)
        self.r_pinload = ResultRow(out_card, "Pin demand (load × SF)", "lb")
        self.r_pinload.pack(fill="x", padx=4)
        self.r_pins = ResultRow(out_card, "Pins required", "pins", accent=True)
        self.r_pins.pack(fill="x", padx=4)
        self.r_restraint = ResultRow(out_card, "Total pin restraint", "lb")
        self.r_restraint.pack(fill="x", padx=4)
        self.r_pnew = ResultRow(out_card, "Required pressure", "psi")
        self.r_pnew.pack(fill="x", padx=4)
        self.r_bpnew = ResultRow(out_card, "Required BP charge", "g", big=True)
        self.r_bpnew.pack(fill="x", padx=4, pady=(0, 6))

        self.advice = ttk.Label(out_card, text="", style="Advice.TLabel")
        self.advice.pack(fill="x", padx=12, pady=(0, 10))
        self.advice.pack_forget()

        self.section_name = title.replace(" Section", "").lower()

    def inputs(self):
        return (
            self.diameter.get_float(),
            self.length.get_float(),
            self.target_p.get_float(),
            self.cd.get_float(0.4),
        )

    PIN_WARN = 8

    def render(self, r: SectionResult):
        self.r_area.set_value(r.area_in2)
        self.r_volume.set_value(r.volume_in3, "{:.2f}")
        self.r_fgas.set_value(r.f_gas_lb, "{:.2f}")
        self.r_bpbase.set_value(r.bp_baseline_g, "{:.3f}")
        self.r_dragload.set_value(r.drag_load_lb, "{:.2f}")
        self.r_pinload.set_value(r.pin_load_lb, "{:.2f}")
        self.r_pins.set_pin_value(r.pins_raw, self.PIN_WARN)
        self.r_restraint.set_value(r.restraint_lb, "{:.1f}")
        self.r_pnew.set_value(r.p_new_psi, "{:.3f}")
        self.r_bpnew.set_value(r.bp_new_g, "{:.3f}")

        if r.pins_ceil >= self.PIN_WARN:
            msg = (f"⚠  {r.pins_ceil} pins is a lot of holes around the airframe. "
                   f"Either switch to a stronger pin (e.g. 4-40 ≈ 53 lb, "
                   f"6-32 ≈ 80 lb) so the count drops below ~6–8, or revisit "
                   f"the inputs — max-Q, the drag coefficient, or the safety "
                   f"factor may be overestimated.")
            self.advice.configure(text=msg)
            self.advice.pack(fill="x", padx=12, pady=(0, 10))
        else:
            self.advice.configure(text="")
            self.advice.pack_forget()


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Shear Pin & Black Powder Calculator")
        self.geometry("1180x820")
        self.minsize(1040, 720)
        self.configure(bg=PALETTE["bg"])
        self._init_style()
        self._build()
        self.recalculate()

    # ---- style
    def _init_style(self):
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        style.configure(".", background=PALETTE["bg"], foreground=PALETTE["text"],
                        font=("Helvetica Neue", 11))
        style.configure("App.TFrame", background=PALETTE["bg"])
        style.configure("Section.TFrame", background=PALETTE["panel"])
        style.configure("Card.TFrame", background=PALETTE["panel_alt"])
        style.configure("Header.TFrame", background=PALETTE["panel"])

        style.configure("Title.TLabel", background=PALETTE["bg"],
                        foreground=PALETTE["text"],
                        font=("Helvetica Neue", 22, "bold"))
        style.configure("Subtitle.TLabel", background=PALETTE["bg"],
                        foreground=PALETTE["muted"],
                        font=("Helvetica Neue", 11))
        style.configure("SectionTitle.TLabel", background=PALETTE["panel"],
                        foreground=PALETTE["accent"],
                        font=("Helvetica Neue", 14, "bold"))
        style.configure("GroupLabel.TLabel", background=PALETTE["panel_alt"],
                        foreground=PALETTE["muted"],
                        font=("Helvetica Neue", 9, "bold"))
        style.configure("Field.TLabel", background=PALETTE["panel_alt"],
                        foreground=PALETTE["text"])
        style.configure("Unit.TLabel", background=PALETTE["panel_alt"],
                        foreground=PALETTE["muted"])
        style.configure("Hint.TLabel", background=PALETTE["panel_alt"],
                        foreground=PALETTE["muted"],
                        font=("Helvetica Neue", 9, "italic"))
        style.configure("ResultLabel.TLabel", background=PALETTE["panel_alt"],
                        foreground=PALETTE["text"])
        style.configure("Result.TLabel", background=PALETTE["panel_alt"],
                        foreground=PALETTE["text"],
                        font=("Menlo", 12))
        style.configure("ResultAccent.TLabel", background=PALETTE["panel_alt"],
                        foreground=PALETTE["warn"],
                        font=("Menlo", 12, "bold"))
        style.configure("ResultBig.TLabel", background=PALETTE["panel_alt"],
                        foreground=PALETTE["accent"],
                        font=("Menlo", 16, "bold"))
        style.configure("ResultWarn.TLabel", background=PALETTE["panel_alt"],
                        foreground="#ff6b6b",
                        font=("Menlo", 12, "bold"))
        style.configure("Advice.TLabel", background=PALETTE["panel_alt"],
                        foreground="#ffb1b1",
                        font=("Helvetica Neue", 10),
                        wraplength=460, justify="left")

        style.configure("Field.TEntry",
                        fieldbackground=PALETTE["panel"],
                        background=PALETTE["panel"],
                        foreground=PALETTE["text"],
                        bordercolor=PALETTE["border"],
                        lightcolor=PALETTE["border"],
                        darkcolor=PALETTE["border"],
                        insertcolor=PALETTE["accent"])
        style.map("Field.TEntry",
                  fieldbackground=[("focus", PALETTE["bg"])],
                  bordercolor=[("focus", PALETTE["accent"])])

        style.configure("TSeparator", background=PALETTE["border"])
        style.configure("Accent.TButton",
                        background=PALETTE["accent"],
                        foreground="#1a1306",
                        font=("Helvetica Neue", 11, "bold"),
                        borderwidth=0, padding=(14, 8))
        style.map("Accent.TButton",
                  background=[("active", PALETTE["accent_dim"])])
        style.configure("Ghost.TButton",
                        background=PALETTE["panel"],
                        foreground=PALETTE["text"],
                        borderwidth=0, padding=(12, 8))
        style.map("Ghost.TButton",
                  background=[("active", PALETTE["panel_alt"])])

    # ---- layout
    def _build(self):
        root = ttk.Frame(self, style="App.TFrame")
        root.pack(fill="both", expand=True, padx=18, pady=14)

        # Header
        head = ttk.Frame(root, style="App.TFrame")
        head.pack(fill="x", pady=(0, 10))
        ttk.Label(head, text="Shear Pin & Black Powder Calculator",
                  style="Title.TLabel").pack(anchor="w")
        ttk.Label(
            head,
            text=("Dual-deployment sizing — port of icl-rocketry/Shearpin-BP-calculator. "
                  "All quantities update live."),
            style="Subtitle.TLabel",
        ).pack(anchor="w", pady=(2, 0))

        # Buttons
        btns = ttk.Frame(head, style="App.TFrame")
        btns.pack(anchor="e", pady=(6, 0))
        ttk.Button(btns, text="Reset to defaults", style="Ghost.TButton",
                   command=self.reset_defaults).pack(side="right", padx=(8, 0))
        ttk.Button(btns, text="Recalculate", style="Accent.TButton",
                   command=self.recalculate).pack(side="right")

        # Shared params bar
        shared = ttk.Frame(root, style="Section.TFrame")
        shared.pack(fill="x", pady=(0, 12))
        ttk.Label(shared, text="SHARED PARAMETERS", style="SectionTitle.TLabel").pack(
            anchor="w", padx=16, pady=(10, 0)
        )
        shared_body = ttk.Frame(shared, style="Card.TFrame")
        shared_body.pack(fill="x", padx=14, pady=(8, 14))

        # 2-column grid for shared params
        grid = ttk.Frame(shared_body, style="Card.TFrame")
        grid.pack(fill="x", padx=4, pady=4)

        self.f_pin = LabeledEntry(
            grid, "Shear pin force", "lb", 35, self.recalculate,
            hint="2-56 nylon ≈ 35 lb · 4-40 nylon ≈ 53 lb · 6-32 ≈ 80 lb.",
            info=INFO["pin"],
        )
        self.q_pa = LabeledEntry(
            grid, "Max dynamic pressure", "Pa", 30000, self.recalculate,
            hint="From OpenRocket max-Q. ~30 kPa ≈ Mach 0.65 at sea level.",
            info=INFO["q"],
        )
        self.safety_factor = LabeledEntry(
            grid, "Pin safety factor", "×", 2.0, self.recalculate,
            hint="Multiplier on the drag-separation load.",
            info=INFO["sf"],
        )

        self.f_pin.grid(row=0, column=0, sticky="nsew", padx=4, pady=4)
        self.q_pa.grid(row=0, column=1, sticky="nsew", padx=4, pady=4)
        self.safety_factor.grid(row=0, column=2, sticky="nsew", padx=4, pady=4)

        for c in range(3):
            grid.columnconfigure(c, weight=1, uniform="shared")

        # Two section panels
        sections = ttk.Frame(root, style="App.TFrame")
        sections.pack(fill="both", expand=True)

        self.drogue = SectionPanel(
            sections, "Drogue Section",
            defaults={
                "d": 6.0, "l": 13.0, "p": 15.0, "cd": 0.6,
                "cd_hint": "≈ 0.6 — drag on everything forward of the drogue joint.",
            },
            on_change=self.recalculate,
        )
        self.main = SectionPanel(
            sections, "Main Section",
            defaults={
                "d": 6.0, "l": 13.0, "p": 15.0, "cd": 0.4,
                "cd_hint": "≈ 0.4 — nose-cone drag only.",
            },
            on_change=self.recalculate,
        )
        self.drogue.pack(side="left", fill="both", expand=True, padx=(0, 7))
        self.main.pack(side="left", fill="both", expand=True, padx=(7, 0))

        # Footer / summary strip
        self.footer = ttk.Frame(root, style="Section.TFrame")
        self.footer.pack(fill="x", pady=(12, 0))
        self.summary_lbl = ttk.Label(
            self.footer, text="", style="SectionTitle.TLabel",
            font=("Menlo", 11),
        )
        self.summary_lbl.pack(anchor="w", padx=16, pady=10)

    # ---- behaviour
    def reset_defaults(self):
        defaults = {
            self.f_pin: "35",
            self.q_pa: "30000",
            self.safety_factor: "2.0",
            self.drogue.diameter: "6",
            self.drogue.length: "13",
            self.drogue.target_p: "15",
            self.drogue.cd: "0.6",
            self.main.diameter: "6",
            self.main.length: "13",
            self.main.target_p: "15",
            self.main.cd: "0.4",
        }
        for field, val in defaults.items():
            field.var.set(val)

    def recalculate(self, *_):
        f_pin = self.f_pin.get_float(1.0) or 1.0
        q_pa = self.q_pa.get_float()
        sf = self.safety_factor.get_float(1.0)

        d_d, l_d, p_d, cd_d = self.drogue.inputs()
        d_m, l_m, p_m, cd_m = self.main.inputs()

        drogue_res = calc_section(d_d, l_d, p_d, q_pa, cd_d, sf, f_pin)
        main_res   = calc_section(d_m, l_m, p_m, q_pa, cd_m, sf, f_pin)

        self.drogue.render(drogue_res)
        self.main.render(main_res)

        self.summary_lbl.configure(
            text=(
                f"Drogue BP  {drogue_res.bp_new_g:6.3f} g   "
                f"@ {drogue_res.p_new_psi:5.2f} psi   "
                f"pins: {drogue_res.pins_ceil} "
                f"(holds {drogue_res.restraint_lb:.0f} lb vs "
                f"{drogue_res.pin_load_lb:.0f} lb demand)"
                "        "
                f"Main BP  {main_res.bp_new_g:6.3f} g   "
                f"@ {main_res.p_new_psi:5.2f} psi   "
                f"pins: {main_res.pins_ceil} "
                f"(holds {main_res.restraint_lb:.0f} lb vs "
                f"{main_res.pin_load_lb:.0f} lb demand)"
            )
        )


if __name__ == "__main__":
    App().mainloop()
