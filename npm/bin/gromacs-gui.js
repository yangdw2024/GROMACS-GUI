#!/usr/bin/env node
"use strict";

const { spawnSync } = require("node:child_process");
const pkg = require("../package.json");

const args = process.argv.slice(2);
if (args.includes("--version") || args.includes("-V")) {
  console.log(`@yangdw2024/gromacs-gui v${pkg.version}`);
  process.exit(0);
}
if (args.includes("--help") || args.includes("-h")) {
  console.log(
    [
      `GROMACS-GUI Launcher (@yangdw2024/gromacs-gui v${pkg.version})`,
      "",
      "Usage:",
      "  gromacs-gui [--smoke-test | --version | --help]",
      "",
      "Requires Python >= 3.11 with `gromacs-gui` installed:",
      "  pip install git+https://github.com/yangdw2024/GROMACS-GUI.git",
      "Portable Windows builds:",
      "  https://github.com/yangdw2024/GROMACS-GUI/releases",
    ].join("\n")
  );
  process.exit(0);
}

const candidates = process.platform === "win32" ? ["python", "py"] : ["python3", "python"];
for (const cmd of candidates) {
  const probe = spawnSync(cmd, ["-m", "gromacs_gui.cli", ...args], { stdio: "inherit" });
  if (probe.error && probe.error.code === "ENOENT") {
    continue;
  }
  if (probe.status === 0) {
    process.exit(0);
  }
  if (probe.status !== null) {
    console.error(
      "\n[gromacs-gui] If Python package `gromacs-gui` is not installed, run:\n" +
        "  pip install git+https://github.com/yangdw2024/GROMACS-GUI.git\n" +
        "Or download the Windows portable ZIP from:\n" +
        "  https://github.com/yangdw2024/GROMACS-GUI/releases"
    );
    process.exit(probe.status);
  }
}

console.error("[gromacs-gui] Python 3.11+ was not found on PATH.");
process.exit(1);
