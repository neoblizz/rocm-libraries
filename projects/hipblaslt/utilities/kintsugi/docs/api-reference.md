# API reference

This page says what the generated Kintsugi reference covers, how to build it and how it stays
complete. Read it when you need a function signature, a command's options, the MCP tools, an
environment variable or a schema name, and when you change code that the reference lists.

## Why the reference is generated

The wiki pages explain how Kintsugi works. The complete lists of functions, options, tools,
variables and schemas would go stale in a page, so they are in a reference that is built from
the code. A page names one of them only where it explains it. Nothing generated is committed.

The lists match the checkout that the reference was built from. One part is written by hand,
which is the sentence that says what each environment variable does.

## What the reference covers

| Part | What it lists | Where it comes from |
| --- | --- | --- |
| Python API | Every module of the packages `kintsugi` and `tensilelite.Kintsugi`, with its functions, classes, signatures and docstrings | The modules themselves, through Sphinx autodoc |
| Commands | Every command line with its subcommands, their usage and their options | The argparse parser that each command-line module builds |
| MCP tools | Every tool and prompt of the MCP server with its description and arguments | The tool and prompt tables in [`mcp/tools.py`](../mcp/tools.py) |
| Environment variables | Every `KINTSUGI_*` variable, what it does and the files that read it | The Python and shell sources that read a variable. The sentence about each variable is written by hand in [`generate.py`](reference/generate.py) |
| Document schemas | Every `kintsugi.<name>/<version>` schema that the code defines, the module constants bound to it and the files that name it | The Python sources, and the JSON data files that declare a schema |
| Exit codes | The exit codes that the code names as constants | The modules that name them. Where a command states its other exit codes, they are in its description on the Commands page or in the docstring of its entry point |

A command line is any module that runs as a program. That includes `hipblaslt-kintsugi` and its
`mcp` server, the planner's `python3 -m tensilelite.Kintsugi` and its `space` commands, and the
zero-shot modules that have a command line of their own.

## Build the reference

The build needs Python 3.10 or later, Sphinx, NumPy and PyYAML. NumPy (`numpy`) and PyYAML
(`yaml`) are the packages that Kintsugi's modules import when they load, and the build imports
every module to read its docstrings. Run the build from the repository root.

```sh
python3 -m pip install sphinx numpy pyyaml
python3 -m sphinx -b html projects/hipblaslt/utilities/kintsugi/docs/reference \
    projects/hipblaslt/utilities/kintsugi/docs/reference/_build/html
```

Open `projects/hipblaslt/utilities/kintsugi/docs/reference/_build/html/index.html`. Git ignores
the `_build` directory and the `generated` directory of page sources that the build writes
beside it.

Do not run the command from inside `utilities/kintsugi`. That directory holds a `queue.py`,
which Python would import in place of the standard module.

The Kintsugi CI lane pins the Sphinx version that it builds the reference with, in
[its workflow](../../../../../.github/workflows/component-ci-kintsugi.yml). Use that version if
a newer Sphinx behaves differently.
[`reference/sphinx/requirements.txt`](reference/sphinx/requirements.txt) installs the pinned
environment of the ROCm documentation builds, which has Sphinx, NumPy and PyYAML. Use it for an
environment that only builds documentation.

## What a build needs and does not need

The build imports the two packages to read their docstrings and their parsers. It needs no
built `rocisa`, no ROCm compiler and no GPU. The kernel generator's own modules are replaced
with mocks during the build. The planner's modules import against those mocks, and none of them
runs the generator at import time.

A build is complete or it fails. When a module of either package cannot be imported, for
example because NumPy is missing, the build stops and names the module with the error. It does
not write a reference that leaves the module out.

The build prints warnings for docstrings that are not valid reStructuredText. It still
succeeds.

## How the reference stays complete

[`reference/generate.py`](reference/generate.py) builds every list of the reference from the
code and returns it as plain data. The Sphinx project in the same directory turns the data into
pages when a build starts. The tests use the same functions without Sphinx.

`tests/test_readme.py`, in the utility's suite and in the planner's suite, finds what the code
defines without the generator and compares it with the lists. The reference must hold exactly
the MCP tools the server lists, the environment variables the code reads, the schemas the code
defines, the modules, the export lists, and the options that each command's `--help` prints.
The tests also check that the README files and the pages under `docs/` name no MCP tool,
environment variable or schema that the code lacks.

One test builds the reference with Sphinx into a temporary directory and checks that every
module has its page. It fails when autodoc could not import a module. It skips when Sphinx is
not installed.

When you change the code, the lists follow without an edit. The sentences about the
environment variables do not. A new variable needs one line in the `ENVIRONMENT` table of
`generate.py` that says what the variable does, and a removed variable loses its line. A test
fails until the table has exactly the variables the code reads. When you change what a
variable does or its default, change its sentence too. A test compares the sentence with the
code only where the code names the default as a constant.

## Print a list without building

- `hipblaslt-kintsugi --help` prints the commands, and `hipblaslt-kintsugi COMMAND --help`
  prints the options of one command. `python3 -m kintsugi` takes the same arguments from a
  checkout.
- `python3 -m tensilelite.Kintsugi --help` and `python3 -m tensilelite.Kintsugi space --help`
  print the planner's arguments and commands.
- A client of the MCP server gets the tools with their arguments from the server's `tools/list`
  request.

## Related pages

- [Overview](overview.md) introduces the parts whose functions and commands the reference
  lists.
- [MCP server](mcp-server.md) explains what the tools do and how the server is started.
- [Planner overview](planner/overview.md) introduces the planner package.
- [Testing](testing.md) describes how to run the tests that keep the reference complete.
