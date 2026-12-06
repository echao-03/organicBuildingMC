#!/usr/bin/env bash
set -uo pipefail

usage() {
    printf 'Usage: bash benchmark.sh [all|small|skinny|large] [prints-per-case] [saves-per-case] [runs-per-case] [start-seed]\n'
}

selection=${1:-all}
prints=${2:-0}
saves=${3:-0}
runs=${4:-1000}
start_seed=${5:-0}

if [[ $selection == --help ]]; then
    usage
    exit 0
fi
if (( $# > 5 )) || [[ ! $prints =~ ^(0|[1-9][0-9]*)$ || ! $saves =~ ^(0|[1-9][0-9]*)$ ||
    ! $runs =~ ^[1-9][0-9]*$ || ! $start_seed =~ ^-?(0|[1-9][0-9]*)$ ]]; then
    usage >&2
    exit 2
fi

case "$selection" in
    all) cases=(small skinny large) ;;
    small|skinny|large) cases=("$selection") ;;
    *) usage >&2; exit 2 ;;
esac

cd -- "$(dirname -- "${BASH_SOURCE[0]}")" || exit 1

print_summary() {
    printf '%s\n' "$1" || return 1
    if ((saves > 0)); then
        printf '%s\n' "$1" >&4
    fi
}

exec 3>/dev/null || exit 1
log_dir=
if ((saves > 0)); then
    log_root="$PWD/output/benchmarks"
    mkdir -p -- "$log_root" || exit 1
    log_dir=$(mktemp -d "$log_root/run-$(date +%Y%m%d-%H%M%S).XXXXXX") || exit 1
    exec 4>"$log_dir/summary.log" || exit 1
    print_summary "Output directory $log_dir" || exit 1
fi

run_seed() {
    local length=$1 width=$2 rooms=$3 seed=$4
    printf '\nSeed %s\n' "$seed"
    python3 mainLogic.py "$length" "$width" --height 4 --rooms "$rooms" --seed "$seed" --debug
}

run_case() {
    local name=$1 length=$2 width=$3 rooms=$4
    local case_dir="$log_dir/$name"
    local passed=0 seed seed_log seed_status i started=$SECONDS
    if ((saves > 0)); then
        mkdir -- "$case_dir" || return 1
    fi
    print_summary "$name ($((width + 2))x$((length + 2)) exterior, $rooms rooms)" || return 1

    for ((i = 0; i < runs; i++)); do
        seed=$((start_seed + i))
        seed_log=
        seed_status=0
        if ((i < saves)); then
            seed_log="$case_dir/$seed.log"
            if ((i < prints)); then
                run_seed "$length" "$width" "$rooms" "$seed" 2>&1 | tee "$seed_log" || seed_status=1
            else
                run_seed "$length" "$width" "$rooms" "$seed" > "$seed_log" 2>&1 || seed_status=1
            fi
        elif ((i < prints)); then
            run_seed "$length" "$width" "$rooms" "$seed" || seed_status=1
        else
            run_seed "$length" "$width" "$rooms" "$seed" >&3 2>&1 || seed_status=1
        fi
        if ((seed_status == 0)); then
            ((passed += 1))
        else
            print_summary "  Seed $seed failed" >&2
            if [[ -n $seed_log ]]; then
                printf '  Seed %s failed\n' "$seed" >> "$seed_log"
            fi
        fi
    done
    print_summary "  $passed/$runs passed in $((SECONDS - started))s" || return 1
    ((passed == runs))
}

status=0
for name in "${cases[@]}"; do
    case "$name" in
        small) case_args=(5 5 3) ;;
        skinny) case_args=(10 4 3) ;;
        large) case_args=(13 13 5) ;;
    esac
    run_case "$name" "${case_args[@]}" || status=1
done
if ((saves > 0)); then
    print_summary "Logs saved in $log_dir" || status=1
fi
exit "$status"
