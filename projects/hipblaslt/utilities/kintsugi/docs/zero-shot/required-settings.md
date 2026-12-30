# Required settings

Required settings are settings that a caller may give and that every library of a zero-shot build
must then carry. There are two kinds. Required kernel parameters are fixed on every kernel before
the search, and required epilogue features are attached to a library after its kernels are selected.
This page says how to give them, how each kind is applied and checked, and what happens when a type
cannot meet one. Read it when you need a build with a fixed Stream-K mode or with the epilogue
support that shipped libraries have.

## How to give required settings

The settings are implemented in [always_on.py](../../advisor/zeroshot/always_on.py). When none is
given, which includes an empty object and empty lists, the build is unchanged.

Through MCP, pass the `required_settings` argument of `kintsugi_build_library`.

```json
{"kernel_parameters": {"StreamK": 3}, "epilogue": "shipped"}
```

`kernel_parameters` maps a parameter name to its required value. `epilogue` is either the string
`"shipped"` or a list of pattern names.

A server takes the same JSON with `--required-settings JSON`. It is the default for every build of
the session. The option needs `--no-existing-logic`. On a server without that option, a
`required_settings` argument in a call is rejected as invalid arguments. The argument of a call and
the default of the server are merged. The patterns are united, and a parameter that is pinned to two
different values is an error.

A description can also pin a parameter. A `name=value` pair in the text that names a pinnable kernel
parameter, such as `StreamK=3`, joins the required kernel parameters
([How a zero-shot build reads a request](requests.md)).

In Python, `build_all` and `synthesize` take the settings as the `always_on` argument. The driver's
command line takes them as repeatable options.

```
python3 -m kintsugi.advisor.zeroshot.driver --arch A --out DIR [--type L]... [--pin NAME=VALUE]... [--attach PATTERN|shipped]...
```

The command refuses an `--out` directory that exists and is not empty.

The settings are validated before a build starts. The parser refuses an unknown member, an unknown
parameter or pattern, a pin that is not an integer in the allowed set of its parameter, an
`epilogue` that is neither `"shipped"` nor a list of names, and `BiasDataTypeList` without
`UseBias`. In Python the parser raises `AlwaysOnError` for each of these. Over MCP the refusal is
reported as invalid arguments.

`kintsugi_capabilities` reports the server's default, the kernel parameters that can be pinned and
the epilogue features with their fields.

## Required kernel parameters

`StreamK` and `UseDualFMAC` can be pinned. `StreamK` takes the values 0, 3, 4 and 5, which are
TensileLite's valid values for it. `UseDualFMAC` takes 0 and 1.

Without a pin, the Stream-K mode is a searched parameter of MI (matrix-instruction) and MAC (vector)
kernels. Its values are the modes 3, 4 and 5, or no Stream-K, in which case `GlobalSplitU` is -1.
The base starting kernels have it off, and each mode is started from legal parents
([The legal kernel space](kernel-space.md)). With a pin the value is the same for every kernel.

`UseDualFMAC = 0` builds a library without the dual-issue form. On the driver's command line the pin
is `--pin UseDualFMAC=0`. With the same seed, that library holds the same kernels as the default
build, with the same parameter sets and macro tiles. Time the two builds against each other to
measure the form.

A pin is applied in three places.

- The pin is set on every MI and MAC candidate before TensileLite derives it. Legality, the
  MAP-Elites search and Origami's ranking therefore all see the pinned value.
- A `StreamK` pin is also set on the probes that find out what the target accepts. A `UseDualFMAC`
  pin is not, because it must not change the search.
- Every selected kernel must carry the pin as the runtime and Origami read it. This is checked
  before and after any attachment of epilogue features. A candidate that TensileLite derives without
  the pin is refused when it is derived. Dual-issue on an odd thread tile is such a case.

A type with no legal pinned starting kernel fails, and the reason names the pin. The job lists it
under `required_settings.unmet`. A pin is never dropped.

## Required epilogue features

An epilogue feature is requested by the name of its pattern. The patterns are `Activation`,
`UseBias`, `BiasDataTypeList`, `UseScaleAlphaVec`, `UseScaleAB` and `UseScaleCD`, and
`kintsugi_capabilities` reports them. `Activation` sets both `Activation` and `ActivationType`.
`BiasDataTypeList` needs `UseBias`. The value `"shipped"` means all of them.

Without required epilogue features, a build probes the default epilogue before the search, per type
and layout, and takes all of it or none. When a pattern is required, the build skips that probe and
synthesizes the type without the default epilogue. The patterns therefore cannot influence
selection. Origami does not model them, and they are not costed. A fusion that is stated as a
request field is refused with a pointer to `required_settings`.

### Evidence

Which value a pattern takes for a type comes from evidence, the file
[shipped_patterns.json](../../advisor/zeroshot/shipped_patterns.json). It is a survey of the headers
of shipped logic files. The survey is made offline with the following command, committed as data and
installed by CMake.

```
python3 -m kintsugi.advisor.zeroshot.always_on LOGIC_ROOT
```

The evidence is indexed by the `ArchitectureName` of each surveyed file. For a target it is tried in
order. The target's Origami libraries come first, then the target's other logic, then all shipped
logic. The library record names the source that was used.

The worker's read guard allows exactly this file, so synthesis still reads no logic tree.

### Attachment

After selection, the attachment builds the problem type with the patterns that the evidence turns on
and derives every selected kernel again. It tries all the patterns together first. If that fails, it
adds them one at a time and keeps each one that TensileLite accepts.

A pattern is refused if any kernel becomes illegal with it, or if any tile field of a kernel moves.
The tile fields are the ones that define the tile and its schedule, such as the tile, `DepthU`, the
instruction and the Stream-K mode. The module lists them.

Nothing is forced. A refusal is recorded per library under `required_settings.refused`, with its
reasons, and per job under `required_settings.unmet`. If nothing attaches, the library is written
without an epilogue.

The name and the header of the logic file follow the attached problem type. Each kernel record uses
the legality result of the second derivation and keeps the digest of the original one as
`search_certificate_sha256`. The `epilogue` entry of the record reflects the attachment.

### Attached scaling and scaled forms

Attaching `UseScaleAB` or `UseScaleCD` adds scaling support to the library of the base type. That is
different from the scaled form. The scaled form is a form with a library of its own
([Request forms](request-forms.md)). A request with `scale_ab`, or a job that names the form in
`variants`, requires that library to be generated.

The problem-type coverage check accepts an attached header only if the job requested the pattern and
the target's evidence sets exactly that value for the library's types.

## Related pages

- [Design decisions and enforcement](design-decisions.md) lists where each rule of a build is
  enforced.
- [The legal kernel space](kernel-space.md) describes the searched parameters that a pin fixes.
- [Legality](legality.md) describes the default epilogue probe that required epilogue features
  replace.
- [Request forms](request-forms.md) describes forms.
- [The problem-type coverage check](coverage-check.md) describes the check of an attached header.
- [How a zero-shot build reads a request](requests.md) describes how a request states required
  settings.
- [The read guard](read-guard.md) describes the guard that allows the evidence file.
