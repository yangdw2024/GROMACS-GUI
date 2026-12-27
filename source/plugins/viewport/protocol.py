# -*- coding: utf-8 -*-
"""3D Viewport Plugin Protocol, `.gro`/`.ndx` fast parsers, SA Z-plane solver, and `molnova.scene.v1` builder."""

from __future__ import annotations

from dataclasses import dataclass, field
import json
from pathlib import Path
import re
from typing import Any, Dict, List, Optional, Set, Tuple

SCENE_SCHEMA_V1 = "molnova.scene.v1"
STYLE_CONTRACT_V1 = "ecofig.style.v1"

ELEMENT_COLORS_HEX: Dict[str, str] = {
    "H": "#F8FAFC",
    "C": "#334155",
    "N": "#2563EB",
    "O": "#DC2626",
    "S": "#EAB308",
    "F": "#10B981",
    "CL": "#16A34A",
    "BR": "#991B1B",
    "I": "#7E22CE",
    "P": "#F97316",
    "SI": "#D97706",
    "NA": "#6366F1",
    "K": "#8B5CF6",
    "ZN": "#64748B",
    "FE": "#B45309",
    "MG": "#22C55E",
    "CA": "#14B8A6",
    "CG_BB": "#EC4899",
    "CG_SC": "#A855F7",
    "CG_W": "#06B6D4",
}


@dataclass
class GroAtom:
    serial_1based: int
    res_id: int
    res_name: str
    atom_name: str
    element: str
    x_nm: float
    y_nm: float
    z_nm: float


@dataclass
class GroFrame:
    title: str
    atoms: List[GroAtom]
    box_nm: Tuple[float, float, float]
    source_path: str = ""

    @property
    def atom_count(self) -> int:
        return len(self.atoms)

    @property
    def z_bounds_nm(self) -> Tuple[float, float]:
        if not self.atoms:
            return (0.0, max(1.0, self.box_nm[2]))
        zs = [a.z_nm for a in self.atoms]
        return (min(zs), max(zs))


@dataclass
class SaSlicePreview:
    mode: str
    solvent_resname: str
    total_solvent_molecules: int
    delete_molecules: int
    z_cut_nm: float
    z_min_nm: float
    z_max_nm: float
    deleted_atom_indices_1based: Set[int] = field(default_factory=set)
    solvent_atom_indices_1based: Set[int] = field(default_factory=set)


@dataclass
class ViewportSceneState:
    structure_path: str
    trajectory_path: str = ""
    topology_path: str = ""
    ndx_path: str = ""
    frame_index: int = 0
    highlighted_ndx_group: str = ""
    highlighted_atoms_1based: Set[int] = field(default_factory=set)
    sa_preview: Optional[SaSlicePreview] = None
    background: str = "white"
    projection: str = "orthographic"
    dpi: int = 300
    resolution: Tuple[int, int] = (1920, 1080)
    title: str = "GROMACS-GUI 3D Scene"


def infer_element_from_atom_name(atom_name: str, res_name: str = "") -> str:
    cleaned = re.sub(r"^[0-9]+", "", atom_name.strip())
    if not cleaned:
        return "C"
    up = cleaned.upper()
    res_up = res_name.strip().upper()
    if up == "BB" or (up.startswith("BB") and up[2:].isdigit()):
        return "CG_BB"
    if up.startswith("SC") and len(up) <= 4 and up[2:].isdigit():
        return "CG_SC"
    if up in {"W", "PW", "WF"} and res_up in {"W", "PW", "WF", "SOL", "CGW"}:
        return "CG_W"
    if up.startswith("FE") and (res_up in {"FE", "FE2", "FE3", "HEM", "HEME"} or len(up) == 2):
        return "FE"
    if up.startswith("MG") and (res_up in {"MG", "MG2+", "ION"} or len(up) == 2):
        return "MG"
    if up == "CA" and res_up in {"CA", "CA2+", "CAL", "ION"}:
        return "CA"
    if up.startswith("CL") and (res_up in {"CL", "CF", "CHCL3", "CB"} or len(up) == 2 or up[2:].isdigit()):
        return "CL"
    if up.startswith("BR"):
        return "BR"
    if up.startswith("SI"):
        return "SI"
    if up.startswith("NA") and res_up in {"NA", "NA+", "ION", "IONS"}:
        return "NA"
    if up.startswith("ZN") and res_up in {"ZN", "ZN2+", "ION"}:
        return "ZN"
    first = up[0]
    if first in {"C", "H", "N", "O", "S", "F", "P", "K", "I", "B"}:
        return first
    return "C"


def parse_gro_frame(gro_path: str | Path, max_atoms: int = 500_000) -> GroFrame:
    p = Path(gro_path)
    raw_lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
    if len(raw_lines) < 3:
        raise ValueError(f"Invalid .gro file (fewer than 3 lines): {p}")

    title = raw_lines[0].strip()
    declared_count = int(raw_lines[1].strip())
    if declared_count < 0 or declared_count > max_atoms:
        raise ValueError(f"Atom count {declared_count} out of supported preview bounds [0, {max_atoms}]")
    if len(raw_lines) < 2 + declared_count + 1:
        raise ValueError(f"Truncated .gro file: declared {declared_count} atoms, got {len(raw_lines)} lines")

    atoms: List[GroAtom] = []
    for idx in range(declared_count):
        line = raw_lines[2 + idx]
        if len(line) < 44:
            parts = line.split()
            if len(parts) < 6:
                raise ValueError(f"Malformed .gro atom line {idx + 3}: {line!r}")
            res_token = parts[0]
            m = re.match(r"^(\d+)(.*)$", res_token)
            res_id = int(m.group(1)) if m else (idx + 1)
            res_name = (m.group(2) if m and m.group(2) else parts[0]).strip()
            atom_name = parts[1].strip()
            x_nm, y_nm, z_nm = float(parts[3]), float(parts[4]), float(parts[5])
        else:
            res_id_raw = line[0:5].strip()
            res_id = int(res_id_raw) if res_id_raw.lstrip("-").isdigit() else (idx + 1)
            res_name = line[5:10].strip() or "MOL"
            atom_name = line[10:15].strip() or "C"
            coords_part = line[20:].split()
            if len(coords_part) < 3:
                raise ValueError(f"Missing coordinates on .gro line {idx + 3}")
            x_nm, y_nm, z_nm = float(coords_part[0]), float(coords_part[1]), float(coords_part[2])

        elem = infer_element_from_atom_name(atom_name, res_name)
        atoms.append(
            GroAtom(
                serial_1based=idx + 1,
                res_id=res_id,
                res_name=res_name,
                atom_name=atom_name,
                element=elem,
                x_nm=x_nm,
                y_nm=y_nm,
                z_nm=z_nm,
            )
        )

    box_tokens = raw_lines[2 + declared_count].split()
    if len(box_tokens) >= 3:
        bx, by, bz = float(box_tokens[0]), float(box_tokens[1]), float(box_tokens[2])
    elif len(box_tokens) == 1:
        bx = by = bz = float(box_tokens[0])
    else:
        bx = by = bz = 0.0

    return GroFrame(title=title, atoms=atoms, box_nm=(bx, by, bz), source_path=str(p))


def parse_ndx_atom_map(ndx_path: str | Path) -> Dict[str, List[int]]:
    p = Path(ndx_path)
    if not p.is_file():
        return {}
    groups: Dict[str, List[int]] = {}
    current: Optional[str] = None
    for raw in p.read_text(encoding="utf-8", errors="replace").splitlines():
        s = raw.strip()
        if not s or s.startswith(";"):
            continue
        if s.startswith("[") and s.endswith("]"):
            current = s[1:-1].strip()
            if current:
                groups.setdefault(current, [])
        elif current:
            for tok in s.split():
                if tok.isdigit():
                    groups[current].append(int(tok))
    return groups


def _group_solvent_molecules(
    frame: GroFrame, solvent_resname: str, atoms_per_mol: int
) -> List[Tuple[float, List[int]]]:
    target = solvent_resname.strip().upper()
    step = max(1, int(atoms_per_mol))
    matched = [a for a in frame.atoms if a.res_name.upper() == target]
    molecules: List[Tuple[float, List[int]]] = []
    for start in range(0, len(matched), step):
        chunk = matched[start : start + step]
        if len(chunk) < step:
            break
        z_mean = sum(a.z_nm for a in chunk) / float(len(chunk))
        molecules.append((z_mean, [a.serial_1based for a in chunk]))
    return molecules


def compute_sa_deletion_preview(
    frame: GroFrame,
    solvent_resname: str,
    atoms_per_mol: int,
    delete_molecules: int,
    mode: str = "z_top",
) -> SaSlicePreview:
    molecules = _group_solvent_molecules(frame, solvent_resname, atoms_per_mol)
    z_min, z_max = frame.z_bounds_nm
    if frame.box_nm[2] > 0:
        z_min = min(z_min, 0.0)
        z_max = max(z_max, frame.box_nm[2])

    all_sol_atoms = {idx for _, idxs in molecules for idx in idxs}
    total_mols = len(molecules)
    del_n = max(0, min(int(delete_molecules), total_mols))
    norm_mode = mode.strip().lower()

    if total_mols == 0 or del_n == 0:
        default_z = z_max if "top" in norm_mode else z_min
        return SaSlicePreview(
            mode=norm_mode,
            solvent_resname=solvent_resname,
            total_solvent_molecules=total_mols,
            delete_molecules=0,
            z_cut_nm=default_z,
            z_min_nm=z_min,
            z_max_nm=z_max,
            deleted_atom_indices_1based=set(),
            solvent_atom_indices_1based=all_sol_atoms,
        )

    if norm_mode == "z_bottom":
        ordered = sorted(molecules, key=lambda item: item[0])
        chosen = ordered[:del_n]
        z_cut = chosen[-1][0]
    elif norm_mode == "top":
        chosen = molecules[:del_n]
        z_cut = sum(z for z, _ in chosen) / float(len(chosen))
    elif norm_mode == "bottom":
        chosen = molecules[-del_n:]
        z_cut = sum(z for z, _ in chosen) / float(len(chosen))
    else:
        norm_mode = "z_top"
        ordered = sorted(molecules, key=lambda item: item[0], reverse=True)
        chosen = ordered[:del_n]
        z_cut = chosen[-1][0]

    deleted_atoms = {idx for _, idxs in chosen for idx in idxs}
    return SaSlicePreview(
        mode=norm_mode,
        solvent_resname=solvent_resname,
        total_solvent_molecules=total_mols,
        delete_molecules=del_n,
        z_cut_nm=round(z_cut, 4),
        z_min_nm=round(z_min, 4),
        z_max_nm=round(z_max, 4),
        deleted_atom_indices_1based=deleted_atoms,
        solvent_atom_indices_1based=all_sol_atoms,
    )


def compute_delete_count_from_z_cut(
    frame: GroFrame,
    solvent_resname: str,
    atoms_per_mol: int,
    z_cut_nm: float,
    mode: str = "z_top",
) -> int:
    molecules = _group_solvent_molecules(frame, solvent_resname, atoms_per_mol)
    if not molecules:
        return 0
    norm_mode = mode.strip().lower()
    if "bottom" in norm_mode:
        return sum(1 for z_c, _ in molecules if z_c <= z_cut_nm)
    return sum(1 for z_c, _ in molecules if z_c >= z_cut_nm)


def write_tagged_preview_gro(
    frame: GroFrame,
    out_gro: Path,
    highlighted_atoms: Optional[Set[int]] = None,
    deleted_atoms: Optional[Set[int]] = None,
) -> Path:
    hl = highlighted_atoms or set()
    dl = deleted_atoms or set()
    out_gro.parent.mkdir(parents=True, exist_ok=True)
    lines = [f"{frame.title} (GROMACS-GUI 3D Preview)", f"{len(frame.atoms):5d}"]
    for atom in frame.atoms:
        res_name = atom.res_name
        if atom.serial_1based in dl:
            res_name = "DEL"
        elif atom.serial_1based in hl:
            res_name = "SEL"
        lines.append(
            f"{atom.res_id % 100000:5d}{res_name[:5]:<5s}{atom.atom_name[:5]:>5s}"
            f"{atom.serial_1based % 100000:5d}{atom.x_nm:8.3f}{atom.y_nm:8.3f}{atom.z_nm:8.3f}"
        )
    bx, by, bz = frame.box_nm
    lines.append(f"{bx:10.5f}{by:10.5f}{bz:10.5f}")
    out_gro.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out_gro


def build_molnova_scene_v1(
    state: ViewportSceneState,
    structure_override: Optional[str] = None,
    gui_version: str = "4.4.4",
) -> Dict[str, Any]:
    struct_ref = structure_override or state.structure_path
    inputs: Dict[str, Any] = {
        "structure": struct_ref,
        "frame": max(0, int(state.frame_index)),
    }
    if state.trajectory_path and not structure_override:
        inputs["trajectory"] = state.trajectory_path
    if state.topology_path:
        inputs["topology"] = state.topology_path

    layers: List[Dict[str, Any]] = []
    sa = state.sa_preview
    if sa and sa.deleted_atom_indices_1based and structure_override:
        sol = sa.solvent_resname.strip().upper() or "SOL"
        layers = [
            {
                "name": "Active Layer (Retained)",
                "selection": f"not resname DEL {sol}",
                "style": "cpk_ball_stick",
                "color_mode": "okabe_ito",
                "ball_scale": 0.9,
                "bond_radius": 0.18,
                "opacity": 1.0,
                "enabled": True,
            },
            {
                "name": f"Retained Solvent ({sol})",
                "selection": f"resname {sol}",
                "style": "licorice",
                "color_mode": "uniform",
                "color": "#94A3B8",
                "bond_radius": 0.12,
                "opacity": 0.35,
                "enabled": True,
            },
            {
                "name": f"SA Slated Deletion ({sa.delete_molecules} mols, Z_cut={sa.z_cut_nm:.2f} nm)",
                "selection": "resname DEL",
                "style": "cpk_ball_stick",
                "color_mode": "uniform",
                "color": "#D55E00",
                "ball_scale": 1.05,
                "bond_radius": 0.20,
                "opacity": 1.0,
                "enabled": True,
            },
        ]
    elif state.highlighted_atoms_1based and structure_override:
        grp_label = state.highlighted_ndx_group or "Selected NDX Group"
        layers = [
            {
                "name": "Background Context",
                "selection": "not resname SEL",
                "style": "licorice",
                "color_mode": "uniform",
                "color": "#94A3B8",
                "bond_radius": 0.12,
                "opacity": 0.28,
                "enabled": True,
            },
            {
                "name": f"NDX Highlight: {grp_label}",
                "selection": "resname SEL",
                "style": "cpk_ball_stick",
                "color_mode": "uniform",
                "color": "#0072B2",
                "ball_scale": 1.0,
                "bond_radius": 0.20,
                "opacity": 1.0,
                "enabled": True,
            },
        ]
    else:
        layers = [
            {
                "name": "Molecular System",
                "selection": "all",
                "style": "cpk_ball_stick",
                "color_mode": "element",
                "ball_scale": 0.85,
                "bond_radius": 0.18,
                "opacity": 1.0,
                "enabled": True,
            }
        ]

    return {
        "schema": SCENE_SCHEMA_V1,
        "style_contract": STYLE_CONTRACT_V1,
        "generator": f"gromacs-gui {gui_version}",
        "title": state.title,
        "preset": "journal-glossy-cpk",
        "background": state.background,
        "projection": state.projection,
        "resolution": [int(state.resolution[0]), int(state.resolution[1])],
        "dpi": int(state.dpi),
        "lighting": {
            "style": "ao-glossy-tachyon",
            "ssao": True,
            "ao_samples": 16,
            "ao_ambient": 0.38,
            "ao_direct": 0.62,
            "shadows": "soft",
        },
        "camera": {
            "rotate_xyz_deg": [0.0, 0.0, 0.0],
        },
        "inputs": inputs,
        "layers": layers,
        "overlays": {
            "show_unit_cell": True,
            "show_colorbar": False,
            "show_scale_bar": True,
        },
    }


def export_molnova_scene_bundle(
    work_dir: str | Path,
    state: ViewportSceneState,
    frame: Optional[GroFrame] = None,
    gui_version: str = "4.4.4",
) -> Tuple[Path, Dict[str, Any]]:
    wd = Path(work_dir).resolve()
    vp_dir = wd / ".gmx_gui_viewport"
    vp_dir.mkdir(parents=True, exist_ok=True)

    needs_tagging = bool(
        frame is not None
        and (
            state.highlighted_atoms_1based
            or (state.sa_preview and state.sa_preview.deleted_atom_indices_1based)
        )
    )
    struct_override: Optional[str] = None
    if needs_tagging and frame is not None:
        tagged_gro = vp_dir / "preview_tagged.gro"
        del_set = state.sa_preview.deleted_atom_indices_1based if state.sa_preview else set()
        write_tagged_preview_gro(
            frame=frame,
            out_gro=tagged_gro,
            highlighted_atoms=state.highlighted_atoms_1based,
            deleted_atoms=del_set,
        )
        struct_override = "preview_tagged.gro"
    else:
        try:
            rel = Path(state.structure_path).resolve().relative_to(wd)
            struct_override = (Path("..") / rel).as_posix()
        except Exception:
            struct_override = str(Path(state.structure_path).resolve())

    manifest = build_molnova_scene_v1(state, structure_override=struct_override, gui_version=gui_version)
    scene_path = vp_dir / "molnova_scene.v1.json"
    scene_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return scene_path, manifest
