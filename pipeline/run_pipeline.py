"""Headless reproduction of the OpenAVMKit 01/02/03 notebooks for no-asker.

MUST be launched from notebooks/pipeline/ (init_notebook chdir's into
data/<locality>/). All cloud_sync is skipped. Run:

    cd notebooks/pipeline
    ../../.venv/bin/python data/no-asker/run_pipeline.py
"""

import os
import sys

# Make the repo importable (mirror init_notebooks.setup_environment()).
REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from openavmkit.pipeline import (
    init_notebook,
    from_checkpoint,
    delete_checkpoints,
    load_settings,
    load_dataframes,
    process_dataframes,
    process_sales,
    tag_model_groups_sup,
    fill_unknown_values_sup,
    mark_horizontal_equity_clusters_per_model_group_sup,
    run_sales_scrutiny,
    load_cleaned_data_for_modeling,
    write_canonical_splits,
    enrich_sup_spatial_lag,
    try_models,
    finalize_models,
    run_and_write_ratio_study_breakdowns,
    write_notebook_output_sup,
    examine_sup,
)

LOCALITY = "no-asker"
VERBOSE = True


def banner(text: str) -> None:
    print("\n" + "=" * 78)
    print(text)
    print("=" * 78 + "\n", flush=True)


def stage_assemble() -> None:
    banner("STAGE 1: ASSEMBLE")
    init_notebook(LOCALITY)  # chdir -> data/no-asker
    delete_checkpoints("1-assemble")

    settings = load_settings()

    dataframes = from_checkpoint(
        "1-assemble-01-load_dataframes",
        load_dataframes,
        {"settings": load_settings(), "verbose": VERBOSE},
    )

    sup = from_checkpoint(
        "1-assemble-02-process_data",
        process_dataframes,
        {"dataframes": dataframes, "settings": load_settings(), "verbose": VERBOSE},
    )

    sup = from_checkpoint(
        "1-assemble-04-tag_modeling_groups",
        tag_model_groups_sup,
        {"sup": sup, "settings": load_settings(), "verbose": VERBOSE},
    )

    examine_sup(sup, load_settings())

    write_notebook_output_sup(sup, "1-assemble", parquet=True, gpkg=False, shp=False)


def stage_clean() -> None:
    banner("STAGE 2: CLEAN")
    # init_notebook is idempotent within a process; calling again keeps CWD correct.
    init_notebook(LOCALITY)
    delete_checkpoints("2-clean")

    settings = load_settings()

    from openavmkit.pipeline import read_pickle

    sup = read_pickle("out/1-assemble-sup")

    sup = fill_unknown_values_sup(sup, load_settings())

    sup = from_checkpoint(
        "2-clean-00-horizontal-equity",
        mark_horizontal_equity_clusters_per_model_group_sup,
        {
            "sup": sup,
            "settings": settings,
            "verbose": VERBOSE,
            "do_land_clusters": True,
            "do_impr_clusters": True,
        },
    )

    sup = from_checkpoint(
        "2-clean-01-process_sales",
        process_sales,
        {"sup": sup, "settings": load_settings(), "verbose": VERBOSE},
    )

    sup = from_checkpoint(
        "2-clean-02-sales-scrutiny",
        run_sales_scrutiny,
        {
            "sup": sup,
            "settings": load_settings(),
            "drop_cluster_outliers": True,
            "drop_heuristic_outliers": True,
            "verbose": VERBOSE,
        },
    )

    examine_sup(sup, load_settings())

    write_notebook_output_sup(sup, "2-clean")


def stage_model() -> None:
    banner("STAGE 3: MODEL")
    init_notebook(LOCALITY)
    delete_checkpoints("3-model")

    settings = load_settings()

    sup = load_cleaned_data_for_modeling(settings)

    write_canonical_splits(sup, load_settings(), verbose=VERBOSE)

    sup = from_checkpoint(
        "3-model-00-enrich-spatial-lag",
        enrich_sup_spatial_lag,
        {"sup": sup, "settings": load_settings(), "verbose": VERBOSE},
    )

    try_models(
        sup=sup,
        settings=load_settings(),
        save_params=True,
        verbose=VERBOSE,
        run_main=True,
        run_vacant=False,
        run_ensemble=True,
        do_shaps=False,
        do_plots=False,
    )

    from_checkpoint(
        "3-model-02-finalize-models",
        finalize_models,
        {
            "sup": sup,
            "settings": load_settings(),
            "save_params": True,
            "use_saved_params": True,
            "verbose": VERBOSE,
            "run_main": True,
            "run_vacant": False,
            "run_ensemble": True,
        },
    )

    run_and_write_ratio_study_breakdowns(load_settings())


def main() -> None:
    stage_assemble()
    stage_clean()
    stage_model()
    banner("PIPELINE COMPLETE")


if __name__ == "__main__":
    main()
