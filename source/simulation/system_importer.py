# -*- coding: utf-8 -*-
"""First-Mile Organic / OPV Molecule & `MolForge` (`dynamol.run_bundle.v1`) System Importer.

Bridges external force-field builders (`MolForge`, `Sobtop`, `ACPYPE`, `LigParGen`, `OpenFF`)
into a physically valid GROMACS working directory by:
1. Importing `MolForge` `dynamol.run_bundle.v1` folders or `.zip` archives with strict
   path-traversal rejection (`..` / absolute paths blocked).
2. Assembling multi-component organic `.itp` + `.gro` directories into a clean `system.top`:
   - Automatically extracts, deduplicates (detecting conflicting LJ sigma/epsilon parameters!),
     and hoists all `[ atomtypes ]` directives into `merged_atomtypes.itp` BEFORE any
     `[ moleculetype ]` directive (eliminating GROMACS `Invalid order for directive atomtypes`).
   - Reconciles `[ molecules ]` counts against actual `.gro` coordinate blocks and computes
     total net system charge.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import json
from pathlib import Path
import re
import shutil
import tempfile
from typing import Any, Dict, List, Optional, Tuple
import zipfile

from core.io_safety import resolve_within_dir
from plugins.viewport.protocol import parse_gro_frame


@dataclass
class ImportedMolSpec:
    name: str
    itp_filename: str
    atom_count: int
    unit_charge: float


@dataclass
class SystemImportResult:
    status: str
    mode: str
    target_dir: str
    gro_file: str = ""
    top_file: str = ""
    merged_atomtypes_file: str = ""
    imported_itps: List[str] = field(default_factory=list)
    molecule_counts: List[Tuple[str, int]] = field(default_factory=list)
    total_atoms: int = 0
    net_charge: float = 0.0
    warnings: List[str] = field(default_factory=list)
    error: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "status": self.status,
            "mode": self.mode,
            "target_dir": self.target_dir,
            "gro_file": self.gro_file,
            "top_file": self.top_file,
            "merged_atomtypes_file": self.merged_atomtypes_file,
            "imported_itps": self.imported_itps,
            "molecule_counts": self.molecule_counts,
            "total_atoms": self.total_atoms,
            "net_charge": round(self.net_charge, 6),
            "warnings": self.warnings,
            "error": self.error,
        }


def _split_atomtypes_from_itp(itp_text: str) -> Tuple[Dict[str, str], str, Optional[str], int, float]:
    """Strip `[ atomtypes ]` lines out of an `.itp` file and return cleaned `.itp` + mol metadata."""
    atomtypes: Dict[str, str] = {}
    cleaned_lines: List[str] = []
    section = ""
    mol_name: Optional[str] = None
    atom_count = 0
    unit_charge = 0.0

    for raw in itp_text.splitlines():
        stripped = raw.split(";", 1)[0].strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            sec = stripped[1:-1].strip().lower()
            section = sec
            if sec == "atomtypes":
                continue
            cleaned_lines.append(raw)
            continue

        if section == "atomtypes":
            if stripped and not stripped.startswith("#"):
                parts = stripped.split()
                atype = parts[0]
                atomtypes[atype] = raw.strip()
            continue

        cleaned_lines.append(raw)
        if not stripped or stripped.startswith("#"):
            continue
        parts = stripped.split()
        if section == "moleculetype" and len(parts) >= 1 and mol_name is None:
            mol_name = parts[0]
        elif section == "atoms" and len(parts) >= 7 and parts[0].isdigit():
            atom_count += 1
            try:
                unit_charge += float(parts[6])
            except ValueError:
                pass

    return atomtypes, "\n".join(cleaned_lines) + "\n", mol_name, atom_count, unit_charge


def _infer_molecules_from_gro(gro_path: Path, known_mols: Dict[str, ImportedMolSpec]) -> List[Tuple[str, int]]:
    """Infer ordered `(mol_name, count)` blocks from `.gro` atoms using atom counts per molecule."""
    frame = parse_gro_frame(gro_path)
    if not frame.atoms or not known_mols:
        return []
    upper_map = {k.upper(): v for k, v in known_mols.items()}
    blocks: List[Tuple[str, int]] = []
    i = 0
    n = len(frame.atoms)
    while i < n:
        res_up = frame.atoms[i].res_name.upper()
        spec = upper_map.get(res_up)
        if spec is None or spec.atom_count <= 0 or i + spec.atom_count > n:
            # Fallback: if single molecule type divides remaining atoms
            if len(known_mols) == 1:
                only = next(iter(known_mols.values()))
                if only.atom_count > 0 and (n - i) % only.atom_count == 0:
                    cnt = (n - i) // only.atom_count
                    blocks.append((only.name, cnt))
                    break
            return []
        if blocks and blocks[-1][0] == spec.name:
            blocks[-1] = (spec.name, blocks[-1][1] + 1)
        else:
            blocks.append((spec.name, 1))
        i += spec.atom_count
    return blocks


def _safe_extract_zip(zip_path: Path, extract_dir: Path) -> None:
    with zipfile.ZipFile(zip_path, "r") as zf:
        for member in zf.infolist():
            rel = member.filename.replace("\\", "/")
            if rel.startswith("/") or ".." in Path(rel).parts:
                raise ValueError(f"Blocked unsafe path traversal in ZIP archive: {member.filename!r}")
            resolve_within_dir(extract_dir, rel)
        zf.extractall(extract_dir)


def import_organic_or_molforge_system(
    source_path: str | Path,
    target_work_dir: str | Path,
    defaults_rule: str = "1 2 yes 0.5 0.833333",
) -> SystemImportResult:
    """Import a `MolForge` (`dynamol.run_bundle.v1`) bundle or organic `.itp` + `.gro` folder."""
    src = Path(source_path).resolve()
    dst = Path(target_work_dir).resolve()
    dst.mkdir(parents=True, exist_ok=True)

    temp_dir_obj = None
    try:
        if src.is_file() and src.suffix.lower() == ".zip":
            temp_dir_obj = tempfile.TemporaryDirectory(prefix="gmx_gui_import_")
            work_src = Path(temp_dir_obj.name)
            _safe_extract_zip(src, work_src)
            # Descend into single top-level wrapper folder if present
            subdirs = [x for x in work_src.iterdir()]
            if len(subdirs) == 1 and subdirs[0].is_dir():
                work_src = subdirs[0]
        elif src.is_dir():
            work_src = src
        else:
            return SystemImportResult(
                status="ERROR",
                mode="unknown",
                target_dir=str(dst),
                error=f"Source must be a directory or .zip bundle: {src}",
            )

        bundle_json = work_src / "bundle.json"
        is_molforge = bundle_json.is_file()
        mode = "molforge_bundle" if is_molforge else "organic_itp_folder"
        warnings: List[str] = []

        if is_molforge:
            meta = json.loads(bundle_json.read_text(encoding="utf-8", errors="replace"))
            schema = str(meta.get("schema", "dynamol.run_bundle.v1"))
            if "run_bundle" not in schema and "molforge" not in schema:
                warnings.append(f"Non-standard bundle.json schema={schema!r}; proceeding with topology normalization.")

        gros = sorted([p for p in work_src.rglob("*.gro") if not p.name.startswith("preview_tagged")])
        if not gros:
            return SystemImportResult(
                status="ERROR",
                mode=mode,
                target_dir=str(dst),
                error="No coordinate file (.gro) found in source bundle.",
            )
        src_gro = next((g for g in gros if g.name == "frame.gro"), gros[0])

        # Validate no unsafe `#include` traversal in any incoming .top/.itp
        inc_re = re.compile(r'^\s*#include\s+["<]([^">]+)[">]')
        for tf in (*work_src.rglob("*.top"), *work_src.rglob("*.itp")):
            for line in tf.read_text(encoding="utf-8", errors="replace").splitlines():
                m = inc_re.match(line)
                if m:
                    inc = m.group(1).strip()
                    if ".ff/" not in inc.replace("\\", "/"):
                        resolve_within_dir(work_src, inc)

        # Copy coordinate and optional .mdp / .ndx files
        dst_gro = dst / src_gro.name
        if src_gro.resolve() != dst_gro.resolve():
            shutil.copy2(src_gro, dst_gro)
        for extra_p in (*work_src.glob("*.mdp"), *work_src.glob("*.ndx")):
            target_p = dst / extra_p.name
            if extra_p.resolve() != target_p.resolve():
                shutil.copy2(extra_p, target_p)

        # Collect and normalize all .itp files: hoist & deduplicate [ atomtypes ]
        itp_files = sorted([p for p in work_src.rglob("*.itp") if p.name != "merged_atomtypes.itp"])
        itp_out_dir = dst / "itp"
        itp_out_dir.mkdir(parents=True, exist_ok=True)

        global_atomtypes: Dict[str, Tuple[str, str]] = {}
        mol_specs: Dict[str, ImportedMolSpec] = {}
        imported_itp_rels: List[str] = []

        for itp_p in itp_files:
            atypes, clean_body, mol_name, nat, q_unit = _split_atomtypes_from_itp(
                itp_p.read_text(encoding="utf-8", errors="replace")
            )
            for at_name, at_line in atypes.items():
                norm_params = " ".join(at_line.split(";")[0].split()[1:])
                if at_name in global_atomtypes:
                    prev_params, prev_src = global_atomtypes[at_name]
                    if prev_params != norm_params:
                        warnings.append(
                            f"Atomtype '{at_name}' parameter mismatch between {prev_src} and {itp_p.name}; kept first definition."
                        )
                else:
                    global_atomtypes[at_name] = (norm_params, itp_p.name)

            if mol_name:
                rel_itp = f"itp/{itp_p.name}"
                (itp_out_dir / itp_p.name).write_text(clean_body, encoding="utf-8")
                imported_itp_rels.append(rel_itp)
                mol_specs[mol_name] = ImportedMolSpec(
                    name=mol_name,
                    itp_filename=rel_itp,
                    atom_count=nat,
                    unit_charge=q_unit,
                )

        existing_tops = sorted(work_src.glob("*.top"))
        merged_at_rel = ""
        if global_atomtypes:
            merged_at_rel = "itp/merged_atomtypes.itp"
            at_lines = ["; Auto-hoisted & deduplicated [ atomtypes ] by GROMACS-GUI v4.4.8", "[ atomtypes ]"]
            for at_name in sorted(global_atomtypes.keys()):
                params, src_tag = global_atomtypes[at_name]
                at_lines.append(f"  {at_name:<10s} {params} ; from {src_tag}")
            (dst / merged_at_rel).write_text("\n".join(at_lines) + "\n", encoding="utf-8")

        # Determine [ molecules ] list either from existing .top or directly from .gro
        mol_counts: List[Tuple[str, int]] = []
        if existing_tops and not mol_specs:
            # Self-contained .top without separate molecule .itp files
            src_top = existing_tops[0]
            dst_top = dst / src_top.name
            if src_top.resolve() != dst_top.resolve():
                shutil.copy2(src_top, dst_top)
            frame = parse_gro_frame(dst_gro)
            return SystemImportResult(
                status="OK",
                mode=mode,
                target_dir=str(dst),
                gro_file=dst_gro.name,
                top_file=dst_top.name,
                total_atoms=frame.atom_count,
                warnings=warnings,
            )

        if existing_tops:
            sec = ""
            for raw in existing_tops[0].read_text(encoding="utf-8", errors="replace").splitlines():
                cl = raw.split(";", 1)[0].strip()
                if cl.startswith("[") and cl.endswith("]"):
                    sec = cl[1:-1].strip().lower()
                    continue
                if sec == "molecules" and cl and not cl.startswith("#"):
                    pts = cl.split()
                    if len(pts) >= 2 and pts[1].isdigit():
                        mol_counts.append((pts[0], int(pts[1])))

        if not mol_counts:
            mol_counts = _infer_molecules_from_gro(dst_gro, mol_specs)

        frame = parse_gro_frame(dst_gro)
        expected_atoms = sum(mol_specs[m].atom_count * c for m, c in mol_counts if m in mol_specs)
        if mol_counts and expected_atoms != frame.atom_count:
            warnings.append(
                f"Topology [ molecules ] atom sum ({expected_atoms}) differs from {dst_gro.name} atom count ({frame.atom_count})."
            )

        net_q = sum(mol_specs[m].unit_charge * c for m, c in mol_counts if m in mol_specs)
        if abs(net_q) > 0.05:
            warnings.append(f"Non-zero system net charge ({net_q:+.4f} e); consider `gmx genion` neutralization before PME.")

        # Emit clean GROMACS-compliant system.top with [ defaults ] -> [ atomtypes ] -> [ moleculetype ] -> [ molecules ]
        top_lines = [
            "; Auto-assembled organic/OPV topology by GROMACS-GUI v4.4.8",
            "[ defaults ]",
            "; nbfunc  comb-rule  gen-pairs  fudgeLJ  fudgeQQ",
            f"  {defaults_rule}",
            "",
        ]
        if merged_at_rel:
            top_lines.append(f'#include "{merged_at_rel}"')
        for rel_itp in imported_itp_rels:
            top_lines.append(f'#include "{rel_itp}"')
        top_lines.extend(["", "[ system ]", f"  {frame.title or 'Imported Organic OPV System'}", "", "[ molecules ]", "; Compound        #mols"])
        for m_name, cnt in mol_counts:
            top_lines.append(f"  {m_name:<15s} {cnt}")
        top_lines.append("")

        dst_top = dst / "system.top"
        dst_top.write_text("\n".join(top_lines), encoding="utf-8")

        return SystemImportResult(
            status="OK",
            mode=mode,
            target_dir=str(dst),
            gro_file=dst_gro.name,
            top_file=dst_top.name,
            merged_atomtypes_file=merged_at_rel,
            imported_itps=imported_itp_rels,
            molecule_counts=mol_counts,
            total_atoms=frame.atom_count,
            net_charge=net_q,
            warnings=warnings,
        )
    except ValueError as exc:
        return SystemImportResult(status="BLOCKED", mode="security_guard", target_dir=str(dst), error=str(exc))
    except Exception as exc:
        return SystemImportResult(status="ERROR", mode="exception", target_dir=str(dst), error=str(exc))
    finally:
        if temp_dir_obj is not None:
            temp_dir_obj.cleanup()
