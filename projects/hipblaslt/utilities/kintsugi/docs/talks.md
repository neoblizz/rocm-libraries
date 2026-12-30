# Talks and presentations

This page lists two short videos and the slides of one talk about Kintsugi. All three show the
zero-shot build of hipBLASLt libraries through the MCP server. Start here if you want to see a
build before you read how it works. The three files are stored with Git LFS in the `media`
directory beside this page, and each section links to its file. In a clone without Git LFS each
file is a small text pointer, and `git lfs pull` fetches the files.

## Kintsugi MCP demo

This video is a terminal recording of one zero-shot build. The client sends one sentence that asks
for an Origami library for gfx1201 for every data type the server supports. The server parses the
sentence and builds the libraries on a node that has no GPU. The video is 1 min 8 s long and has no
sound.

[Kintsugi MCP demo video](media/kintsugi-mcp-demo.mp4) (MP4, 10.4 MB)

[mcp-server.md](mcp-server.md) describes the server and the client script, and
[zero-shot/runbook.md](zero-shot/runbook.md) has the commands for a build of this kind.

## One library search, narrated

This video is an animation of the search for one library, with a voice-over for each step. It
replays a recording of the search code for the half-precision library without transposes on
gfx1201. The left panel shows the legal kernels by wave tile, wave group and depth, and the right
panel shows the problem sizes by M and N. The video is 2 min 40 s long.

[Narrated search video](media/kintsugi-search-narrated.mp4) (MP4, 11.6 MB)

The pages [zero-shot/kernel-space.md](zero-shot/kernel-space.md),
[zero-shot/shape-sampling.md](zero-shot/shape-sampling.md),
[zero-shot/scoring.md](zero-shot/scoring.md) and [zero-shot/selection.md](zero-shot/selection.md)
describe the same steps in full.

## Kintsugi MCP talk slides

These are the slides of a talk on building the hipBLASLt GEMM libraries of an architecture from one
sentence, without a GPU. They follow one build of gfx1201 libraries in six parts, named prompt,
graph, rank, select, build and compare. Backup slides cover the search, the controls that keep the
build off the GPU and the problem-type coverage. The file has 23 pages.

[Kintsugi MCP talk slides](media/kintsugi-talk.pdf) (PDF, 4.5 MB)

[zero-shot/case-study-gfx1201.md](zero-shot/case-study-gfx1201.md) describes the experiment that
the talk reports.

## Words the videos and slides use

The videos and the slides use other words than this wiki for some things. The terms table in
[zero-shot/overview.md](zero-shot/overview.md) defines the names in the right column.

| In the videos and slides | In this wiki |
|---|---|
| seed | starting kernel |
| frontier | shortlist |
| regret | throughput loss |
| target | limit |
| held-out sizes | unseen sizes |
| hole | failing size that the worst-case search finds |
| hole loop | round loop, which runs the worst-case search and adds the failing sizes to the training sizes |
| matrix-instruction kernel, vector kernel | MI kernel, MAC kernel |

## Related pages

- [index.md](index.md) lists every page of this wiki.
- [mcp-server.md](mcp-server.md) describes the MCP server that the demo runs.
- [zero-shot/overview.md](zero-shot/overview.md) says what a zero-shot build is and defines its
  terms.
- [zero-shot/selection.md](zero-shot/selection.md) describes the search and the selection that the
  narrated video replays.
- [zero-shot/case-study-gfx1201.md](zero-shot/case-study-gfx1201.md) is the case study of the
  gfx1201 libraries.
