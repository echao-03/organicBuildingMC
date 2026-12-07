# organicBuildingMC

Based on [Organic Building Generation in Minecraft](https://arxiv.org/pdf/1906.05094).

Run locally without Minecraft or Minescript to print the floorplan and building layers:

```sh
python3 mainLogic.py 10 10 --debug --height 4
```

The first two arguments are the interior length and width.

## Paper benchmark

The benchmark runs the small (7×7, three rooms), skinny (6×12, three rooms),
and large (15×15, five rooms) exterior footprints with 1,000 seeds per case
by default.

```sh
bash benchmark.sh
bash benchmark.sh all 2 2
bash benchmark.sh skinny 0 3
bash benchmark.sh large 2 2 20 1000
```

Arguments are the case (`all`, `small`, `skinny`, or `large`), how many runs to
print per case, how many to save per case, how many to generate per case, and
the starting seed. The defaults are `all 0 0 1000 0`. The terminal always shows
the case summaries, including average room size in floorplan cells and average
door count per successful building. Door counts include the exterior entrance;
room size is averaged over all rooms in successful runs.

Every run uses debug mode and four-block-high walls. A positive save count
creates a timestamped folder under `output/benchmarks/` with a summary and
seed logs such as `small/0.log`, `skinny/0.log`, and `large/0.log`.
