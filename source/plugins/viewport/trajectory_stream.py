# -*- coding: utf-8 -*-
"""Pure-Python + NumPy GROMACS `.xtc` / multi-frame `.gro` Trajectory Streamer & Covalent Bond Resolver.

Provides:
- Fast O(n_frames) sparse byte-offset indexing for binary GROMACS `.xtc` (XDR magic 1995/2023)
  and multi-frame `.gro` trajectories without loading full files into RAM.
- Pure-Python GROMACS `3dfcoord` (`xdrfile_decompress_coord_float`) bit-stream decoder so `.xtc`
  trajectories can be scrubbed directly in the built-in 3D viewport even without `gmx` or C++ libs.
- `.top` / `.itp` `[ bonds ]` topology bond expansion + O(N) 3D spatial cell-list covalent bond fallback.
"""

from __future__ import annotations

from dataclasses import dataclass
import importlib.util
import os
from pathlib import Path
import re
import struct
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np

from core.io_safety import resolve_within_dir
from plugins.viewport.protocol import GroAtom, GroFrame, infer_element_from_atom_name

# Standard GROMACS xdrfile_xtc.c magicints table (FIRSTIDX = 9)
_FIRSTIDX = 9
_MAGICINTS: Tuple[int, ...] = (
    0, 0, 0, 0, 0, 0, 0, 0, 0,
    8, 10, 12, 16, 20, 25, 32, 40, 50, 64,
    80, 101, 128, 161, 203, 256, 322, 406, 512, 645,
    812, 1024, 1290, 1625, 2048, 2580, 3250, 4096, 5060, 6501,
    8192, 10321, 13003, 16384, 20642, 26007, 32768, 41285, 52015, 65536,
    82570, 104031, 131072, 165140, 208063, 262144, 330280, 416127, 524287, 660561,
    832255, 1048576, 1321122, 1664510, 2097152, 2642245, 3329021, 4194304, 5284491, 6658042,
    8388607, 10568983, 13316085, 16777216,
)
_LASTIDX = len(_MAGICINTS)

_COVALENT_RADII_NM: Dict[str, float] = {
    "H": 0.032,
    "B": 0.084,
    "C": 0.076,
    "N": 0.071,
    "O": 0.066,
    "F": 0.057,
    "SI": 0.111,
    "P": 0.107,
    "S": 0.105,
    "CL": 0.102,
    "BR": 0.120,
    "I": 0.139,
    "FE": 0.124,
    "ZN": 0.122,
}


@dataclass(frozen=True)
class TrajectoryFrameMeta:
    index: int
    step: int
    time_ps: float
    byte_offset: int
    byte_length: int
    natoms: int
    box_nm: Tuple[float, float, float]


def _sizeofint(size: int) -> int:
    num = 1
    num_of_bits = 0
    while size >= num and num_of_bits < 32:
        num_of_bits += 1
        num <<= 1
    return num_of_bits


def _sizeofints(sizes: Tuple[int, int, int]) -> int:
    product = int(sizes[0]) * int(sizes[1]) * int(sizes[2])
    if product <= 0:
        return 0
    return product.bit_length()


class _XtcBitReader:
    """Bit-exact reader matching GROMACS `receivebits` and `receiveints`."""

    __slots__ = ("_buf", "_len", "_byte_pos", "_lastbits", "_lastbyte")

    def __init__(self, buf: bytes) -> None:
        self._buf = buf
        self._len = len(buf)
        self._byte_pos = 0
        self._lastbits = 0
        self._lastbyte = 0

    def receivebits(self, num_of_bits: int) -> int:
        mask = (1 << num_of_bits) - 1
        lastbits = self._lastbits
        lastbyte = self._lastbyte
        byte_pos = self._byte_pos
        buf = self._buf
        blen = self._len
        num = 0
        while num_of_bits >= 8:
            nxt = buf[byte_pos] if byte_pos < blen else 0
            byte_pos += 1
            lastbyte = ((lastbyte << 8) | nxt) & 0xFFFF
            num |= ((lastbyte >> lastbits) & 0xFF) << (num_of_bits - 8)
            num_of_bits -= 8
        if num_of_bits > 0:
            if lastbits < num_of_bits:
                nxt = buf[byte_pos] if byte_pos < blen else 0
                byte_pos += 1
                lastbits += 8
                lastbyte = ((lastbyte << 8) | nxt) & 0xFFFF
            lastbits -= num_of_bits
            num |= (lastbyte >> lastbits) & ((1 << num_of_bits) - 1)
        num &= mask
        self._byte_pos = byte_pos
        self._lastbits = lastbits
        self._lastbyte = lastbyte & 0xFF
        return num

    def receiveints(self, num_of_bits: int, sizes: Tuple[int, int, int]) -> Tuple[int, int, int]:
        bytes_arr = [0] * 32
        nbytes = 0
        while num_of_bits > 8:
            bytes_arr[nbytes] = self.receivebits(8)
            nbytes += 1
            num_of_bits -= 8
        if num_of_bits > 0:
            bytes_arr[nbytes] = self.receivebits(num_of_bits)
            nbytes += 1
        # Big-integer base conversion matching GROMACS little-word array division
        val = 0
        for i in range(nbytes - 1, -1, -1):
            val = (val << 8) | bytes_arr[i]
        s1, s2 = int(sizes[1]), int(sizes[2])
        val, z = divmod(val, s2)
        x, y = divmod(val, s1)
        return (int(x), int(y), int(z))


def _decode_xtc_3dfcoord(
    payload: bytes,
    lsize: int,
    precision: float,
    minint: Tuple[int, int, int],
    maxint: Tuple[int, int, int],
    smallidx: int,
) -> np.ndarray:
    """Decode GROMACS `3dfcoord` compressed frame coordinates into `(lsize, 3)` float32 nm array."""
    if precision <= 0.0:
        raise ValueError(f"Invalid XTC precision: {precision}")
    sizeint = (
        maxint[0] - minint[0] + 1,
        maxint[1] - minint[1] + 1,
        maxint[2] - minint[2] + 1,
    )
    if any(s <= 0 for s in sizeint):
        raise ValueError(f"Invalid XTC integer bounds: min={minint}, max={maxint}")

    if (sizeint[0] | sizeint[1] | sizeint[2]) > 0xFFFFFF:
        bitsizeint = (_sizeofint(sizeint[0]), _sizeofint(sizeint[1]), _sizeofint(sizeint[2]))
        bitsize = 0
    else:
        bitsizeint = (0, 0, 0)
        bitsize = _sizeofints(sizeint)

    idx = max(_FIRSTIDX, min(_LASTIDX - 1, int(smallidx)))
    smaller = _MAGICINTS[max(_FIRSTIDX, idx - 1)] // 2 if idx > _FIRSTIDX else 0
    smallnum = _MAGICINTS[idx] // 2
    sizesmall = (_MAGICINTS[idx], _MAGICINTS[idx], _MAGICINTS[idx])

    br = _XtcBitReader(payload)
    out_int = np.empty((lsize, 3), dtype=np.int64)
    inv_prec = 1.0 / float(precision)

    i = 0
    run = 0
    prev = [0, 0, 0]
    while i < lsize:
        if bitsize == 0:
            tx = br.receivebits(bitsizeint[0])
            ty = br.receivebits(bitsizeint[1])
            tz = br.receivebits(bitsizeint[2])
        else:
            tx, ty, tz = br.receiveints(bitsize, sizeint)

        thiscoord = [tx + minint[0], ty + minint[1], tz + minint[2]]
        prev[0], prev[1], prev[2] = thiscoord[0], thiscoord[1], thiscoord[2]

        flag = br.receivebits(1)
        is_smaller = 0
        if flag == 1:
            run = br.receivebits(5)
            is_smaller = run % 3
            run -= is_smaller
            is_smaller -= 1

        if run > 0:
            for k in range(0, run, 3):
                sx, sy, sz = br.receiveints(idx, sizesmall)
                cur_x = prev[0] + sx - smallnum
                cur_y = prev[1] + sy - smallnum
                cur_z = prev[2] + sz - smallnum
                if k == 0:
                    # GROMACS water-oxygen interchange: delta yields atom[i] (stays in prev!), anchor is atom[i+1]
                    prev[0], prev[1], prev[2] = cur_x, cur_y, cur_z
                    out_int[i, 0], out_int[i, 1], out_int[i, 2] = cur_x, cur_y, cur_z
                    i += 1
                    if i < lsize:
                        out_int[i, 0], out_int[i, 1], out_int[i, 2] = thiscoord[0], thiscoord[1], thiscoord[2]
                        i += 1
                else:
                    prev[0], prev[1], prev[2] = cur_x, cur_y, cur_z
                    if i < lsize:
                        out_int[i, 0], out_int[i, 1], out_int[i, 2] = cur_x, cur_y, cur_z
                        i += 1
        else:
            out_int[i, 0] = thiscoord[0]
            out_int[i, 1] = thiscoord[1]
            out_int[i, 2] = thiscoord[2]
            i += 1

        if is_smaller != 0:
            idx = max(_FIRSTIDX, min(_LASTIDX - 1, idx + is_smaller))
            if is_smaller < 0:
                smallnum = smaller
                smaller = _MAGICINTS[idx - 1] // 2 if idx > _FIRSTIDX else 0
            else:
                smaller = smallnum
                smallnum = _MAGICINTS[idx] // 2
            sizesmall = (_MAGICINTS[idx], _MAGICINTS[idx], _MAGICINTS[idx])

    return (out_int.astype(np.float32) * np.float32(inv_prec))


def detect_xtc_accelerator() -> str:
    """Detect optional native C/C++ XTC trajectory accelerator (`chemfiles` > `mdtraj` > `pure_python`)."""
    for mod_name in ("chemfiles", "mdtraj"):
        try:
            if importlib.util.find_spec(mod_name) is not None:
                return mod_name
        except (ImportError, ValueError):
            continue
    return "pure_python"


class TrajectoryStreamReader:
    """Sparse-indexed multi-frame reader for `.xtc` and multi-frame `.gro` trajectories."""

    def __init__(
        self,
        traj_path: str | Path,
        template_frame: Optional[GroFrame] = None,
        backend: str = "auto",
    ) -> None:
        self.path = Path(traj_path)
        self.ext = self.path.suffix.lower()
        self.template_frame = template_frame
        self.frames: List[TrajectoryFrameMeta] = []
        if self.ext == ".gro":
            self.active_backend = "gro_text"
        else:
            req = (backend or "auto").strip().lower()
            if req in ("chemfiles", "mdtraj", "pure_python"):
                self.active_backend = req
            else:
                self.active_backend = detect_xtc_accelerator()
        self._index_file()

    def _read_xtc_frame_accelerated(
        self, frame_index: int
    ) -> Optional[Tuple[np.ndarray, Tuple[float, float, float]]]:
        """Try native C-extension (`chemfiles` or `mdtraj`) decoding; return None to fall back to pure Python."""
        if self.active_backend == "chemfiles":
            try:
                import chemfiles  # type: ignore

                with chemfiles.Trajectory(str(self.path)) as traj:
                    cf_frame = traj.read_step(frame_index)
                    coords_nm = np.asarray(cf_frame.positions, dtype=np.float32) * np.float32(0.1)
                    lengths = cf_frame.cell.lengths
                    box_nm = (float(lengths[0]) * 0.1, float(lengths[1]) * 0.1, float(lengths[2]) * 0.1)
                    return coords_nm, box_nm
            except Exception:
                return None
        if self.active_backend == "mdtraj":
            try:
                from mdtraj.formats import XTCTrajectoryFile  # type: ignore

                with XTCTrajectoryFile(str(self.path), "r") as xtc_fh:
                    if frame_index > 0:
                        xtc_fh.seek(frame_index)
                    xyz, _time, _step, box = xtc_fh.read(1)
                    if xyz is None or len(xyz) == 0:
                        return None
                    coords_nm = np.asarray(xyz[0], dtype=np.float32)
                    box_nm = (
                        (float(box[0, 0, 0]), float(box[0, 1, 1]), float(box[0, 2, 2]))
                        if box is not None and len(box) > 0
                        else (0.0, 0.0, 0.0)
                    )
                    return coords_nm, box_nm
            except Exception:
                return None
        return None

    @property
    def frame_count(self) -> int:
        return len(self.frames)

    def _index_file(self) -> None:
        if not self.path.is_file():
            return
        if self.ext == ".xtc":
            self._index_xtc()
        elif self.ext == ".gro":
            self._index_multiframe_gro()

    def _index_xtc(self) -> None:
        file_size = self.path.stat().st_size
        idx = 0
        with self.path.open("rb") as fh:
            while fh.tell() + 56 <= file_size:
                offset = fh.tell()
                hdr = fh.read(56)
                if len(hdr) < 56:
                    break
                magic, natoms, step, time_ps = struct.unpack(">iiif", hdr[:16])
                if magic not in (1995, 2023) or natoms <= 0:
                    break
                box = struct.unpack(">9f", hdr[16:52])
                lsize = struct.unpack(">i", hdr[52:56])[0]
                if lsize <= 9:
                    coord_bytes = 12 * lsize
                    fh.seek(coord_bytes, os.SEEK_CUR)
                else:
                    comp_hdr = fh.read(32)
                    if len(comp_hdr) < 32:
                        break
                    if magic == 2023:
                        cnt_raw = fh.read(8)
                        if len(cnt_raw) < 8:
                            break
                        cnt = struct.unpack(">Q", cnt_raw)[0]
                    else:
                        cnt_raw = fh.read(4)
                        if len(cnt_raw) < 4:
                            break
                        cnt = struct.unpack(">I", cnt_raw)[0]
                    padded = (int(cnt) + 3) & ~3
                    if fh.tell() + padded > file_size:
                        break
                    fh.seek(padded, os.SEEK_CUR)
                end_pos = fh.tell()
                self.frames.append(
                    TrajectoryFrameMeta(
                        index=idx,
                        step=int(step),
                        time_ps=float(time_ps),
                        byte_offset=offset,
                        byte_length=end_pos - offset,
                        natoms=int(natoms),
                        box_nm=(float(box[0]), float(box[4]), float(box[8])),
                    )
                )
                idx += 1

    def _index_multiframe_gro(self) -> None:
        idx = 0
        with self.path.open("rb") as fh:
            while True:
                offset = fh.tell()
                title_b = fh.readline()
                if not title_b:
                    break
                count_b = fh.readline()
                if not count_b:
                    break
                try:
                    natoms = int(count_b.strip())
                except ValueError:
                    break
                if natoms < 0:
                    break
                ok = True
                for _ in range(natoms):
                    if not fh.readline():
                        ok = False
                        break
                box_b = fh.readline()
                if not ok or not box_b:
                    break
                end_pos = fh.tell()
                title_s = title_b.decode("utf-8", errors="replace").strip()
                t_match = re.search(r"t\s*=\s*([+-]?\d+(?:\.\d+)?)", title_s)
                s_match = re.search(r"step\s*=\s*(\d+)", title_s)
                time_ps = float(t_match.group(1)) if t_match else float(idx)
                step = int(s_match.group(1)) if s_match else idx
                bparts = box_b.split()
                box_nm = (
                    (float(bparts[0]), float(bparts[1]), float(bparts[2]))
                    if len(bparts) >= 3
                    else (0.0, 0.0, 0.0)
                )
                self.frames.append(
                    TrajectoryFrameMeta(
                        index=idx,
                        step=step,
                        time_ps=time_ps,
                        byte_offset=offset,
                        byte_length=end_pos - offset,
                        natoms=natoms,
                        box_nm=box_nm,
                    )
                )
                idx += 1

    def read_frame(self, frame_index: int) -> GroFrame:
        if not self.frames:
            raise ValueError(f"No valid trajectory frames indexed in {self.path}")
        clamped = max(0, min(len(self.frames) - 1, int(frame_index)))
        meta = self.frames[clamped]

        if self.ext == ".gro":
            with self.path.open("rb") as fh:
                fh.seek(meta.byte_offset)
                chunk = fh.read(meta.byte_length).decode("utf-8", errors="replace")
            return _parse_gro_text_chunk(chunk, source_path=str(self.path))

        # Binary .xtc frame decode (optional C accelerator -> bit-exact pure-Python fallback)
        accel = self._read_xtc_frame_accelerated(clamped)
        if accel is not None:
            coords, box_nm = accel
            natoms = int(coords.shape[0])
            step = meta.step
            time_ps = meta.time_ps
        else:
            with self.path.open("rb") as fh:
                fh.seek(meta.byte_offset)
                hdr = fh.read(56)
                magic, natoms, step, time_ps = struct.unpack(">iiif", hdr[:16])
                box = struct.unpack(">9f", hdr[16:52])
                lsize = struct.unpack(">i", hdr[52:56])[0]
                if lsize <= 9:
                    raw_floats = struct.unpack(f">{3 * lsize}f", fh.read(12 * lsize))
                    coords = np.asarray(raw_floats, dtype=np.float32).reshape((lsize, 3))
                else:
                    comp_hdr = fh.read(32)
                    precision = struct.unpack(">f", comp_hdr[:4])[0]
                    minint = struct.unpack(">3i", comp_hdr[4:16])
                    maxint = struct.unpack(">3i", comp_hdr[16:28])
                    smallidx = struct.unpack(">i", comp_hdr[28:32])[0]
                    cnt = struct.unpack(">Q", fh.read(8))[0] if magic == 2023 else struct.unpack(">I", fh.read(4))[0]
                    payload = fh.read(int(cnt))
                    coords = _decode_xtc_3dfcoord(payload, lsize, precision, minint, maxint, smallidx)
            box_nm = (float(box[0]), float(box[4]), float(box[8]))

        tpl_atoms = self.template_frame.atoms if (self.template_frame and len(self.template_frame.atoms) == natoms) else None
        atoms: List[GroAtom] = []
        for idx_a in range(natoms):
            x_nm, y_nm, z_nm = float(coords[idx_a, 0]), float(coords[idx_a, 1]), float(coords[idx_a, 2])
            if tpl_atoms is not None:
                ta = tpl_atoms[idx_a]
                atoms.append(
                    GroAtom(
                        serial_1based=idx_a + 1,
                        res_id=ta.res_id,
                        res_name=ta.res_name,
                        atom_name=ta.atom_name,
                        element=ta.element,
                        x_nm=x_nm,
                        y_nm=y_nm,
                        z_nm=z_nm,
                    )
                )
            else:
                atoms.append(
                    GroAtom(
                        serial_1based=idx_a + 1,
                        res_id=1,
                        res_name="MOL",
                        atom_name="C",
                        element="C",
                        x_nm=x_nm,
                        y_nm=y_nm,
                        z_nm=z_nm,
                    )
                )
        return GroFrame(
            title=f"{self.path.name} frame={clamped} step={step} t={time_ps:.3f} ps",
            atoms=atoms,
            box_nm=box_nm,
            source_path=str(self.path),
        )


def _parse_gro_text_chunk(chunk: str, source_path: str = "") -> GroFrame:
    raw_lines = chunk.splitlines()
    title = raw_lines[0].strip()
    declared = int(raw_lines[1].strip())
    atoms: List[GroAtom] = []
    for idx in range(declared):
        line = raw_lines[2 + idx]
        res_id_raw = line[0:5].strip()
        res_id = int(res_id_raw) if res_id_raw.lstrip("-").isdigit() else (idx + 1)
        res_name = line[5:10].strip() or "MOL"
        atom_name = line[10:15].strip() or "C"
        cparts = line[20:].split()
        x_nm, y_nm, z_nm = float(cparts[0]), float(cparts[1]), float(cparts[2])
        atoms.append(
            GroAtom(
                serial_1based=idx + 1,
                res_id=res_id,
                res_name=res_name,
                atom_name=atom_name,
                element=infer_element_from_atom_name(atom_name, res_name),
                x_nm=x_nm,
                y_nm=y_nm,
                z_nm=z_nm,
            )
        )
    bparts = raw_lines[2 + declared].split()
    box_nm = (float(bparts[0]), float(bparts[1]), float(bparts[2])) if len(bparts) >= 3 else (0.0, 0.0, 0.0)
    return GroFrame(title=title, atoms=atoms, box_nm=box_nm, source_path=source_path)


def parse_topology_bonds(top_path: str | Path, total_atoms: int) -> List[Tuple[int, int]]:
    """Expand `[ bonds ]` across `system.top` and included local `.itp` files into 0-based atom pairs."""
    tp = Path(top_path)
    if not tp.is_file() or total_atoms <= 0:
        return []
    work_dir = tp.parent
    inc_re = re.compile(r'^\s*#include\s+["<]([^">]+)[">]')

    def _flatten_lines(fp: Path, visited: set) -> List[str]:
        if fp in visited or not fp.is_file():
            return []
        visited.add(fp)
        out: List[str] = []
        for line in fp.read_text(encoding="utf-8", errors="replace").splitlines():
            m = inc_re.match(line)
            if m:
                inc = m.group(1).strip()
                if ".ff/" not in inc.replace("\\", "/"):
                    try:
                        sub = resolve_within_dir(work_dir, inc)
                        out.extend(_flatten_lines(sub, visited))
                        continue
                    except ValueError:
                        pass
            out.append(line)
        return out

    lines = _flatten_lines(tp, set())
    mol_atom_counts: Dict[str, int] = {}
    mol_bonds: Dict[str, List[Tuple[int, int]]] = {}
    molecules_order: List[Tuple[str, int]] = []

    section = ""
    cur_mol: Optional[str] = None
    for raw in lines:
        clean = raw.split(";", 1)[0].strip()
        if not clean or clean.startswith("#"):
            continue
        if clean.startswith("[") and clean.endswith("]"):
            section = clean[1:-1].strip().lower()
            continue
        parts = clean.split()
        if section == "moleculetype" and len(parts) >= 1:
            cur_mol = parts[0]
            mol_atom_counts.setdefault(cur_mol, 0)
            mol_bonds.setdefault(cur_mol, [])
        elif section == "atoms" and cur_mol and len(parts) >= 5 and parts[0].isdigit():
            mol_atom_counts[cur_mol] = max(mol_atom_counts[cur_mol], int(parts[0]))
        elif section == "bonds" and cur_mol and len(parts) >= 2 and parts[0].isdigit() and parts[1].isdigit():
            mol_bonds[cur_mol].append((int(parts[0]) - 1, int(parts[1]) - 1))
        elif section == "molecules" and len(parts) >= 2 and parts[1].lstrip("-").isdigit():
            cnt = int(parts[1])
            if cnt > 0:
                molecules_order.append((parts[0], cnt))

    global_bonds: List[Tuple[int, int]] = []
    offset = 0
    for mol_name, count in molecules_order:
        nat = mol_atom_counts.get(mol_name, 0)
        b_list = mol_bonds.get(mol_name, [])
        if nat <= 0:
            break
        for _ in range(count):
            if offset + nat > total_atoms:
                return global_bonds
            for ai, aj in b_list:
                if 0 <= ai < nat and 0 <= aj < nat:
                    global_bonds.append((offset + ai, offset + aj))
            offset += nat
    return global_bonds


def infer_covalent_bonds_fast(atoms: Sequence[GroAtom], max_atoms: int = 12_000) -> List[Tuple[int, int]]:
    """O(N) 3D spatial hash cell-list covalent bond detector for `.gro` structures lacking `.top`."""
    n = len(atoms)
    if n < 2 or n > max_atoms:
        return []
    cell_size = 0.24
    inv_cell = 1.0 / cell_size
    grid: Dict[Tuple[int, int, int], List[int]] = {}
    radii = [
        _COVALENT_RADII_NM.get(a.element, 0.085)
        for a in atoms
    ]
    for idx, a in enumerate(atoms):
        key = (int(a.x_nm * inv_cell), int(a.y_nm * inv_cell), int(a.z_nm * inv_cell))
        grid.setdefault(key, []).append(idx)

    bonds: List[Tuple[int, int]] = []
    for (cx, cy, cz), cell_indices in grid.items():
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    nbr_indices = grid.get((cx + dx, cy + dy, cz + dz))
                    if not nbr_indices:
                        continue
                    for i in cell_indices:
                        ai = atoms[i]
                        ri = radii[i]
                        for j in nbr_indices:
                            if j <= i:
                                continue
                            aj = atoms[j]
                            # Restrict to intra-residue or adjacent polymer residue to avoid inter-solvent false bonds
                            if ai.res_id != aj.res_id and abs(ai.res_id - aj.res_id) > 1:
                                continue
                            ddx = ai.x_nm - aj.x_nm
                            ddy = ai.y_nm - aj.y_nm
                            ddz = ai.z_nm - aj.z_nm
                            d2 = ddx * ddx + ddy * ddy + ddz * ddz
                            rcut = (ri + radii[j]) * 1.24
                            if 0.0016 <= d2 <= rcut * rcut:
                                bonds.append((i, j))
    return bonds
