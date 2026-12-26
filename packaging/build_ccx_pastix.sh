#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
#
# Builds CalculiX with the PaStiX solver (multithreaded) for Linux, macOS and Windows
# (in the UCRT64 shell of MSYS2):
#
#     packaging/build_ccx_pastix.sh WORKDIR
#
# leaves WORKDIR/ccx-pastix/ccx-pastix (ccx-pastix.exe on Windows, with the DLLs it
# needs next to it), and the libraries in WORKDIR/deps (keep that
# folder between builds: nothing is rebuilt when it is complete). Everything is
# free software that may be shipped with ccx (GPL-2.0-or-later): PaStiX 6.4
# (LGPL-3.0), Scotch (CeCILL-C), hwloc (BSD), OpenBLAS (BSD), ARPACK-ng (BSD).
#
# Two things matter for speed and memory (measured on 2026-12-03, see help topic 05):
# - tools/patches/calculix-pastix-reuse.patch: the PaStiX bridge of CalculiX made a
#   new PaStiX instance on every call and kept the old one (~300 MB a call, until the
#   computer ran out of memory);
# - OpenBLAS without threads of its own (USE_THREAD=0): PaStiX runs its own threads,
#   and a threaded BLAS inside them oversubscribes the cores (up to 80 times slower).
# OpenBLAS is installed as libopenblas_ilp64seq so it never clashes with the
# libopenblas of the SPOOLES ccx bundled next to it.
set -euo pipefail

WORK=$(mkdir -p "$1" && cd "$1" && pwd)
ROOT=$(cd "$(dirname "$0")/.." && pwd)
PREFIX="$WORK/deps"
OPENBLAS_VERSION=v0.3.28
ARPACK_VERSION=3.9.1
SCOTCH_VERSION=v7.0.11
PASTIX_VERSION=v6.4.0
PASTIX_SHA256=891d426188eed56c1075fb34d2d80132593a1536ffc05cf333567f68a4811e55
CALCULIX_REF=${CALCULIX_REF:-57a4e718102da4af484911f9c3cd753849d454ab}
JOBS=$(getconf _NPROCESSORS_ONLN 2>/dev/null || sysctl -n hw.ncpu)
NOFORTIFY="-U_FORTIFY_SOURCE -D_FORTIFY_SOURCE=0"  # Scotch aborts in vgraphSeparateGg
case "$(uname)" in
  Darwin)  # Apple clang has no OpenMP: the GCC of Homebrew for everything
    SO=dylib
    GCC=$(ls "$(brew --prefix)"/bin/gcc-[0-9]* | sort -V | tail -1)
    export CC=$GCC CXX=${GCC/gcc-/g++-} FC=${GCC/gcc-/gfortran-}
    # CalculiX passes ARCH=Darwin, which CalculiX.h does not know; gfortran names
    # the Fortran routines as on Linux
    CCX_CFLAGS="-UARCH -DARCH=Linux"
    # 0.3.28 does not know the Apple M4 of the build machines (its cache sizes) and
    # ccx-pastix crashed in strsm_iltucopy_NEOVERSEN1; 0.3.30 knows it
    OPENBLAS_VERSION=v0.3.30
    ;;
  MINGW*|MSYS*)  # the import library of a DLL is what gets linked
    SO=dll.a
    EXE=.exe
    CCX_CFLAGS="-UARCH -DARCH=Linux"  # CalculiX passes ARCH=Windows otherwise
    export PATH="$PREFIX/bin:$PATH"
    ;;
  *) SO=so ;;
esac
EXE=${EXE:-}
# a link name; a copy on Windows, where MSYS2 links are not real ones
alias_lib() { if [ -n "$EXE" ]; then cp -f "$(dirname "$2")/$1" "$2"; else ln -sf "$1" "$2"; fi; }
CC=${CC:-gcc} CXX=${CXX:-g++} FC=${FC:-gfortran}
COMPILERS=(-DCMAKE_C_COMPILER="$CC" -DCMAKE_CXX_COMPILER="$CXX" -DCMAKE_Fortran_COMPILER="$FC")
BLAS="$PREFIX/lib/libopenblas_ilp64seq.$SO"
export PKG_CONFIG_PATH="$PREFIX/lib/pkgconfig:${PKG_CONFIG_PATH:-}"
cd "$WORK"

if [ ! -f "$BLAS" ] || [ ! -f "$PREFIX/openblas-$OPENBLAS_VERSION" ]; then
  echo "== OpenBLAS $OPENBLAS_VERSION, 64-bit integers, no threads of its own"
  rm -rf openblas && git clone -q --depth 1 -b $OPENBLAS_VERSION \
    https://github.com/OpenMathLib/OpenBLAS.git openblas
  # a fixed oldest target (the kernels of every newer CPU still come with DYNAMIC_ARCH):
  # without it the common code follows the CPU of the build machine, and on some CI
  # machines the detection left config.h incomplete (GEMM_MULTITHREAD_THRESHOLD)
  case "$(uname -m)" in
    x86_64) OBTARGET=PRESCOTT ;;
    *) OBTARGET=ARMV8 ;;
  esac
  OBFLAGS=(CC="$CC" FC="$FC" INTERFACE64=1 USE_THREAD=0 USE_LOCKING=1 DYNAMIC_ARCH=1
           TARGET=$OBTARGET LIBNAMESUFFIX=ilp64seq)
  make -C openblas -j"$JOBS" "${OBFLAGS[@]}" > openblas.log 2>&1 \
    || { tail -50 openblas.log; cat openblas/config.h openblas/Makefile.conf; exit 1; }
  make -C openblas PREFIX="$PREFIX" "${OBFLAGS[@]}" install > /dev/null
  ls -l "$PREFIX/lib"
  # the name the installer gave the shared library varies between versions
  if [ ! -f "$BLAS" ]; then
    built=$(ls "$PREFIX"/lib/libopenblas*ilp64seq*."$SO"* 2>/dev/null \
      | { if [ "$SO" = dll.a ]; then cat; else grep -v '\.a$'; fi; } | head -1)
    [ -n "$built" ] || { echo "no shared OpenBLAS was installed"; exit 1; }
    alias_lib "$(basename "$built")" "$BLAS"
  fi
  touch "$PREFIX/openblas-$OPENBLAS_VERSION"
fi
# the BLAS finders of PaStiX look for "openblas": a link name for them only (what gets
# linked keeps the soname libopenblas_ilp64seq)
alias_lib "libopenblas_ilp64seq.$SO" "$PREFIX/lib/libopenblas.$SO"

if ! ls "$PREFIX"/lib*/libarpack* > /dev/null 2>&1; then
  echo "== ARPACK-ng $ARPACK_VERSION"
  rm -rf arpack-ng arpack-build && git clone -q --depth 1 -b $ARPACK_VERSION \
    https://github.com/opencollab/arpack-ng.git
  cmake -S arpack-ng -B arpack-build -G Ninja -DCMAKE_BUILD_TYPE=Release "${COMPILERS[@]}" \
    -DCMAKE_INSTALL_PREFIX="$PREFIX" -DCMAKE_INSTALL_LIBDIR=lib -DINTERFACE64=ON \
    -DBUILD_SHARED_LIBS=OFF -DMPI=OFF -DICB=OFF -DEXAMPLES=OFF -DTESTS=OFF \
    -DBLAS_LIBRARIES="$BLAS" -DLAPACK_LIBRARIES="$BLAS"
  cmake --build arpack-build
  cmake --install arpack-build
fi

if [ ! -f "$PREFIX/include/scotch.h" ]; then
  echo "== Scotch $SCOTCH_VERSION"
  rm -rf scotch scotch-build && git clone -q --depth 1 -b $SCOTCH_VERSION \
    https://github.com/live-clones/scotch.git
  cmake -S scotch -B scotch-build -G Ninja -DCMAKE_BUILD_TYPE=Release "${COMPILERS[@]}" \
    -DCMAKE_INSTALL_PREFIX="$PREFIX" -DCMAKE_INSTALL_LIBDIR=lib -DINTSIZE=64 \
    -DBUILD_PTSCOTCH=OFF -DBUILD_LIBESMUMPS=OFF -DBUILD_LIBSCOTCHMETIS=OFF \
    -DENABLE_TESTS=OFF -DBUILD_SHARED_LIBS=OFF -DCMAKE_POSITION_INDEPENDENT_CODE=ON \
    -DCMAKE_C_FLAGS="$NOFORTIFY"
  cmake --build scotch-build
  cmake --install scotch-build
fi

if [ ! -f "$PREFIX/include/pastix.h" ] || [ ! -f "$PREFIX/pastix-$PASTIX_VERSION-ilp64" ]; then
  echo "== PaStiX $PASTIX_VERSION"
  # the release archive of Inria (it brings the submodules): since 2026-12-26 its GitLab
  # answers git on the build machines with the page of a bot filter
  rm -rf pastix pastix-build && mkdir pastix
  curl -fsSL --retry 5 --retry-delay 10 -o pastix.tar.gz \
    "https://files.inria.fr/pastix/releases/v6/pastix-${PASTIX_VERSION#v}.tar.gz"
  sum=$( (sha256sum pastix.tar.gz 2>/dev/null || shasum -a 256 pastix.tar.gz) | cut -d' ' -f1)
  [ "$sum" = "$PASTIX_SHA256" ] || { echo "pastix.tar.gz: unexpected SHA-256 $sum"; exit 1; }
  tar -xzf pastix.tar.gz -C pastix --strip-components=1
  # PaStiX carries reference cblas.h and lapacke.h with 32-bit integers, but the
  # OpenBLAS here takes 64-bit ones (what ccx needs): the headers of that OpenBLAS
  # instead. With the wrong ones cblas_strsm read lda from the wrong place on Apple
  # (arguments on the stack are packed there) and crashed.
  inc="$PREFIX/include"
  if [ -n "$EXE" ]; then inc=$(cygpath -m "$inc"); fi  # D:/... for the compiler
  for h in cblas lapacke; do
    for f in pastix/include/$h.h pastix/spm/include/$h.h; do
      if [ -f "$f" ]; then printf '#include "%s/%s.h"\n' "$inc" "$h" > "$f"; fi
    done
  done
  # the seed of xLARNV is an array of LAPACK integers
  perl -pi -e 's/\bint(\s+)SEED\[4\]/lapack_int$1SEED[4]/' pastix/kernels/*.c
  # the examples pass int pivots to LAPACKE (an error for GCC 14 and later); not needed
  perl -pi -e 's/^add_subdirectory\(example\)/# $&/' pastix/CMakeLists.txt
  cmake -S pastix -B pastix-build -G Ninja -DCMAKE_BUILD_TYPE=Release "${COMPILERS[@]}" \
    -DCMAKE_INSTALL_PREFIX="$PREFIX" -DCMAKE_INSTALL_LIBDIR=lib -DCMAKE_PREFIX_PATH="$PREFIX" \
    -DCMAKE_C_FLAGS="$NOFORTIFY -DLAPACK_ILP64" -DBUILD_SHARED_LIBS=OFF -DPASTIX_INT64=ON \
    -DPASTIX_ORDERING_SCOTCH=ON -DPASTIX_ORDERING_METIS=OFF -DPASTIX_WITH_MPI=OFF \
    -DPASTIX_WITH_CUDA=OFF -DPASTIX_WITH_STARPU=OFF -DPASTIX_WITH_PARSEC=OFF \
    -DPASTIX_WITH_FORTRAN=ON -DBUILD_TESTING=OFF -DBLA_VENDOR=OpenBLAS \
    -DBLAS_LIBRARIES="$BLAS" -DLAPACK_LIBRARIES="$BLAS" \
    -DLAPACKE_DIR="$PREFIX" -DCBLAS_DIR="$PREFIX" -DSCOTCH_DIR="$PREFIX/lib/cmake/scotch" \
    || { grep -B5 -A40 "cblas_dscal" pastix-build/CMakeFiles/CMakeConfigureLog.yaml | tail -120; exit 1; }
  cmake --build pastix-build
  if [ -n "$EXE" ]; then
    # the precision generator of PaStiX writes Windows paths with backslashes, which
    # its install scripts then read as escapes ("include\spm\d_spm.h")
    find pastix-build -name cmake_install.cmake -exec \
      perl -pi -e 's{\\(?=[A-Za-z_])}{/}g if /pastix-build/' {} +
  fi
  cmake --install pastix-build
  touch "$PREFIX/pastix-$PASTIX_VERSION-ilp64"
fi

echo "== CalculiX $CALCULIX_REF with PaStiX"
[ -d calculix ] || git clone -q https://github.com/Dhondtguido/CalculiX.git calculix
git -C calculix checkout -q -f "$CALCULIX_REF"
git -C calculix apply "$ROOT/tools/patches/calculix-pastix-reuse.patch"
rm -rf ccx-build
CCX_EXTRA=()
if [ -n "$EXE" ]; then
  # FindOpenMP of CMake does not detect the OpenMP of MSYS2's GCC by itself
  gomp=$(cygpath -m "$("$CC" -print-file-name=libgomp.dll.a)")
  for lang in C CXX Fortran; do
    CCX_EXTRA+=(-DOpenMP_${lang}_FLAGS=-fopenmp -DOpenMP_${lang}_LIB_NAMES=gomp)
  done
  CCX_EXTRA+=(-DOpenMP_gomp_LIBRARY="$gomp")
fi
cmake -S calculix -B ccx-build --preset gnu-ilp64 -G Ninja "${COMPILERS[@]}" ${CCX_EXTRA[@]+"${CCX_EXTRA[@]}"} \
  -DCMAKE_C_FLAGS="$NOFORTIFY ${CCX_CFLAGS:-}" -DSPOOLES=OFF -DPASTIX=ON -DCMAKE_PREFIX_PATH="$PREFIX" \
  -DPASTIX_DIR="$PREFIX/lib/cmake/pastix" -DSCOTCH_DIR="$PREFIX/lib/cmake/scotch" \
  -Darpackng_DIR="$PREFIX/lib/cmake/arpackng" -DBLA_VENDOR=OpenBLAS \
  -DBLAS_LIBRARIES="$BLAS" -DLAPACK_LIBRARIES="$BLAS" -DCMAKE_BUILD_RPATH="$PREFIX/lib" \
  || { grep -i -B2 -A25 "openmp" ccx-build/CMakeFiles/CMakeConfigureLog.yaml | tail -80; exit 1; }
cmake --build ccx-build
git -C calculix checkout -q -- .
rm -rf ccx-pastix && mkdir -p ccx-pastix
cp "ccx-build/CalculiX$EXE" "ccx-pastix/ccx-pastix$EXE"
if [ -n "$EXE" ]; then
  # Windows looks for DLLs next to the program first: everything but the system ones
  ldd "ccx-pastix/ccx-pastix$EXE" | awk '{print $3}' | grep -v -i -E '^/c/windows|^$|\?' \
    | while read -r dll; do cp "$dll" ccx-pastix/; done
  ls -l ccx-pastix
fi

echo "== One-element check"
mkdir -p check && cd check
printf '*NODE\n1,0,0,0\n2,1,0,0\n3,1,1,0\n4,0,1,0\n5,0,0,1\n6,1,0,1\n7,1,1,1\n8,0,1,1\n*ELEMENT,TYPE=C3D8,ELSET=E\n1,1,2,3,4,5,6,7,8\n*MATERIAL,NAME=S\n*ELASTIC\n2.1e5,0.3\n*SOLID SECTION,ELSET=E,MATERIAL=S\n*NSET,NSET=TOP\n5,6,7,8\n*BOUNDARY\n1,1,3\n2,2,3\n3,3\n4,1\n4,3\n*STEP\n*STATIC,SOLVER=PASTIX\n*CLOAD\n5,3,10.\n6,3,10.\n7,3,10.\n8,3,10.\n*NODE PRINT,NSET=TOP\nU\n*END STEP\n' > t.inp
if ! OMP_NUM_THREADS=2 "$WORK/ccx-pastix/ccx-pastix$EXE" -i t > t.log 2>&1; then
  tail -30 t.log
  # where it stopped (the output of a crashed program is cut short by its buffer)
  if command -v lldb > /dev/null; then
    OMP_NUM_THREADS=2 lldb --batch -o run -o "thread backtrace all" -k "thread backtrace all" \
      -k quit -- "$WORK/ccx-pastix/ccx-pastix$EXE" -i t 2>&1 | tail -150
  elif command -v gdb > /dev/null; then
    OMP_NUM_THREADS=2 gdb -batch -ex run -ex "thread apply all bt" \
      --args "$WORK/ccx-pastix/ccx-pastix$EXE" -i t 2>&1 | tail -150
  fi
  exit 1
fi
grep -q "1.904762E-04" t.dat || { cat t.dat; exit 1; }
echo "ccx-pastix: $WORK/ccx-pastix/ccx-pastix$EXE"
