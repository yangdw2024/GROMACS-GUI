# -*- coding: utf-8 -*-
"""External & embedded real-time 3D viewport plugin subsystem (`molnova.scene.v1` + WebSocket IPC)."""

from plugins.viewport.ipc_bridge import ViewportIpcBridge
from plugins.viewport.molnova_plugin import (
    MolNovaSidecarPlugin,
    discover_molnova_executable,
    validate_molnova_executable_path,
)
from plugins.viewport.protocol import (
    SCENE_SCHEMA_V1,
    GroAtom,
    GroFrame,
    SaSlicePreview,
    ViewportSceneState,
    build_molnova_scene_v1,
    compute_delete_count_from_z_cut,
    compute_sa_deletion_preview,
    export_molnova_scene_bundle,
    parse_gro_frame,
    parse_ndx_atom_map,
    write_tagged_preview_gro,
)
from plugins.viewport.viewport_dock import (
    LiveTrajectoryWatcher,
    NativeQt3DCanvas,
    ViewportDockPanel,
)

__all__ = [
    "GroAtom",
    "GroFrame",
    "LiveTrajectoryWatcher",
    "MolNovaSidecarPlugin",
    "NativeQt3DCanvas",
    "SCENE_SCHEMA_V1",
    "SaSlicePreview",
    "ViewportDockPanel",
    "ViewportIpcBridge",
    "ViewportSceneState",
    "build_molnova_scene_v1",
    "compute_delete_count_from_z_cut",
    "compute_sa_deletion_preview",
    "discover_molnova_executable",
    "export_molnova_scene_bundle",
    "parse_gro_frame",
    "parse_ndx_atom_map",
    "validate_molnova_executable_path",
    "write_tagged_preview_gro",
]
