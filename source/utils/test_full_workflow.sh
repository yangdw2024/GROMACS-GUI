#!/bin/bash
# WSL GROMACS 完整工作流程测试脚本（零硬编码路径，自动通过环境变量或 PATH 探测）
set -e

TEST_DIR="${GMX_WSL_TEST_DIR:-$(mktemp -d -t gmx_wsl_smoke_XXXXXX)}"
mkdir -p "$TEST_DIR"
cd "$TEST_DIR"

export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin:$PATH
GROMACS_ROOT="${GMX_ROOT_DIR:-/usr/local/gromacs}"
if [ -d "$GROMACS_ROOT/bin" ]; then
    export PATH="$GROMACS_ROOT/bin:$PATH"
    export LD_LIBRARY_PATH="$GROMACS_ROOT/lib:${LD_LIBRARY_PATH:-}"
    export GMXDATA="$GROMACS_ROOT/share/gromacs"
fi

if [ -f "$GROMACS_ROOT/bin/GMXRC" ]; then
    source "$GROMACS_ROOT/bin/GMXRC"
fi

echo "=========================================="
echo "  GROMACS WSL 完整功能测试"
echo "=========================================="
echo "测试目录: $TEST_DIR"
echo "GROMACS版本: $(gmx --version | grep 'GROMACS version:' | head -1)"

echo "[Step 1/3] 创建水盒子系统..."
gmx solvate -cs spc216.gro -o water_box.gro -box 3 3 3 -maxsol 200 <<EOF

EOF
echo "[Step 1/3] 完成"

echo "[Step 2/3] 生成拓扑文件..."
WATER_COUNT=$(grep -c '^SOL' water_box.gro || true)
if [ "${WATER_COUNT:-0}" -eq 0 ]; then
    WATER_COUNT=200
else
    WATER_COUNT=$((WATER_COUNT / 3))
fi

cat > water.top <<EOF
#include "amber99sb-ildn.ff/forcefield.itp"
#include "amber99sb-ildn.ff/tip3p.itp"

[ system ]
Pure Water in a Box

[ molecules ]
SOL     $WATER_COUNT
EOF
echo "[Step 2/3] 完成"

echo "[Step 3/3] 运行能量最小化..."
cat > em.mdp <<EOF
title       = Water box energy minimization
integrator  = steep
nsteps      = 500
dt          = 0.002

cutoff-scheme = Verlet
vdwtype     = Cut-off
rvdw        = 1.0
coulombtype = PME
rcoulomb    = 1.0
pbc         = xyz
EOF

gmx grompp -f em.mdp -c water_box.gro -p water.top -o em.tpr -maxwarn 0
gmx mdrun -deffnm em -nt 4
echo "[Step 3/3] 完成"
echo "测试全部通过！"
ls -lh "$TEST_DIR" | grep -E 'water_box.gro|water.top|em.tpr|em.log|em.gro|em.edr'
