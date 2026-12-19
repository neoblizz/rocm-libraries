# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Small, synthetic planner and scorer documents for CPU tests."""

from tensilelite.Kintsugi.parameters import tunable_parameters

from ..schema import edit_id, encode, sha256
from ..scoring import ORIGAMI_INPUT

LOGIC = b"Example logic\n"
DIRECTIONAL = next(item for item in tunable_parameters().values() if item.directional)
NON_DIRECTIONAL = next(item for item in tunable_parameters().values() if not item.directional)


def source():
    return dict(
        logic_file="fixtures/logic.yaml",
        logic_sha256=sha256(LOGIC),
        tensilelite_git="b" * 40,
        tensilelite_dirty=False,
        library_type="Equality",
        legality_scope="generator_only",
        edit_id_scheme="logic-row-v1",
    )


def edit(index=0, *, parameter=DIRECTIONAL, before=None, after=None, rows=16, **changes):
    before = parameter.alternative if before is None else before
    after = parameter.neutral if after is None else after
    proposal = dict(
        exact_index=index,
        solution_index=index,
        solution_id="0uExample",
        solution_name="incumbent",
        kernel_name="kernel",
        problem=dict(m=rows, n=64, k=1024, batch=1),
        param=parameter.name,
        direction=parameter.direction(before, after),
        legal=True,
        reject_reasons=[],
        derived_changes={},
        runtime_expressible=True,
        code_object_sha256=None,
        active_signature="a" * 64,
        **{"from": before, "to": after},
    )
    proposal.update(changes)
    return dict(proposal, id=edit_id(proposal, source()))


def candidates(*edits):
    return dict(
        schema="kintsugi.candidates/1",
        arch="gfx1201",
        compute_units=None,
        problem_type=dict(
            DataType="H", DestDataType="H", ComputeDataType="S", TransposeA=False, TransposeB=False
        ),
        source=source(),
        edits=list(edits),
        unresolved=[],
        equivalence=[],
    )


def predictions(plan):
    backend = "origami-analytical"
    return dict(
        schema="kintsugi.predictions/1",
        plan_sha256=sha256(encode(plan)),
        provenance=dict(
            input_sha256=sha256(encode(dict(plan, schema=ORIGAMI_INPUT))),
            logic_sha256=plan["source"]["logic_sha256"],
            tensilelite_git=plan["source"]["tensilelite_git"],
            edit_id_scheme=plan["source"]["edit_id_scheme"],
            hardware={"arch": plan["arch"]},
            requested_backends=[backend],
            origami_source_hash="sha256:" + "a" * 64,
            scorer_source_hash="sha256:" + "b" * 64,
        ),
        backends={backend: dict(kind="analytical", eval_ms_median=0.01, accuracy_ref="fixture")},
        predictions=[
            dict(
                edit_id=proposal["id"],
                backend=backend,
                base_us=10,
                edit_us=11,
                predicted_delta_pct=10,
                status="ok",
                detail="",
            )
            for proposal in plan["edits"]
        ],
    )
