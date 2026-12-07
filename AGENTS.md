# Repository Guidelines

## Project Structure & Module Organization

This is a Python PNG-to-SVG converter with both a Tkinter GUI and CLI entry point. The top-level `converter_png_svg.py` parses CLI arguments and launches either the GUI or conversion flow. Core code lives in `png_svg/`: `gui.py` handles the interface, `service.py` runs isolated conversions and timeouts, `worker.py` bridges subprocess calls, `images.py` reads and validates PNG input, `vectorizer.py` builds vector paths, and `svg_files.py` validates and writes SVG output. Tests are in `tests/test_conversion.py`. Windows helper scripts are `instalar_windows.bat` and `iniciar_windows.bat`; documentation and validation notes are in `README.md` and `VALIDACAO.md`.

## Build, Test, and Development Commands

- `py -3.12 -m venv .venv`: create the recommended local virtual environment.
- `.\.venv\Scripts\python.exe -m pip install -r requirements.txt`: install pinned runtime dependencies.
- `.\.venv\Scripts\python.exe converter_png_svg.py`: open the GUI.
- `.\.venv\Scripts\python.exe converter_png_svg.py input.png --saida out --qualidade alta --cores 8`: run a CLI conversion.
- `.\.venv\Scripts\python.exe -m unittest discover -s tests -v`: run the automated test suite.

## Coding Style & Naming Conventions

Use standard Python style with 4-space indentation, clear module-level functions, and `pathlib.Path` for filesystem paths. Keep public CLI options in Portuguese to match the existing UX, but keep internal Python names descriptive and in English where already established, such as `run_conversion`, `validate_svg`, and `ConversionError`. Prefer small, focused modules over cross-cutting changes.

## Testing Guidelines

Tests use the standard `unittest` framework and temporary directories for file safety. Add new tests to `tests/test_conversion.py` or a new `test_*.py` file under `tests/`. Cover both success and failure paths when touching conversion, overwrite behavior, timeout handling, SVG validation, or PNG input rules.

## Commit & Pull Request Guidelines

Git history is not available in this checkout, so no existing commit convention can be inferred. Use concise, imperative commit messages, for example `Add timeout validation test`. Pull requests should describe the behavior change, list test commands run, mention dependency or Python-version impact, and include screenshots or sample SVG notes for GUI or visual-output changes.

## Security & Configuration Tips

Do not commit `.venv/`, `__pycache__/`, generated SVG samples, or local image assets unless they are intentional fixtures. Keep dependency changes pinned in `requirements.txt` and rerun the full test suite after changing Pillow, NumPy, or VTracer.

## graphify

This project has a knowledge graph at graphify-out/ with god nodes, community structure, and cross-file relationships.

When the user types `/graphify`, use the installed graphify skill or instructions before doing anything else.

Rules:
- When graphify-out/graph.json exists, run `graphify query "<question>"` before your first grep, search or source-file read for a codebase question, and put this rule in every subagent prompt that explores code. Read raw files only for lines the graph or an earlier read already located. Use `graphify path "<A>" "<B>"` for relationships and `graphify explain "<concept>"` for focused concepts. When the answer is under a Markdown heading, `graphify section "<heading>"` prints that section's text, so the .md need not be opened. These return a scoped subgraph, usually much smaller than GRAPH_REPORT.md or raw grep output.
- Dirty graphify-out/ files are expected after hooks or incremental updates; dirty graph files are not a reason to skip graphify. Only skip graphify if the task is about stale or incorrect graph output, or the user explicitly says not to use it.
- If graphify-out/wiki/index.md exists, use it for broad navigation instead of raw source browsing.
- Read graphify-out/GRAPH_REPORT.md only for broad architecture review or when query/path/explain do not surface enough context.
- After modifying code, run `graphify update .` to keep the graph current (AST-only, no API cost).
- A committed graphify-out/graph.json is rewritten whole on every build, so a large diff to it in a pull request is expected. Do not flag it as churn or suggest skipping the graph rebuild or its hooks.
