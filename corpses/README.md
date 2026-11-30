# Corpses

Each subfolder is one curated piece of dead code that Dead Ringer can resurrect, described by
a `corpse.toml`. Public mode only runs corpses listed here.

| Corpse | Language | What it is |
|---|---|---|
| [`carddemo/`](carddemo) | COBOL | AWS CardDemo `CBACT04C`, the monthly interest batch job ([how it was exhumed](carddemo/ADAPTATION.md)) |
| [`fpformat/`](fpformat) | Python 2 | `fpformat`, the number-formatting module Python 3 deleted ([how it was exhumed](fpformat/ADAPTATION.md)) |

Third-party code keeps its own license: `carddemo/LICENSE-CardDemo` (Apache-2.0) and
`fpformat/LICENSE-PSF` (Python Software Foundation License).
