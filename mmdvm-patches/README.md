# MMDVM upstream patches (as shipped by WPSD)

These are **WPSD's modifications over open-source upstream** for the MMDVM
digital-voice stack — MMDVMHost, the mode gateways, the cross-mode transcoder,
the OLED display driver, and the vocoder codec libraries.

## What these files are
Unified `.diff` files **exactly as the WPSD Palisade image ships them** in
`/opt/wpsd/share/sources/`, where the vendor publishes them for **GPL-2.0 source
compliance**. `SOURCES.tsv` is the vendor's own manifest: for each component it
names the upstream repository, the exact base commit the diff applies against,
and the build command.

Unlike the rest of this repository (which is original *analysis writing* about a
proprietary Go control-plane and contains **no** vendor code), this directory is
**legitimately redistributable open-source code**: the upstreams are GPL-2.0
(Jonathan Naylor **G4KLX**, the **M17 Project**, and others), and GPL explicitly
permits redistribution of source. These files are re-hosted here, unmodified, for
study and reproducibility.

## Provenance & how to apply
See `SOURCES.tsv` for the full manifest. For any component:

```sh
git clone <upstream-url>
cd <repo> && git checkout <commit>
git apply /path/to/<component>.diff
# then build with the command in SOURCES.tsv
```

A per-component catalog with diffstats and summaries is in the main study:
`docs/32 - MMDVM Upstream Patches.md`.

## Licensing
Each patch is a derivative work of its GPL-2.0 upstream and is therefore GPL-2.0.
Upstream copyright belongs to G4KLX / the M17 Project / the respective authors;
the WPSD modifications are by Chip Cuccio (**W0CHP**). Redistributed here under
GPL-2.0. Each upstream's full licence ships on-device under
`/opt/wpsd/share/licenses/<component>/`.

Not affiliated with WPSD or any upstream project. Trademarks belong to their
owners.
