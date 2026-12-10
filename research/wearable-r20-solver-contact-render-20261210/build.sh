#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p include/tight_inclusion
sed -e 's/@PROJECT_NAME@/TightInclusion/g' -e 's/@PROJECT_VERSION@/1.0.4/g' \
    -e 's/@PROJECT_VERSION_MAJOR@/1/g' -e 's/@PROJECT_VERSION_MINOR@/0/g' \
    -e 's/@PROJECT_VERSION_PATCH@/4/g' \
    -e 's/^#cmakedefine TIGHT_INCLUSION_WITH_DOUBLE_PRECISION$/#define TIGHT_INCLUSION_WITH_DOUBLE_PRECISION/' \
    -e 's/^#cmakedefine \(.*\)$/\/\* #undef \1 \*\//' \
    upstream/src/tight_inclusion/config.hpp.in > include/tight_inclusion/config.hpp
g++ -std=c++17 -O2 -ffp-contract=off -fno-fast-math -pthread -DNOMINMAX -DFMT_HEADER_ONLY \
    -Iinclude -Iupstream/src -isystem deps/eigen/usr/include/eigen3 -isystem deps/spdlog/include \
    probe.cpp upstream/src/tight_inclusion/{avx,ccd,interval,interval_root_finder,logger}.cpp -o probe
