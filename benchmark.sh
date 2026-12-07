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

log_dir=
if ((saves > 0)); then
    log_root="$PWD/output/benchmarks"
    mkdir -p -- "$log_root" || exit 1
    log_dir=$(mktemp -d "$log_root/run-$(date +%Y%m%d-%H%M%S).XXXXXX") || exit 1
    exec 4>"$log_dir/summary.log" || exit 1
    print_summary "Output directory $log_dir" || exit 1
fi

run_seed() {
    local length=$1 width=$2 rooms=$3 seed=$4 quiet=${5:-0}
    printf '\nSeed %s\n' "$seed"
    local args=(
        "$length" "$width" --height 4 --rooms "$rooms" --seed "$seed"
        --debug --benchmark-metrics
    )
    if ((quiet)); then
        args+=(--benchmark-quiet)
    fi
    python3 mainLogic.py "${args[@]}"
}

run_case() {
    local name=$1 length=$2 width=$3 rooms=$4
    local case_dir="$log_dir/$name"
    local passed=0 room_cells_total=0 rooms_total=0 doors_total=0
    local seed seed_log seed_status quiet i started=$SECONDS output metrics
    local room_cells room_count doors room_average doors_average
    if ((saves > 0)); then
        mkdir -- "$case_dir" || return 1
    fi
    print_summary "$name ($((width + 2))x$((length + 2)) exterior, $rooms rooms)" || return 1

    for ((i = 0; i < runs; i++)); do
        seed=$((start_seed + i))
        seed_log=
        seed_status=0
        quiet=0
        if ((i >= saves && i >= prints)); then
            quiet=1
        fi
        if output=$(run_seed "$length" "$width" "$rooms" "$seed" "$quiet" 2>&1); then
            metrics=$(printf '%s\n' "$output" | sed -n 's/^BENCHMARK_METRICS room_cells=\([0-9][0-9]*\) rooms=\([0-9][0-9]*\) doors=\([0-9][0-9]*\)$/\1 \2 \3/p')
            if [[ -z $metrics ]]; then
                seed_status=1
                print_summary "  Seed $seed did not report benchmark metrics" >&2
            else
                read -r room_cells room_count doors <<< "$metrics"
                ((room_cells_total += room_cells))
                ((rooms_total += room_count))
                ((doors_total += doors))
            fi
        else
            seed_status=1
        fi

        if ((i < saves)); then
            seed_log="$case_dir/$seed.log"
            printf '%s\n' "$output" > "$seed_log" || return 1
        fi
        if ((i < prints)); then
            printf '%s\n' "$output" || return 1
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

    if ((passed > 0)); then
        room_average=$(awk -v cells="$room_cells_total" -v rooms="$rooms_total" \
            'BEGIN { printf "%.2f", cells / rooms }')
        doors_average=$(awk -v doors="$doors_total" -v passed="$passed" \
            'BEGIN { printf "%.2f", doors / passed }')
        print_summary "  Average room size: $room_average cells" || return 1
        print_summary "  Average doors: $doors_average per building" || return 1
    else
        print_summary "  Average room size: n/a (no successful runs)" || return 1
        print_summary "  Average doors: n/a (no successful runs)" || return 1
    fi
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
