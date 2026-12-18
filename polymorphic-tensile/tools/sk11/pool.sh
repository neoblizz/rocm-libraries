#!/usr/bin/env bash
# Usage: PT_EVAL_CLEAR=REVIEWED_EVAL11_SHA bash tools/sk11/pool.sh inventory|stage|generator|library NT|build|packets|controls|probe|gate|stage-timed|timed
set -euo pipefail
cd "$(dirname "$0")/../.."
df -B1G --output=avail / >&2
(( $(df -B1 --output=avail / | tail -1) >= 50 * 1024**3 ))
: "${PT_POOL_HOST:?use only the primary pool}" "${PT_EVAL_CLEAR:?review the evaluator schedule and pin its tip}"
git fetch -q origin pt/codex-eval11 pt/codex-sk11
test "$(git rev-parse "$PT_EVAL_CLEAR")" = "$(git rev-parse origin/pt/codex-eval11)" || { echo 'Review new evaluator status' >&2; exit 75; }
test "$(git rev-parse HEAD)" = "$(git rev-parse origin/pt/codex-sk11)"
git diff --quiet HEAD -- tools/sk11 orchestration/bin/ptpool orchestration/ptpool.sh
remote=pt-data/codex-sk11
root=$(git rev-parse --show-toplevel)
logic=projects/hipblaslt/library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full/aquavanjaram/gfx942/GridBased
src=projects/hipblaslt/tensilelite/tensilelite/Components
pool() { ssh -o BatchMode=yes -- "$PT_POOL_HOST" "$@"; }
check='test ! -e ~/pt-locks/pool/HOLD'
pool "$check" || { echo 'Yield: HOLD or unreachable' >&2; exit 75; }
case "$1" in
    gate|stage-timed|timed)
        test $# = 1
        mode=${1#stage-}
        pin=$(git rev-parse HEAD)
        key="$mode-$pin"
        local_dir="$HOME/$remote/$key"
        job="$remote/$key"
        if [[ $mode == timed ]]; then orchestration/bin/ptq check-frozen graph/sk11/freeze.json; fi
        if [[ $1 != timed ]]; then
            tools/sk11/cpu.sh controller "$mode" stage "$local_dir"
            tar -C "$local_dir" -czf - . | pool "$check && mkdir '$job' && cd '$job' && bash ../polymorphic-tensile/orchestration/bin/ptpool nogpu nice -n 19 timeout 30 tar -xzmf -"
        fi
        if [[ $1 == stage-timed ]]; then exit 0; fi
        test ! -e "$local_dir/result" && test "$(git -C "$local_dir" rev-parse HEAD)" = "$pin"
        test "$(git ls-remote --heads origin pt/codex-sk11 | cut -f1)" = "$pin"
        code=0
        pool "$check && cd '$remote' && test ! -e '$key/result' && bash polymorphic-tensile/orchestration/bin/ptpool nogpu timeout -k 5 280 bash -se -- '$mode' '$key'" < tools/sk11/remote.sh || code=$?
        df -B1G --output=avail / >&2
        (( $(df -B1 --output=avail / | tail -1) >= 50 * 1024**3 ))
        pool "$check && cd '$job' && bash ../polymorphic-tensile/orchestration/bin/ptpool nogpu nice -n 19 timeout 30 tar -czf - result $([[ $mode == timed ]] && echo polymorphic-tensile/orchestration/ledger/ledger.jsonl)" | tar -C "$local_dir" -xzf -
        exit "$code" ;;
    inventory)
        pool "$check && bash ~/pt-pool/ptpool.sh nogpu nice -n 19 timeout 30 bash -se" <<'REMOTE'
set -euo pipefail
test "$HIP_VISIBLE_DEVICES" = -1
df -B1G --output=avail "$HOME" / /tmp; free -g
cd "$HOME/pt-data/codex-detaxis/host"
sha256sum build-gfx942/{library/libhipblaslt.so,tensilelite/libtensilelite-host.so}
for path in src/projects/hipblaslt/tensilelite/scripts/generator-bootstrap build-gfx942/{tensilelite-generator/python,tensilelite/rocisa,origami} src/shared/origami; do
    if test -d "$path"; then du -sh "$path"; else echo "absent $path"; fi
done
find build-gfx942 -name '_rocisa*.so' -o -name 'liborigami*' -o -name 'libstinkytofu*' | head -15
cmake --version | head -1; python3 --version; /opt/rocm/bin/amdclang++ --version | head -1
python3 -c 'import importlib.util as util; print({m:bool(util.find_spec(m)) for m in "yaml msgpack joblib nanobind tqdm numpy packaging psutil rich networkx".split()})'
test ! -e "$HOME/pt-locks/pool/HOLD"
REMOTE
        ;;
    stage)
        git -C "$root" diff --quiet 5ecc792883c8 HEAD -- projects/hipblaslt/tensilelite/rocisa shared/stinkytofu \
            projects/hipblaslt/tensilelite/{src,include} shared/origami/src/origami/streamk.cpp
        git -C "$root" archive HEAD "$logic"/aquavanjaram_Cijk_{Ailk,Alik}_{Bjlk,Bljk}_D_B_UserArgs.yaml \
            "$src"/{GSU,StreamK}.py polymorphic-tensile/{tools/sk11,orchestration/{bin/ptpool,ptpool.sh},graph/sk11/census.json} |
            gzip -1 | pool "$check && umask 077 && mkdir -p '$remote' && cd '$remote' && bash ~/pt-pool/ptpool.sh nogpu nice -n 19 timeout 285 tar -xzf -"
        pool "$check && cd '$remote' && bash polymorphic-tensile/orchestration/bin/ptpool nogpu nice -n 19 timeout 285 bash polymorphic-tensile/tools/sk11/remote.sh stage" ;;
    generator|library|build|packets|controls|probe)
        if [[ $1 == library ]]; then [[ $2 =~ ^[NT][NT]$ ]]; else test $# = 1; fi
        if [[ $1 == generator ]]; then
            tar -C /opt/rocm -czf - share/rocmcmakebuildtools | pool "$check && cd '$remote' && bash polymorphic-tensile/orchestration/bin/ptpool nogpu nice -n 19 tar -xzf -"
        fi
        if [[ $1 == probe ]]; then
            test "$(git rev-parse HEAD:polymorphic-tensile/graph/sk11/exposed.json)" = "$(git hash-object graph/sk11/exposed.json)"
            temp=$(mktemp -d "$HOME/$remote/render.XXXXXX")
            bash tools/sk11/render.sh "$temp/source"
            cp graph/sk11/binding.json "$temp/source/"
            tar -C "$temp/source" -czf - probe.cpp build.sh binding.json |
                pool "$check && cd '$remote' && mkdir -p probe && cd probe && bash ../polymorphic-tensile/orchestration/bin/ptpool nogpu nice -n 19 tar -xzmf -"
        fi
        if [[ $1 == controls ]]; then
            tar -czf - -C "$HOME/pt-data/claude-steer-8/device2/Tensile/library/gfx942" \
                TensileLibrary_BB_BB_HA_Bias_SAV_UA_Type_BB_HPA_Contraction_l_Ailk_Bjlk_Cijk_Dijk_gfx942.dat.zlib \
                -C "$HOME/pt-data/codex-xcov11/Single/Tensile/library/gfx942" \
                TensileLibrary_SS_SS_HA_Bias_SAV_UA_Type_SS_Contraction_l_Ailk_Bljk_Cijk_Dijk_gfx942.dat.zlib |
                pool "$check && cd '$remote' && bash polymorphic-tensile/orchestration/bin/ptpool nogpu nice -n 19 tar -xzmf -"
        fi
        if [[ $1 == build || $1 == packets || $1 == controls ]]; then
            git archive HEAD tools/{sk11,detaxis/pack.sh,logic_param_stats.py,streamk_corpus.py,feature_enable.py,feature_enable_p2.py} \
                tools/codex_review_{evidence,fp8,column,remote,guard,queue,sk4,phase3,library}.py |
                gzip -1 | pool "$check && cd '$remote' && bash polymorphic-tensile/orchestration/bin/ptpool nogpu nice -n 19 tar -xzmf -"
        fi
        pool "$check && cd '$remote' && bash polymorphic-tensile/orchestration/bin/ptpool nogpu nice -n 19 timeout -k 5 285 bash -se -- '$1' '${2:-}'" < tools/sk11/remote.sh
        if [[ $1 == packets || $1 == controls || $1 == probe ]]; then
            case "$1" in packets) file=host.json.gz;; controls) file=controls.json;; probe) file=build.json;; esac
            df -B1G --output=avail / >&2
            (( $(df -B1 --output=avail / | tail -1) >= 50 * 1024**3 ))
            pool "$check && cd '$remote' && bash polymorphic-tensile/orchestration/bin/ptpool nogpu nice -n 19 cat '$file'" > "$HOME/$remote/$file.tmp"
            if [[ $1 == packets ]]; then gzip -t "$HOME/$remote/$file.tmp"; fi
            mv "$HOME/$remote/$file.tmp" "$HOME/$remote/$file"
        fi ;;
    *) echo 'unsupported action' >&2; exit 2 ;;
esac
