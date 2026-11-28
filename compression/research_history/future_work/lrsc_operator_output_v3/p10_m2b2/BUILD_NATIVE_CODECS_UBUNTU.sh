#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SRC="$ROOT/native_sources"
BUILD="$ROOT/native_build"
PREFIX="$ROOT/native_codecs"
RECORD="$ROOT/P10_M2B2_NATIVE_BUILD.json"
exec > >(tee -a "$ROOT/P10_M2B2_NATIVE_BUILD_CONSOLE.txt") 2>&1

for f in "$RECORD"; do
  if [[ -e "$f" ]]; then
    echo "Refusing to overwrite $f" >&2
    exit 2
  fi
done
mkdir -p "$SRC" "$BUILD" "$PREFIX/bin" "$PREFIX/lib"

clone_tag() {
  local repo="$1" tag="$2" prefix="$3" name="$4"
  local dest="$SRC/$name"
  if [[ -d "$dest/.git" ]]; then
    local existing
    existing="$(git -C "$dest" rev-parse HEAD)"
    [[ "$existing" == "$prefix"* ]] || { echo "$name existing checkout has unexpected commit $existing" >&2; exit 3; }
    [[ -z "$(git -C "$dest" status --porcelain)" ]] || { echo "$name source checkout has local edits" >&2; exit 3; }
    printf '%s %s\n' "$name" "$existing"
    return
  elif [[ -e "$dest" ]]; then
    echo "Refusing to reuse a non-Git source path: $dest" >&2
    exit 2
  fi
  git clone --filter=blob:none --depth 1 --branch "$tag" "$repo" "$dest"
  local commit
  commit="$(git -C "$dest" rev-parse HEAD)"
  [[ "$commit" == "$prefix"* ]] || { echo "$name tag resolved to unexpected commit $commit" >&2; exit 3; }
  printf '%s %s\n' "$name" "$commit"
}

zfp_commit="$(clone_tag https://github.com/LLNL/zfp.git 1.0.1 f40868a zfp | tail -n1 | awk '{print $2}')"
sz3_commit="$(clone_tag https://github.com/szcompressor/SZ3.git v3.3.2 0ebe6fa sz3 | tail -n1 | awk '{print $2}')"
fpzip_commit="$(clone_tag https://github.com/LLNL/fpzip.git 1.3.0 4a539c0 fpzip | tail -n1 | awk '{print $2}')"

export CFLAGS='-O3 -DNDEBUG'
export CXXFLAGS='-O3 -DNDEBUG'
export OMP_NUM_THREADS=1
export OPENBLAS_NUM_THREADS=1
export MKL_NUM_THREADS=1
export CMAKE_BUILD_PARALLEL_LEVEL=1

cmake -S "$SRC/zfp" -B "$BUILD/zfp" \
  -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_EXPORT_COMPILE_COMMANDS=ON \
  -DZFP_WITH_OPENMP=OFF \
  -DCMAKE_POLICY_VERSION_MINIMUM=3.5 \
  -DCMAKE_C_FLAGS_RELEASE='-O3 -DNDEBUG' \
  -DCMAKE_CXX_FLAGS_RELEASE='-O3 -DNDEBUG' \
  -DCMAKE_INSTALL_PREFIX="$PREFIX/zfp" \
  -DBUILD_TESTING=ON
cmake --build "$BUILD/zfp" --parallel 1
ctest --test-dir "$BUILD/zfp" --output-on-failure
cmake --install "$BUILD/zfp"

cmake -S "$SRC/fpzip" -B "$BUILD/fpzip" \
  -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_EXPORT_COMPILE_COMMANDS=ON \
  -DCMAKE_POLICY_VERSION_MINIMUM=3.5 \
  -DCMAKE_C_FLAGS_RELEASE='-O3 -DNDEBUG' \
  -DCMAKE_CXX_FLAGS_RELEASE='-O3 -DNDEBUG' \
  -DCMAKE_INSTALL_PREFIX="$PREFIX/fpzip" \
  -DBUILD_UTILITIES=ON \
  -DFPZIP_FP=FPZIP_FP_SAFE
cmake --build "$BUILD/fpzip" --parallel 1
ctest --test-dir "$BUILD/fpzip" --output-on-failure
cmake --install "$BUILD/fpzip"

cmake -S "$SRC/sz3" -B "$BUILD/sz3" \
  -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_EXPORT_COMPILE_COMMANDS=ON \
  -DCMAKE_C_FLAGS_RELEASE='-O3 -DNDEBUG' \
  -DCMAKE_CXX_FLAGS_RELEASE='-O3 -DNDEBUG' \
  -DCMAKE_INSTALL_PREFIX="$PREFIX/sz3" \
  -DCMAKE_DISABLE_FIND_PACKAGE_OpenMP=ON
cmake --build "$BUILD/sz3" --parallel 1
cmake --install "$BUILD/sz3"

find_cli() {
  local name="$1" source="$2"
  local found
  found="$(find "$source" -type f -name "$name" -perm /111 -print -quit)"
  [[ -n "$found" ]] || { echo "Could not locate built CLI $name under $source" >&2; return 4; }
  cp -f "$found" "$PREFIX/bin/$name"
  printf '%s\n' "$found"
}
zfp_binary="$(find_cli zfp "$PREFIX/zfp" || find_cli zfp "$BUILD/zfp")"
sz3_binary="$(find_cli sz3 "$PREFIX/sz3" || find_cli sz3 "$BUILD/sz3")"
fpzip_binary="$(find_cli fpzip "$PREFIX/fpzip" || find_cli fpzip "$BUILD/fpzip")"
sz3_helper_source="$ROOT/sz3_m2b2_helper.cpp"
sz3_helper_binary="$PREFIX/sz3/bin/sz3_m2b2_helper"
sz3_helper_compile_command="g++ -std=c++17 -O3 -DNDEBUG -I$PREFIX/sz3/include $sz3_helper_source -L$PREFIX/sz3/lib -Wl,-rpath,$PREFIX/sz3/lib -lzstd -o $sz3_helper_binary"
g++ -std=c++17 -O3 -DNDEBUG -I"$PREFIX/sz3/include" "$sz3_helper_source" \
  -L"$PREFIX/sz3/lib" -Wl,-rpath,"$PREFIX/sz3/lib" -lzstd -o "$sz3_helper_binary"
sz3_helper_origin="$(find_cli sz3_m2b2_helper "$PREFIX/sz3")"

printf 'Installed CLI copies:\n'
ls -l "$PREFIX/bin"
export LD_LIBRARY_PATH="$BUILD/zfp/lib:$BUILD/fpzip/lib:$BUILD/sz3/lib:$PREFIX/zfp/lib:$PREFIX/fpzip/lib:$PREFIX/sz3/lib:${LD_LIBRARY_PATH:-}"
"$PREFIX/bin/zfp" -h > "$ROOT/ZFP_CLI_HELP.txt" 2>&1 || true
"$PREFIX/bin/sz3" -h > "$ROOT/SZ3_CLI_HELP.txt" 2>&1 || true
"$PREFIX/bin/fpzip" -h > "$ROOT/FPZIP_CLI_HELP.txt" 2>&1 || true

export M2B2_ROOT="$ROOT" M2B2_ZFP_COMMIT="$zfp_commit" M2B2_SZ3_COMMIT="$sz3_commit" M2B2_FPZIP_COMMIT="$fpzip_commit"
export M2B2_ZFP_ORIGIN="$zfp_binary" M2B2_SZ3_ORIGIN="$sz3_binary" M2B2_FPZIP_ORIGIN="$fpzip_binary"
export M2B2_SZ3_HELPER_ORIGIN="$sz3_helper_origin" M2B2_SZ3_HELPER_COMPILE="$sz3_helper_compile_command" M2B2_SZ3_HELPER_SOURCE="$sz3_helper_source"
python3 - <<'PY'
import hashlib, json, os, pathlib, platform, shutil, subprocess
root = pathlib.Path(os.environ['M2B2_ROOT'])
bins = {name: root / 'native_codecs' / 'bin' / name for name in ('zfp','sz3','fpzip','sz3_m2b2_helper')}
origins = {name: pathlib.Path(os.environ[f'M2B2_{name.upper()}_ORIGIN']) for name in ('zfp','sz3','fpzip')}
origins['sz3_m2b2_helper'] = pathlib.Path(os.environ['M2B2_SZ3_HELPER_ORIGIN'])
def run(command):
    return subprocess.run(command, check=False, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT).stdout.strip()
def digest(path):
    h=hashlib.sha256()
    with open(path,'rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''): h.update(block)
    return h.hexdigest()
record = {
  'platform': platform.platform(), 'machine': platform.machine(),
  'compiler': {'gcc': run(['gcc','--version']).splitlines()[0], 'g++': run(['g++','--version']).splitlines()[0], 'cmake': run(['cmake','--version']).splitlines()[0]},
  'build': {'type':'Release','CFLAGS':'-O3 -DNDEBUG','CXXFLAGS':'-O3 -DNDEBUG','fast_math':False,'openmp':False,'zfp_with_openmp':False,'threads':1,'max_parallel_jobs':1,'fpzip_cmake_policy_version_minimum':'3.5','sz3_helper_compile_command':os.environ['M2B2_SZ3_HELPER_COMPILE']},
  'sources': {
    'zfp': {'url':'https://github.com/LLNL/zfp.git','tag':'1.0.1','commit':os.environ['M2B2_ZFP_COMMIT'],'working_tree_clean':True},
    'sz3': {'url':'https://github.com/szcompressor/SZ3.git','tag':'v3.3.2','commit':os.environ['M2B2_SZ3_COMMIT'],'working_tree_clean':True},
    'fpzip': {'url':'https://github.com/LLNL/fpzip.git','tag':'1.3.0','commit':os.environ['M2B2_FPZIP_COMMIT'],'working_tree_clean':True},
  },
  'custom_wrappers': {
    'sz3_m2b2_helper': {'source_path':os.environ['M2B2_SZ3_HELPER_SOURCE'],'source_sha256':digest(pathlib.Path(os.environ['M2B2_SZ3_HELPER_SOURCE'])),'compile_command':os.environ['M2B2_SZ3_HELPER_COMPILE'],'purpose':'Call the pinned SZ3 public API for full-series ABS/REL streams; use SZ3::SZ_compress allocation based on SZ_compress_size_bound to avoid the upstream CLI 2x-input output buffer limit.'}
  },
  'binaries': {k:{'path':str(v),'bytes':v.stat().st_size,'sha256':digest(v),'origin_path':str(origins[k]),'origin_sha256':digest(origins[k]),'copy_matches_origin':digest(v)==digest(origins[k]),'ldd':run(['ldd',str(v)])} for k,v in bins.items()},
}
if not all(v['copy_matches_origin'] for v in record['binaries'].values()):
    raise SystemExit('native binary copy hash mismatch')
record_path=root/'P10_M2B2_NATIVE_BUILD.json'
with record_path.open('x',encoding='utf-8') as f: json.dump(record,f,indent=2,sort_keys=True); f.write('\n')
print(json.dumps(record,indent=2))
PY
