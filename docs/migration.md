# Migrating From `human_mouse.py` To `pointerflow`

PointerFlow V1 keeps `python3 human_mouse.py ...` as a compatibility shim, but
new scripts should use the installed `pointerflow` command.

## Command Mapping

| Legacy command | V1 command |
| --- | --- |
| `python3 human_mouse.py run` | `pointerflow run` |
| `python3 human_mouse.py run --target 900,240` | `pointerflow run --target 900,240` |
| `python3 human_mouse.py dry-run ...` | `pointerflow dry-run ...` |
| `python3 human_mouse.py plot ...` | `pointerflow plot ...` |
| `python3 human_mouse.py --help` | `pointerflow --help` |

## Update Steps

1. Install the package in editable mode.

   ```bash
   python3 -m pip install -e .
   ```

2. Replace `python3 human_mouse.py` with `pointerflow` in local scripts.
3. Run `pointerflow --help` to verify the installed entry point.
4. Run `python3 scripts/run_checks.py` before treating the migration as ready.

The compatibility shim will remain during V1, but the packaged command is the
stable command surface for documentation, reports, and release checks.
