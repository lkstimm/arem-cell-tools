# AREM Cell Tools

The [Engineering Harness](engineering-harness/) is the Claude plugin we use at AREM Labs to design and review printed hardware. It connects a mechanical brief to CAD, a parts list, assembly instructions and a versioned print handoff. The repository also contains three standalone tools for print preparation, PDM and Bambu Studio.

## Install the Engineering Harness in Claude Code

```sh
claude plugin marketplace add lkstimm/arem-cell-tools
claude plugin install engineering-harness@arem-cell-tools
```

Open a new Claude Code session and run `/engineering-harness:engineering-harness`. For example, ask it to plan a printed camera bracket, identify the dimensions that need measuring, and prepare the first design review. The plugin also includes skills for independent gate reviews, design for assembly, inventory and printed servo mechanisms.

[Plugin source and setup](engineering-harness/) · [Download the Claude plugin](https://github.com/lkstimm/arem-cell-tools/releases/download/engineering-harness-v0.12.1/engineering-harness.plugin) · [Open the PDM example](https://arem-labs.lkstimm.chatgpt.site/open-source/explorer/)

## Standalone tools

| Tool | Start with | What you get |
| --- | --- | --- |
| [Print harness](print-harness/) | Meshes, bed dimensions and a part-release record | A packed 3MF, a checked toolpath and a checksum-based handoff. The optional OctoPrint client uploads a reviewed job and can monitor its state. |
| [PDM template](pdm-template/) | A GLB assembly with named parts and a JSON product record | A browser artifact with a 3D assembly, BOM, revision comparisons and checks, plus a script for freezing a new baseline. |
| [Bambu Studio computer-use harness](bambu-computer-use/) | STL parts and a plate specification | An unsliced local 3MF, an offline inspector and a visible-interface guide for reviewing the job in Bambu Studio. |

## See the workflows

[![Toolpaths from the gripper draft slice](https://arem-labs.lkstimm.chatgpt.site/open-source/media/print.webp)](https://arem-labs.lkstimm.chatgpt.site/open-source/#print-harness)

[Print harness animation](https://arem-labs.lkstimm.chatgpt.site/open-source/media/print.gif) · [PDM revision walkthrough](https://arem-labs.lkstimm.chatgpt.site/open-source/media/pdm.gif) · [Bambu Studio walkthrough](https://arem-labs.lkstimm.chatgpt.site/open-source/media/bambu.gif)

## Try the smallest example

From the root of a fresh checkout, this stages a two-part draft plate and inspects the result using Python’s standard library.

```sh
cd bambu-computer-use
python3 harness.py stage examples/plate.json --out ./out --draft
python3 harness.py inspect ./out/DRAFT_NOT_RELEASED_review-plate.3mf
```

The result uses millimetres and contains two named sample objects. Continue with the [Prepare and Preview review guide](bambu-computer-use/skills/bambu-studio-review/SKILL.md) if you have Bambu Studio installed. The [print harness README](print-harness/README.md) covers release checks and the optional physical handoff. The [PDM README](pdm-template/README.md) covers the fixture, its two revisions and hosting the viewer locally.

## License

AREM code, documentation and original examples in this repository are available under the [MIT License](LICENSE). Dependencies retain their respective licenses. Bambu Studio, OrcaSlicer and OctoPrint are separate projects. Workshop photographs and third-party application captures are hosted on the AREM site.
