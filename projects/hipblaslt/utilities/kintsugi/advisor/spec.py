# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""A GEMM request: problem type, sizes, mode, backend and budget, read from fields or English.

The parser is deliberately literal. Every value it did not read from the text is listed in
``assumptions``, and every value it needs but could not settle is listed in ``questions``, so
an agent can ask the person instead of guessing.
"""

import re
from dataclasses import asdict, dataclass, field, fields

from . import problem_words

# TensileLite DataType enumeration (rocisa DataType), by character.
TYPE_CODES = {
    "S": 0,
    "D": 1,
    "C": 2,
    "Z": 3,
    "H": 4,
    "4xi8": 5,
    "I": 6,
    "B": 7,
    "I8": 8,
    "I64": 9,
    "X": 10,
    "F8N": 11,
    "B8N": 12,
    "F8B8N": 13,
    "B8F8N": 14,
    "F8": 15,
    "B8": 16,
    "F8B8": 17,
    "B8F8": 18,
    "F6": 19,
    "B6": 20,
    "F4": 21,
    "E8": 22,
    "E5M3": 23,
    "I4": 24,
}
TYPE_CHARS = {code: char for char, code in TYPE_CODES.items()}
TYPE_BYTES = {
    "S": 4,
    "D": 8,
    "C": 8,
    "Z": 16,
    "H": 2,
    "4xi8": 4,
    "I": 4,
    "B": 2,
    "I8": 1,
    "I64": 8,
    "X": 4,
    "F8N": 1,
    "B8N": 1,
    "F8B8N": 1,
    "B8F8N": 1,
    "F8": 1,
    "B8": 1,
    "F8B8": 1,
    "B8F8": 1,
    "F6": 0.75,
    "B6": 0.75,
    "F4": 0.5,
    "E8": 1,
    "E5M3": 1,
    "I4": 0.5,
}
TYPE_NAMES = {
    "S": "fp32",
    "D": "fp64",
    "H": "fp16",
    "B": "bf16",
    "X": "tf32",
    "I": "int32",
    "I8": "int8",
    "F8N": "fp8 (fnuz)",
    "B8N": "bf8 (fnuz)",
    "F8": "fp8",
    "B8": "bf8",
    "F6": "fp6",
    "B6": "bf6",
    "F4": "fp4",
}
# Architectures whose 8-bit floats are the FNUZ variants rather than the OCP ones.
FNUZ_ARCHS = ("gfx940", "gfx941", "gfx942")

# Words a person uses for a type, longest first so "bfloat16" wins over "float".
_TYPE_WORDS = [
    ("bfloat16", "B"),
    ("bf16", "B"),
    ("float16", "H"),
    ("fp16", "H"),
    ("f16", "H"),
    ("half", "H"),
    ("tf32", "X"),
    ("xf32", "X"),
    ("float32", "S"),
    ("fp32", "S"),
    ("f32", "S"),
    ("single", "S"),
    ("float64", "D"),
    ("fp64", "D"),
    ("f64", "D"),
    ("double", "D"),
    ("int8", "I8"),
    ("i8", "I8"),
    ("int32", "I"),
    ("i32", "I"),
    ("mxfp8", "F8"),
    ("mxbf8", "B8"),
    ("e4m3", "F8"),
    ("fp8", "F8"),
    ("f8", "F8"),
    ("e5m2", "B8"),
    ("bf8", "B8"),
    ("mxfp6", "F6"),
    ("mxbf6", "B6"),
    ("bf6", "B6"),
    ("fp6", "F6"),
    ("mxfp4", "F4"),
    ("fp4", "F4"),
    ("int4", "I4"),
    ("i4", "I4"),
    ("f32_c", "C"),
    ("f64_c", "Z"),
]
_TYPE_PATTERN = "|".join(re.escape(word) for word, _ in _TYPE_WORDS)
_TYPE_BY_WORD = dict(_TYPE_WORDS)
# "all data types", "every supported type", "each precision": one library per type.
_ALL_TYPES = re.compile(
    r"(?<![a-z0-9])(?:all|every|each)[\s_-]+(?:of\s+)?(?:the\s+|its\s+|their\s+)?"
    r"(?:supported\s+|available\s+|shipped\s+)?(?:data[\s-]*types?|dtypes?|types?|precisions?)"
    r"(?![a-z0-9])"
)
# Words that state a performance goal rather than a target ("peak performance for any M, N and
# K", "out-of-the-box performance"); reported as an assumption, never read as a target.
_PERFORMANCE_GOAL = re.compile(
    r"peak|out[\s-]of[\s-]the[\s-]box|any\s+m\b|any\s+(?:problem\s+)?sizes?|not\s+known"
)
# Input types an all-types library build tries, in this order; FNUZ variants follow the arch.
ALL_TYPE_INPUTS = (
    ("S", "S"),
    ("D", "D"),
    ("X", "X"),
    ("H", "H"),
    ("B", "B"),
    ("I8", "I8"),
    ("F8", "F8"),
    ("B8", "B8"),
    ("F8", "B8"),
    ("B8", "F8"),
    ("F6", "F6"),
    ("B6", "B6"),
    ("F4", "F4"),
)

# Product names people use, mapped to the TensileLite architecture.
DEVICE_ARCHS = [
    (r"mi\s*3[05]5x|mi\s*350x?", "gfx950"),
    (r"mi\s*300[xa]?|mi\s*325x", "gfx942"),
    (r"mi\s*250x?|mi\s*210", "gfx90a"),
    (r"mi\s*100", "gfx908"),
    (r"rx\s*90[67]0(\s*xt)?|r9700", "gfx1201"),
    (r"rx\s*7900(\s*xtx?)?", "gfx1100"),
]
MODES = ("gpu", "analytical", "library")
BACKENDS = ("auto", "roofline", "origami-analytical", "formocast", "gpu")


@dataclass
class GemmSpec:
    """The problem type. ``None`` means not requested: the plainest shipped variant wins."""

    a: str | None = None
    b: str | None = None
    d: str | None = None
    compute: str | None = None
    trans_a: bool | None = None
    trans_b: bool | None = None
    bias: bool | None = None
    gradient: bool | None = None
    activation: bool | None = None
    aux: bool | None = None
    scale_ab: bool | None = None
    scale_alpha_vector: bool | None = None
    activation_type: str | None = None  # relu, gelu, ... for a GPU run
    bias_source: str | None = None  # a, b or d for a GPU run

    def resolved(self, arch=None):
        """A copy with the types a person leaves implicit filled in.

        A and B default to each other, 8-bit floats become FNUZ on gfx94x, D defaults to A (FP32
        for TF32; left unset below 2 bytes), and the accumulator to FP64, INT32 or FP32.
        """
        spec = GemmSpec(**asdict(self))
        if spec.a is None and spec.b is not None:
            spec.a = spec.b
        if spec.b is None:
            spec.b = spec.a
        if arch in FNUZ_ARCHS:
            spec.a, spec.b, spec.d = (_fnuz(value) for value in (spec.a, spec.b, spec.d))
        if spec.d is None and spec.a is not None:
            if spec.a == "X":
                spec.d = "S"  # TF32 is FP32 storage with reduced-precision matrix math
            else:
                spec.d = spec.a if TYPE_BYTES.get(spec.a, 2) >= 2 else None
        if spec.compute is None and spec.a is not None:
            spec.compute = {"D": "D", "I8": "I"}.get(spec.a, "S")
        return spec


def _fnuz(char):
    return {"F8": "F8N", "B8": "B8N"}.get(char, char)


TYPE_FIELDS = {"a_type": "a", "b_type": "b", "d_type": "d", "compute_type": "compute"}
SPEC_FIELDS = {
    **TYPE_FIELDS,
    **{f.name: f.name for f in fields(GemmSpec) if f.name not in TYPE_FIELDS.values()},
}


@dataclass
class Request:
    """Everything a tool needs to act, and what it had to assume."""

    spec: GemmSpec = field(default_factory=GemmSpec)
    problem_fields: dict = field(default_factory=dict)  # further ProblemType constraints
    problems: list = field(default_factory=list)
    arch: str | None = None
    compute_units: int | None = None
    mode: str | None = None
    backend: str = "auto"
    target_efficiency: float = 0.8
    basis: str | None = None  # what the target is relative to: pool or roofline
    time_budget_s: float | None = None
    max_kernels: int | None = None
    batch: int | None = None  # a batch count stated without sizes, for a library's coverage
    no_gpu: bool = False  # the person said not to use a GPU
    all_types: bool = False  # one library per data type the architecture's logic serves
    assumptions: list = field(default_factory=list)
    questions: list = field(default_factory=list)
    text: str | None = None
    stated: list = field(default_factory=list)  # fields given or read from text, not defaulted

    def as_dict(self):
        result = asdict(self)
        result["spec"] = asdict(self.spec)
        return result

    def constraints(self):
        """The values marked before finish filled in the defaults."""
        values = {**vars(self), **self.problem_fields, "description": self.text}
        values.update({key: getattr(self.spec, attr) for key, attr in SPEC_FIELDS.items()})
        # A stated name without a field of its own is still a constraint.
        return {key: values.get(key, True) for key in self.stated}

    def mark_stated(self):
        """Include values read from prose and explicit arguments equal to a default."""
        empty = Request()
        stated = set(self.stated) | self.problem_fields.keys()
        if self.text is not None:
            stated.add("description")
        stated.update(k for k, attr in SPEC_FIELDS.items() if getattr(self.spec, attr) is not None)
        for name in REQUEST_FIELDS:
            if getattr(self, name) != getattr(empty, name):
                stated.add(name)
        self.stated = sorted(stated)


REQUEST_FIELDS = {f.name for f in fields(Request)} - {
    "spec",
    "problem_fields",
    "text",
    "assumptions",
    "questions",
    "stated",
}


# hipBLASLt sizes are 32-bit in most APIs; larger values are refused rather than truncated.
MAX_DIMENSION = (1 << 31) - 1
# HIPBLASLT_MATRIX_LAYOUT_BATCH_COUNT is int32_t (hipblaslt.h).
MAX_BATCH = (1 << 31) - 1
MAX_PROBLEMS = 256


def problem(m, n, k, batch=1):
    """A size dict; raises ValueError for a value outside 1..MAX_DIMENSION (batch: MAX_BATCH)."""
    sizes = dict(m=m, n=n, k=k, batch=batch)
    for name, value in sizes.items():
        limit = MAX_BATCH if name == "batch" else MAX_DIMENSION
        if type(value) is not int or value <= 0 or value > limit:
            raise ValueError(f"{name} must be an integer from 1 to {limit}, not {value!r}")
    return sizes


def problems_from(items):
    """Problems from dicts with m, n, k and optional batch, or from "MxNxK[xB]" strings."""
    result = []
    if items is not None and not isinstance(items, list):
        raise ValueError("problems must be a list")
    if items and len(items) > MAX_PROBLEMS:
        raise ValueError(f"at most {MAX_PROBLEMS} problem sizes per request")
    for item in items or []:
        if isinstance(item, str):
            parts = re.split(r"\s*[x×]\s*", item.strip().lower())
            if len(parts) not in (3, 4) or not all(part.isdecimal() for part in parts):
                raise ValueError(f"expected MxNxK or MxNxKxBATCH, not {item!r}")
            result.append(problem(*(int(part) for part in parts)))
        elif isinstance(item, dict):
            unknown = set(item) - {"m", "n", "k", "batch"}
            if unknown:
                raise ValueError(f"unknown problem fields {sorted(unknown)}")
            result.append(
                problem(item.get("m"), item.get("n"), item.get("k"), item.get("batch", 1))
            )
        else:
            raise ValueError(f"expected a problem object or string, not {item!r}")
    return result


def type_char(word):
    """A type character from a word ("bf16") or a character ("B")."""
    if word is None:
        return None
    text = str(word).strip()
    if text in TYPE_CODES:
        return text
    lowered = text.lower().removesuffix("_r")
    if lowered in _TYPE_BY_WORD:
        return _TYPE_BY_WORD[lowered]
    if lowered.endswith("_fnuz") and lowered[:-5] in _TYPE_BY_WORD:
        return _fnuz(_TYPE_BY_WORD[lowered[:-5]])
    raise ValueError(f"unknown data type {word!r}")


def _number(text):
    text = text.lower().replace(",", "").replace("_", "")
    scale = 1
    if text.endswith("k"):
        text, scale = text[:-1], 1024
    elif text.endswith("m"):
        text, scale = text[:-1], 1024 * 1024
    value = float(text) * scale
    if value != int(value):
        raise ValueError(f"{text!r} is not a whole number")
    return int(value)


# A number: digits with optional thousands separators (1,024), an optional fraction and an
# optional k or m multiplier. A comma not followed by exactly three digits ends the number, and
# a k or m followed by a letter (other than the x of MxNxK), "=" or ":" is not a multiplier.
_NUM = r"((?:\d{1,3}(?:,\d{3})+(?!\d)|\d[\d_]*)(?:\.\d+)?(?:[km](?![a-wyz0-9=:]))?)"
# Words that negate what follows them in the same clause.
_NEGATION = (
    r"(?<![a-z0-9'])(?:no|not|without|never|disable[sd]?|don'?t|doesn'?t|dont|cannot|can'?t|"
    r"unable|lack(?:ing)?|instead\s+of|rather\s+than|avoid(?:ing)?)(?![a-z0-9])"
)
_NEG = _NEGATION + r"\s+(?:an?\s+|any\s+|the\s+|use\s+|using\s+|need\s+|want\s+)?"
# Negations that follow a feature: "bias disabled", "gradient off", "bias: no".
_POST_NEG = (
    r"\s*(?:is\s+|=\s*|:\s*)?(?:disabled|off|false|none|no|0|not\s+(?:needed|required|used|"
    r"wanted|enabled))(?![a-z0-9])"
)
_WORD_NUMBERS = {
    "a": 1,
    "an": 1,
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "eleven": 11,
    "twelve": 12,
    "fifteen": 15,
    "twenty": 20,
    "thirty": 30,
    "forty": 40,
    "fifty": 50,
    "sixty": 60,
    "ninety": 90,
}
_TENS = ("twenty", "thirty", "forty", "fifty")
_ONES = ("one", "two", "three", "four", "five", "six", "seven", "eight", "nine")
_AMOUNT = (
    r"(\d+(?:\.\d+)?|half\s+an?|(?:"
    + "|".join(_TENS)
    + r")[\s-](?:"
    + "|".join(_ONES)
    + r")|"
    + "|".join(sorted(_WORD_NUMBERS, key=len, reverse=True))
    + r")"
)
# A spelled amount needs a space before its unit, so "as" is not "a s" (one second).
_DURATION = re.compile(
    rf"(?<![a-z0-9]){_AMOUNT}(?:(?<=\d)\s*|\s+)"
    r"(seconds?|secs?|s|minutes?|mins?|m|hours?|hrs?|h)(?![a-z0-9])"
)


def _amount(text):
    text = text.strip()
    if text.startswith("half"):
        return 0.5
    if re.fullmatch(r"\d+(?:\.\d+)?", text):
        return float(text)
    parts = re.split(r"[\s-]+", text)
    return float(sum(_WORD_NUMBERS[part] for part in parts))


def _clauses(text):
    """Pieces of the text a negation cannot cross: split at punctuation and 'but'."""
    return [piece for piece in re.split(r"[,;.!?()\n]|\bbut\b|\bwhile\b", text) if piece.strip()]


def _negated_in_clause(clause, position):
    """Whether a negation precedes ``position`` in its clause."""
    return re.search(_NEGATION, clause[:position]) is not None


def _flag(text, words, name, questions):
    """True if a feature is present, False if it is negated, None if absent."""
    word = rf"(?<![a-z0-9])(?:{words})(?![a-z0-9])"
    states = set()
    for clause in _clauses(text):
        for found in re.finditer(word, clause):
            before = re.search(rf"{_NEG}(?:[a-z0-9_-]+\s+)?$", clause[: found.start()])
            after = re.match(_POST_NEG, clause[found.end() :])
            states.add(not (before or after))
    if len(states) > 1 and questions is not None:
        questions.append(f"The description both requests and disables {name}. Which setting?")
    return min(states, default=None)


# What a person says to allow or forbid a GPU, read clause by clause.
_GPU_WORDS = r"gpus?|graphics\s+cards?|accelerators?|mi\s*\d{3}\w*|hardware"
_GPU_ACTIONS = r"benchmark\w*|measur\w*|tim(?:e|ing)\s+(?:it|them|the\s+kernels?)|real\s+runs?"
_CPU_ONLY = re.compile(
    r"cpu[- ]only|only\s+(?:on\s+)?(?:the\s+|a\s+|my\s+)?cpu|on\s+(?:the\s+|a\s+|my\s+)?cpu\b|"
    r"(?:analytical(?:ly)?|predict(?:ed|ion)?|model)\s+only"
)
_GPU_YES = re.compile(
    rf"on\s+(?:the\s+|my\s+|a\s+|an\s+)?(?:{_GPU_WORDS})|(?:have|with|using|use|got)\s+"
    rf"(?:a\s+|an\s+|the\s+|my\s+|access\s+to\s+(?:a\s+)?)?(?:{_GPU_WORDS})|gpu\s+access|"
    rf"{_GPU_ACTIONS}"
)


def _gpu_intent(text):
    """``(no, yes)``: whether the text forbids a GPU, and whether it affirmatively asks for one.

    A GPU word or a measuring verb preceded by a negation in its clause forbids; one without
    a negation asks. Both can be true, and then the request is contradictory.
    """
    no = yes = False
    for clause in _clauses(text):
        if _CPU_ONLY.search(clause):
            no = True
        for found in re.finditer(rf"(?<![a-z0-9])(?:{_GPU_WORDS}|{_GPU_ACTIONS})", clause):
            if _negated_in_clause(clause, found.start()):
                no = True
        for found in _GPU_YES.finditer(clause):
            if not _negated_in_clause(clause, found.start()):
                yes = True
    return no, yes


# Type roles. Word roles bind a type written before them first ("int8 inputs"), then after
# them ("output fp32"); the one-letter roles A, B, C and D bind only a type after them.
_FILLER = r"\s*(?:(?:matrix|type|data\s*type|in|is|as|of|=|:)\s*)*"
_WORD_ROLES = (
    ("a", r"input\s+a|matrix\s+a|a_type|datatypea"),
    ("b", r"input\s+b|matrix\s+b|b_type|datatypeb"),
    (
        "compute",
        r"compute(?:_type|d)?|computedatatype|computation|accumulat\w*|math|precision\s+accumulation",
    ),
    ("d", r"outputs?|results?|destination|d_type|destdatatype"),
    ("inputs", r"inputs?|operands?"),
)
_LETTER_ROLES = (("a", "a"), ("b", "b"), ("d", "d|c"))


def _type_roles(low, questions=None):
    """Types bound to roles, each type mention used once; and the unbound mentions in order."""
    low = re.sub(r"\bhipblaslt_\w+", " ", low)
    # E4M3 may name the scale format instead of an FP8 operand.
    low = re.sub(
        r"(?:mx[ _-]*scale[ _-]*type[ _-]*[ab]?|(?:datatype)?mxs[ab])\s*[=:]?\s*e4m3\b",
        " ",
        low,
    )
    if questions is not None:
        # "half an hour" is a duration, not the FP16 type.
        low = re.sub(
            r"\bhalf(?=\s+an?\s+(?:hours?|hrs?|minutes?|mins?|seconds?|secs?)\b)", " ", low
        )
    mentions = [
        (found.start(1), found.end(1), _TYPE_BY_WORD[found.group(1)])
        for found in re.finditer(rf"(?<![a-z0-9])({_TYPE_PATTERN})(?![a-z0-9])", low)
    ]
    used, roles = set(), {}

    def bind(role, start):
        for index, (begin, _, char) in enumerate(mentions):
            if begin == start and index not in used:
                if role in roles:
                    if questions is not None and roles[role] != char:
                        name = "a_type" if role == "inputs" else f"{role}_type"
                        questions.append(
                            f"The description gives two values for {name}. Which type?"
                        )
                    return
                used.add(index)
                roles[role] = char
                return

    for role, words in _WORD_ROLES:  # "int8 inputs", "fp32 accumulate"
        for found in re.finditer(
            rf"(?<![a-z0-9])({_TYPE_PATTERN})\s+(?:for\s+(?:the\s+)?)?(?:{words})"
            r"(?![a-z0-9_]|\s*[:=])",
            low,
        ):
            bind(role, found.start(1))
    for role, words in (*_WORD_ROLES, *_LETTER_ROLES):  # "output fp32", "A: bf16"
        for found in re.finditer(
            rf"(?<![a-z0-9])(?:{words}){_FILLER}({_TYPE_PATTERN})(?![a-z0-9])", low
        ):
            bind(role, found.start(1))
    free = [char for index, (_, _, char) in enumerate(mentions) if index not in used]
    return roles, free


def parse_text(text):
    """Read a request in English, then list what it assumed and what it still needs."""
    return finish(_read(text, Request()))


def _read_problem_fields(low, request, roles, questions):
    """Keep even selectors which have no equivalent in the shipped-library GemmSpec."""
    spec = request.spec
    extra = request.problem_fields
    words = problem_words.WORDS
    for name, key in problem_words.SPEC_FLAGS.items():
        setattr(spec, name, _flag(low, words[key], name, questions))
    for name, key in problem_words.PROBLEM_FLAGS.items():
        value = _flag(low, words[key], name, questions)
        if value is not None:
            extra[name] = value
    if spec.scale_ab:
        mode = re.search(r"\b(scalar|vector)\s+(?:a/b|scal)|scal\w*\s*[=:]\s*(scalar|vector)", low)
        if mode:
            extra["scale_ab_mode"] = (mode[1] or mode[2]).title()
    swizzle = _flag(low, r"(?:pre[ -]?)?swizzl(?:ed?|ing)", "swizzle", questions)
    if swizzle is not None:
        if re.search(r"\ba\s*(?:/|and|&)\s*b\b|swizzled inputs\b", low):
            extra.update(swizzle_a=swizzle, swizzle_b=swizzle)
        elif not ("swizzle_a" in extra or "swizzle_b" in extra):
            extra["swizzle"] = swizzle
    mx = _flag(low, problem_words.MX, "mx", questions)
    extra.update(problem_words.mx_fields(low, mx))
    types = {"a": "DataTypeA", "b": "DataTypeB", "d": "DestDataType", "compute": "ComputeDataType"}
    parsed = {
        *problem_words.SPEC_FLAGS.values(),
        *problem_words.PROBLEM_FLAGS.values(),
        *(key for name, key in problem_words.MX_PARAMS.items() if name in extra),
        *(key for name, key in types.items() if name in roles),
        *(
            f"Transpose{side}"
            for side in "AB"
            if getattr(spec, f"trans_{side.lower()}") is not None
        ),
    }
    for key, pattern in words.items():
        if key not in parsed:
            value = _flag(low, pattern, key, questions)
            if value is not None:
                extra[key] = value
    # A literal API or bench selector is never a generic GEMM.
    for name, pattern in problem_words.BENCH_WORDS.items():
        if re.search(rf"\b(?:{pattern})\b", low):
            extra[name] = True
    for token in re.findall(r"\bhipblaslt_\w+|--[a-z]\w*", low):
        extra[token] = True


def _read(text, request, *, zero_shot=False):
    """Fill ``request`` with what the text states, and nothing else."""
    request.text = text
    # The bench option "scaleD" would otherwise become the English word "scaled".
    normalized = re.sub(r"\b[Ss]caleD\b", "scale_d", text)
    low = " " + normalized.lower().replace("\n", " ") + " "
    spec = request.spec
    notes = request.assumptions
    conflicts = request.questions if zero_shot else None

    for pattern, arch in DEVICE_ARCHS:
        if re.search(rf"(?<![a-z0-9]){pattern}(?![0-9])", low):
            request.arch = arch
            break
    arches = re.findall(r"(?<![a-z0-9])(gfx[0-9]{2,4}[a-z]?(?:-strict)?)(?![a-z0-9-])", low)
    if arches:
        if zero_shot and len(set(arches)) > 1:
            request.questions.append("The description names multiple targets. Which arch?")
        request.arch = arches[0]
    match = re.search(rf"{_NUM}\s*(?:cus|compute\s+units)(?![a-z])", low)
    if match:
        request.compute_units = _number(match.group(1))
        request.stated.append("compute_units")

    if re.search(r"\ball_types\s*[=:]\s*false\b", low):
        request.stated.append("all_types")
    elif _ALL_TYPES.search(low):
        request.all_types = True
    roles, free = _type_roles(low, conflicts)
    spec.a = roles.get("a") or spec.a
    spec.b = roles.get("b") or spec.b
    spec.d = roles.get("d") or spec.d
    spec.compute = roles.get("compute") or spec.compute
    if spec.a is None and roles.get("inputs"):
        spec.a = roles["inputs"]
    if spec.a is None and free:
        spec.a = free[0]
        notes.append(f"input type {TYPE_NAMES.get(free[0], free[0])}: the first type named")
    if zero_shot and set(free) - {spec.a}:
        request.questions.append(
            "Several data types have no unambiguous role. Which a_type, b_type, d_type and "
            "compute_type should the library use?"
        )

    layout = re.search(
        r"(?<![a-z0-9])(nn|nt|tn|tt)(?:\s+(?:layout|gemm|matmul|case))?(?![a-z0-9])", low
    )
    if layout and re.search(
        rf"(?<![a-z0-9]){layout.group(1)}(?:\s+(?:layout|gemm|matmul|case)|(?=[ ,.;]))", low
    ):
        spec.trans_a = layout.group(1)[0] == "t"
        spec.trans_b = layout.group(1)[1] == "t"
    for name, letter in (("trans_a", "a"), ("trans_b", "b")):
        negative = (
            rf"(?:{_NEGATION}|non)[\s-]*transpose[sd]?\s+(?:of\s+)?{letter}(?![a-z])|"
            rf"(?<![a-z]){letter}\s+(?:is\s+)?(?:not|un)[\s-]*transposed"
        )
        positive = rf"(?<![a-z]){letter}\s+(?:is\s+)?transposed|transpose[sd]?\s+(?:of\s+)?{letter}(?![a-z])"
        if re.search(negative, low):
            setattr(spec, name, False)
        elif re.search(positive, low):
            setattr(spec, name, True)

    _read_problem_fields(low, request, roles, conflicts)
    if spec.activation is not False and spec.activation_type is None:
        kinds = set(re.findall(r"(?<![a-z])(relu|gelu|swish|silu|clamp)(?![a-z])", low))
        if len(kinds) == 1:
            spec.activation_type = {"silu": "swish"}.get(*kinds, *kinds)
    source = re.search(
        r"bias[ _-]*(?:source|src|from|on)\s*(?:=|:|is)?\s*(?:matrix\s+)?([abd])(?![a-z])", low
    )
    if source:
        spec.bias_source = source.group(1)
        request.problem_fields.pop("BiasSrc", None)

    sizes = []
    for found in re.finditer(
        rf"(?<![a-z0-9]){_NUM}\s*[x×]\s*{_NUM}\s*[x×]\s*{_NUM}(?:\s*[x×]\s*{_NUM})?", low
    ):
        values = [_number(group) for group in found.groups() if group]
        sizes.append(problem(*values))
    named = {}
    for name in ("m", "n", "k"):
        found = re.search(rf"(?<![a-z0-9_]){name}\s*(?:=|:|is|of)?\s*{_NUM}(?![a-z0-9])", low)
        if found:
            named[name] = _number(found.group(1))
    batches = re.findall(
        rf"(?<![a-z])batch(?:es|[\s_-]*(?:count|size))?\s*(?:=|:|of|is)?\s*(-?){_NUM}", low
    )
    batches += re.findall(rf"(?<![a-z0-9])(-?){_NUM}\s+batches\b", low)
    try:
        counts = [_number(sign + number) for sign, number in batches]
    except (ValueError, OverflowError):
        raise ValueError(f"batch must be an integer from 1 to {MAX_BATCH}") from None
    if zero_shot and len(set(counts)) > 1:
        request.questions.append("The batch counts disagree. Which batch count?")
    batch = counts[0] if counts else None
    if len(named) == 3:
        sizes.append(problem(named["m"], named["n"], named["k"], batch or 1))
    elif zero_shot and named:
        request.questions.append(
            f"Build without fixed problems ({', '.join(named)})? The sampler chooses its own sizes."
        )
    elif batch is not None:
        sizes = [dict(size, batch=batch) if size["batch"] == 1 else size for size in sizes]
    if batch is not None:
        problem(1, 1, 1, batch)  # range check
        request.batch = batch
    if sizes:
        request.problems = sizes

    _read_targets(low, request, zero_shot=zero_shot)

    no_gpu, gpu_yes = _gpu_intent(low)
    request.no_gpu = no_gpu
    library = re.search(r"librar(?:y|ies)|coverage|every size|all sizes", low)
    if library:
        request.mode = "library"
        if gpu_yes and not no_gpu:
            request.questions.append(
                "A library build runs on the CPU only. Build the library without a GPU (mode "
                "'library'), or time kernels on your GPU for given sizes (mode 'gpu')?"
            )
    elif no_gpu and gpu_yes:
        request.questions.append(
            "The request both rules out a GPU and asks for GPU runs. Should Kintsugi run on the "
            "GPU (mode 'gpu') or on the CPU only (mode 'analytical')?"
        )
    elif (no_gpu and not zero_shot) or re.search(
        r"analytical(?:ly)?|predict(?:ed|ion)?\s+only|model\s+only", low
    ):
        request.mode = "analytical"
    elif gpu_yes or re.search(r"\bmode\s*[=:]\s*gpu\b", low):
        request.mode = "gpu"
    if no_gpu:
        notes.append("no GPU: only CPU backends")

    _read_backend(low, request)
    if request.mode == "gpu" and request.backend == "auto":
        request.backend = "gpu"
    return request


def _read_targets(low, request, *, zero_shot=False):
    """Target efficiency and its basis, time budget and kernel cap."""
    found = re.search(r"(\d+(?:\.\d+)?)\s*(?:%|percent)", low)
    if found:
        request.stated.append("target_efficiency")
        value = float(found.group(1)) / 100
        if 0 < value <= 1:
            request.target_efficiency = value
        else:
            request.questions.append(
                f"The target {found.group(1)}% is not between 0 and 100%: which target?"
            )
        after = low[found.end() : found.end() + 40]
        if re.match(
            r"\s*(?:or\s+(?:above|more|better)\s+)?of\s+(?:the\s+)?(?:roofline|peak)", after
        ):
            request.basis = "roofline"
            request.stated.append("basis")
        elif re.match(r"\s*(?:or\s+(?:above|more|better)\s+)?of\s+(?:the\s+)?best", after):
            request.basis = "pool"
            request.stated.append("basis")
    durations = list(_DURATION.finditer(low))
    if durations and (
        zero_shot
        or re.search(
            r"within|budget|in\s+under|under|at\s+most|limit|max(?:imum)?|(?<![a-z])in\s|take|spend|allow",
            low,
        )
    ):
        # Add up one run of durations ("1 hour 30 minutes", "1 hour and 30 minutes").
        total, previous = 0.0, None
        for found in durations:
            if previous is not None and not re.fullmatch(
                r"[\s,]*(?:and\s+)?", low[previous.end() : found.start()]
            ):
                break
            amount, unit = _amount(found.group(1)), found.group(2)
            total += amount * (3600 if unit.startswith("h") else 60 if unit.startswith("m") else 1)
            previous = found
        if total > 0:
            request.time_budget_s = total
            request.stated.append("time_budget_s")
        elif zero_shot:
            request.questions.append("A time_budget_s must be positive. Build without a budget?")
    found = re.search(
        rf"(?:at most|up to|max(?:imum)?(?: of)?|no more than)\s+{_NUM}\s+(?:kernels|candidates|solutions)",
        low,
    )
    if not found and zero_shot:
        # "8 kernels", "an 8-kernel library", "kernel limit of 12".
        kernels = r"(?:kernels?|candidates?|solutions?)"
        found = re.search(
            rf"(?<![a-z0-9]){_NUM}[\s-]*{kernels}(?![a-z0-9])|(?<![a-z]){kernels}[\s_-]*"
            rf"(?:cap|limit|budget|count|max(?:imum)?)\s*(?:=|:|of|is|to|at)?\s*{_NUM}(?![a-z0-9])",
            low,
        )
    if found:
        request.max_kernels = _number(next(group for group in found.groups() if group))
        request.stated.append("max_kernels")


def _read_backend(low, request):
    """The analytical backend named and not negated; a question when several are."""
    text = re.sub(
        r"\d+(?:\.\d+)?\s*(?:%|percent)\s*(?:or\s+\w+\s+)?of\s+(?:the\s+)?roofline", " ", low
    )
    named = []
    for clause in _clauses(text):
        for word, backend in (
            (r"formocast", "formocast"),
            (r"origami(?:[\s-]+(?:analytical|model))?", "origami-analytical"),
            (r"roofline", "roofline"),
        ):
            for found in re.finditer(rf"(?<![a-z]){word}(?![a-z-])", clause):
                if backend == "origami-analytical" and re.match(
                    r"\s+(?:\w+\s+)?librar", clause[found.end() :]
                ):
                    continue  # "an Origami library" names the output, not the model
                if _negated_in_clause(clause, found.start()):
                    continue
                if backend not in named:
                    named.append(backend)
    if named:
        request.stated.append("backend")
    if len(named) == 1:
        request.backend = named[0]
    elif len(named) > 1:
        request.questions.append(
            f"The request names several analytical backends ({', '.join(named)}): which one?"
        )


def finish(request):
    """List the values still assumed or missing, fill defaults, and validate the request.

    Never guesses the mode or architecture. A library build gets a 600 s budget by default and
    every request the ``pool`` basis. Raises ValueError on an unknown or out-of-range field.
    """
    request.mark_stated()
    spec = request.spec
    notes = request.assumptions
    if request.arch is None:
        request.questions.append(
            "Which GPU architecture should the kernels target (for example gfx942 for MI300X, gfx950 for MI355X)?"
        )
    if request.all_types:
        named = spec.a or spec.b
        if named is not None:
            request.questions.append(
                f"The request names {TYPE_NAMES.get(named, named)} and all data types: build "
                "that type only, or one library for every data type?"
            )
        elif request.mode not in (None, "library"):
            request.questions.append(
                f"All data types applies to a library build; mode '{request.mode}' works on "
                "one type. Which input data type, or a library build instead?"
            )
        else:
            notes.append(
                "data types: every input type the architecture's shipped logic serves, one "
                "library each"
            )
    elif spec.a is None:
        request.questions.append("Which input data type (for example bf16, fp16, fp8, fp32)?")
    if request.mode is None and not any(
        question.startswith("The request both") for question in request.questions
    ):
        request.questions.append(
            "Which mode: 'gpu' (time kernels on a GPU you have), 'analytical' (CPU only: choose "
            "kernels with an analytical model and write a logic YAML), or 'library' (CPU only: "
            "build a complete Origami library that covers many sizes)?"
        )
    if request.mode in ("gpu", "analytical") and not request.problems:
        request.questions.append("Which problem sizes (M, N, K and batch)?")
    if request.mode == "gpu" and request.no_gpu:
        request.questions.append(
            "The request rules out a GPU, but mode 'gpu' times kernels on one. Run on the GPU, "
            "or on the CPU only (mode 'analytical')?"
        )
    if request.backend == "gpu" and request.no_gpu:
        request.questions.append(
            "The request rules out a GPU but names the gpu backend: which backend?"
        )
    if request.mode == "library" and request.time_budget_s is None:
        if request.all_types:  # left unset: each data type gets the default
            notes.append("time budget: 600 seconds per data type (default)")
        else:
            notes.append("time budget: 600 seconds (default)")
            request.time_budget_s = 600.0
    goal = (
        request.mode == "library"
        and request.text
        and _PERFORMANCE_GOAL.search(request.text.lower())
    )
    if request.basis is None:
        request.basis = "pool"
        if request.mode == "library":
            notes.append("efficiency basis: the best kernel of the pool for each size (default)")
    if goal:
        notes.append(
            "performance goal: not a selection parameter. The selection target stays "
            f"{request.target_efficiency:.0%} of the {request.basis} reference; the coverage adds "
            "small and irregular sizes, and each result reports its roofline efficiency. Only a "
            "GPU measurement can show how close the library comes to peak."
        )
    resolved = spec.resolved(request.arch)
    if spec.d is None and resolved.d:
        notes.append(f"output type {TYPE_NAMES.get(resolved.d, resolved.d)}: same as the input")
    if spec.compute is None and resolved.compute:
        notes.append(
            f"compute type {TYPE_NAMES.get(resolved.compute, resolved.compute)}: the usual accumulator"
        )
    for name, label in (("trans_a", "A not transposed"), ("trans_b", "B not transposed")):
        if getattr(spec, name) is None:
            notes.append(f"{label} unless a shipped variant needs otherwise (layout not given)")
    for name in problem_words.SPEC_FLAGS:
        if getattr(spec, name) is None:
            notes.append(
                f"{name.replace('_', ' ')}: not requested; the plainest shipped variant is preferred"
            )
    if request.backend not in BACKENDS:
        raise ValueError(
            f"unknown backend {request.backend!r}; expected one of {', '.join(BACKENDS)}"
        )
    if request.mode is not None and request.mode not in MODES:
        raise ValueError(f"unknown mode {request.mode!r}; expected one of {', '.join(MODES)}")
    if request.basis not in BASES:
        raise ValueError(f"unknown basis {request.basis!r}; expected one of {', '.join(BASES)}")
    if not 0 < request.target_efficiency <= 1:
        raise ValueError("target efficiency must be in (0, 1]")
    if request.time_budget_s is not None and not 0 < request.time_budget_s <= MAX_BUDGET_S:
        raise ValueError(f"time budget must be in (0, {MAX_BUDGET_S}] seconds")
    if request.max_kernels is not None and not 0 < request.max_kernels <= 100000:
        raise ValueError("max_kernels must be a positive integer")
    if spec.activation_type is not None and spec.activation_type not in ACTIVATIONS:
        raise ValueError(f"activation_type must be one of {', '.join(ACTIVATIONS)}")
    if spec.bias_source is not None and spec.bias_source not in ("a", "b", "d"):
        raise ValueError("bias_source must be a, b or d")
    return request


BASES = ("pool", "roofline")
ACTIVATIONS = ("relu", "gelu", "swish", "clamp")
MAX_BUDGET_S = 7 * 24 * 3600.0


def from_arguments(arguments, *, zero_shot=False):
    """Structured fields override the description. Zero-shot asks about conflicts."""
    arguments = dict(arguments or {})
    text = arguments.pop("description", None)
    request = Request()
    if arguments.get("transpose"):
        layout = str(arguments.pop("transpose")).lower()
        if layout not in ("nn", "nt", "tn", "tt"):
            raise ValueError("transpose must be NN, NT, TN or TT")
        for name, op in zip(("trans_a", "trans_b"), layout):
            if arguments.setdefault(name, op == "t") != (op == "t") and zero_shot:
                request.questions.append(f"transpose conflicts with {name}. Which layout?")
    if text is not None:
        _read(text, request, zero_shot=zero_shot)
    if zero_shot:
        request.mark_stated()
        prose = request.constraints()
    for key, name in SPEC_FIELDS.items():
        if arguments.get(key) is not None:
            value = arguments[key]
            if key in TYPE_FIELDS:
                if re.match(r"mx[bf]p?\d", str(value), re.I):
                    request.problem_fields["mx"] = True
                try:
                    value = type_char(value)
                except ValueError as error:
                    raise ValueError(f"Invalid {key}. {error}") from None
            elif name in ("activation_type", "bias_source"):
                value = str(value).lower()
            elif type(value) is not bool:
                raise ValueError(f"{key} must be true or false, not {value!r}")
            setattr(request.spec, name, value)
    for name in (*problem_words.PROBLEM_FLAGS, *problem_words.MX_PARAMS):
        if name in arguments:
            value = arguments[name]
            if "scale_type" in name:
                value = problem_words.scale_code(value)
            request.problem_fields[name] = value
    if problem_words.MX_PARAMS.keys() & request.problem_fields.keys():
        request.problem_fields["mx"] = True
    if "mx" in arguments:
        if request.problem_fields.get("mx") and not arguments["mx"]:
            request.questions.append("mx=false conflicts with the MX type or scales. Which mode?")
        request.problem_fields["mx"] = arguments["mx"]
    if "batch" in arguments:
        problem(1, 1, 1, arguments["batch"])
    if "problems" in arguments:
        arguments["problems"] = problems_from(arguments["problems"])
    if arguments.get("all_types") is not None:
        if type(arguments["all_types"]) is not bool:
            raise ValueError(f"all_types must be true or false, not {arguments['all_types']!r}")
    for key in REQUEST_FIELDS:
        if arguments.get(key) is not None:
            setattr(request, key, arguments[key])
            request.stated.append(key)
    if request.arch is not None:
        request.arch = str(request.arch).lower()
    if request.compute_units is not None and (
        type(request.compute_units) is not int or not 0 < request.compute_units < 1 << 16
    ):
        raise ValueError("compute_units must be a positive integer")
    finish(request)
    if zero_shot:
        for key, value in request.constraints().items():
            if key in prose and prose[key] != value:
                request.questions.append(
                    f"{key} conflicts with the description ({value!r} and {prose[key]!r}). Which value?"
                )
    return request
