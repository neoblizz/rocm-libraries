.. meta::
   :description: How to use Kintsugi to measure and apply parameter edits to the kernels hipBLASLt selects
   :keywords: hipBLASLt, ROCm, library, API, tuning, GEMM, Kintsugi, overlay, kernel, MCP

.. _how-to-use-kintsugi:

*****************************
Using Kintsugi with hipBLASLt
*****************************

Kintsugi is a hipBLASLt utility that proposes one-parameter changes to the kernel hipBLASLt already
selects for a GEMM. A change the runtime can apply at launch is measured on a GPU against the
unchanged kernel, and a change to the kernel itself is checked by the TensileLite generator and
written as a patch to a logic file.

Kintsugi is in ``projects/hipblaslt/utilities/kintsugi`` of the repository. This page shows its main
tasks. `Finding the full documentation`_ says where the rest is.

Prerequisites
=============

From the root of a source checkout, enter the utilities directory and put TensileLite on
``PYTHONPATH``. Run the other commands on this page from that directory.

.. code-block:: bash

   cd projects/hipblaslt/utilities
   export PYTHONPATH="$PWD/../tensilelite${PYTHONPATH:+:$PYTHONPATH}"

The benchmarks package installs the same program as ``hipblaslt-kintsugi``, but planning needs a
source checkout.

What else a command needs depends on what it does.

* Python 3.10 or later is enough to draw a saved report as an optimization graph.
* Planning edits for a logic file also needs PyYAML, a ROCm compiler and a built ``rocisa`` module on
  ``PYTHONPATH``. ``invoke build`` builds ``rocisa`` in
  ``projects/hipblaslt/build/release/tensilelite/rocisa``, which is the directory to add. See
  :doc:`Build from source <../install/building-installing-hipblaslt>`.
* ``run`` and the forecasts of ``structure`` need ``origami-score``, the JSON adapter of Origami, on
  ``PATH`` or named by the ``KINTSUGI_SCORER`` environment variable. ``shared/origami/README.md`` in
  the repository says how to build it.
* A measurement needs an idle GPU that matches the logic file and a ``hipblaslt-bench`` build.

The examples use one logic file of the source tree. Kintsugi plans edits only for the exact-size
rows of a logic file, such as the rows of an ``Equality`` library.

.. code-block:: bash

   root=../library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full
   logic=$root/aquavanjaram/gfx942/Equality/aquavanjaram_Cijk_Ailk_Bljk_BBS_BH_Bias_UserArgs.yaml

Measuring a runtime edit
========================

A runtime edit is a launch override of the installed kernel on one exact-size row. Nothing is
recompiled. The parameters a runtime edit can change are listed in
``projects/hipblaslt/tensilelite/tensilelite/Kintsugi/tunable_parameters.json``.

``run`` plans the edits with TensileLite, forecasts each one with Origami, measures the queued
edits and exports the measured wins. A forecast does not decide whether an edit is measured or
exported.

To measure one edit, follow these steps.

#. Preview the edit on the CPU. ``--edit`` names the row and the parameter, and ``--target`` picks
   the value. A preview uses example timings and never writes an overlay.

   .. code-block:: bash

      python3 -m kintsugi run --logic "$logic" --edit 0:GlobalSplitU --target GlobalSplitU=4 \
        --dry-run --output edit.json

#. Measure the edit. Drop ``--dry-run`` and name the ``hipblaslt-bench`` build, a directory for
   receipts and an overlay file that does not exist yet.

   .. code-block:: bash

      python3 -m kintsugi run --logic "$logic" --edit 0:GlobalSplitU --target GlobalSplitU=4 \
        --bench ../build/release/clients/hipblaslt-bench --receipts receipts \
        --output measured.json --overlay wins.csv

   Kintsugi times the unchanged kernel and the edited kernel in alternation. The edit is a win only
   when every launch reports stable timing, neither series spreads more than the limit, the median
   gain is above the noise floor and the log speedup is above the combined spread. A known bitwise
   failure prevents the export. ``wins.csv`` is written only if the edit wins, and Kintsugi never
   replaces an existing overlay. An overlay keeps one win per problem key, and overrides are never
   combined. To resume an interrupted measurement, repeat the command with the same receipts
   directory. Run one Kintsugi job per GPU on a quiet machine.

#. If the measurement wrote ``wins.csv``, replay it in your application. See
   `Using a Kintsugi overlay`_. If it did not, ``measured.json`` says why.

Without ``--edit``, ``run`` plans the whole logic file and measures the edits it queues.

.. _kintsugi-overlay:

Using a Kintsugi overlay
========================

The overlay is the CSV file that ``run`` writes with ``--overlay``. Each of its rows is a runtime
tuning cache row with one measured edit added, so hipBLASLt replays the file in ``cache`` mode. For
how ``cache`` mode works, see
:doc:`Use hipBLASLt offline tuning <how-to-use-hipblaslt-offline-tuning>`. The edits are applied
only when ``HIPBLASLT_TUNING_OVERLAY`` is ``1``.

Set all three variables before the first hipBLASLt call, with the same hipBLASLt build and device
class the edit was measured on.

.. code-block:: bash

   export HIPBLASLT_TUNING_MODE=cache
   export HIPBLASLT_TUNING_CACHE_PATH="$PWD/wins.csv"
   export HIPBLASLT_TUNING_OVERLAY=1
   ./your_application

Only a single GEMM of the C++ extension API can apply an edit. See :ref:`ext-reference`.
``algoGetHeuristic`` approves an edit for one GEMM instance, problem and solution. ``initialize`` on
that instance then launches that solution with the edit for that problem, whichever call returned
the algorithm, unless the caller passes a ``GemmTuning``. Allocate the ``workspaceSize`` the
heuristic returns, set it with ``setMaxWorkspaceBytes``, and pass the workspace to ``initialize``.
That workspace covers both the edited and the original kernel. The C API and grouped GEMM do not
apply edits.

hipBLASLt applies an edit only where the call matches the measurement. The problem key, build stamp,
solution index, kernel name and solution UID must match. The call must also be the request that was
measured, which has ``alpha = 1`` and ``beta = 0`` as host scalars of a real FP32 or FP16 compute
type and stores ``C`` and ``D`` in the same buffer. If any check fails, including the row's checksum, its measured gain, parameter
support and the available workspace, ordinary cache replay continues without the edit. Unset
``HIPBLASLT_TUNING_OVERLAY`` to use the same file without parameter changes.

For the values each variable accepts, see :ref:`environment-variables`.

Confirming that an edit ran
---------------------------

In ``cache`` mode hipBLASLt prints one line that names the mode and what it loaded, and a summary
when the process exits. With the overlay enabled, both lines also report ``overlay_loaded``, the
number of distinct cache entries with a valid edit. The summary adds ``overlay_launches``, the
number of successful GEMM submissions that used an edit. Repeated launches count separately, and a
cache hit alone does not count as an edited launch. To confirm that an edit ran, check
``overlay_launches`` in the summary of your application. Both lines are described in
:doc:`Use hipBLASLt offline tuning <how-to-use-hipblaslt-offline-tuning>`.

``hipblaslt-bench`` passes explicit tuning to every GEMM it initializes itself, even when all
settings are zero, so it does not apply an overlay. The exception is a run with ``--partitions N``
and the default ``--algo_method heuristic``. Such a run asks only its first partition for a
heuristic and initializes every partition without explicit tuning, so the first partition can
launch with an edit and the others cannot.

Trying a structural edit
========================

A structural edit changes kernel state that is stored in the logic file, so it needs a rebuild.
``structure`` tries the values next to each stored value and records which ones the TensileLite
generator accepts. ``patch`` checks one edit and writes it as a diff. The last two commands apply
the diff and rebuild the library, which needs a ROCm build environment.

.. code-block:: bash

   python3 -m kintsugi structure --logic "$logic" --output structure.json
   python3 -m kintsugi patch --logic "$logic" --solution 0 --set 'MIWaveTile=[2,8]' --diff ../../../edit.patch
   (cd ../../.. && git apply edit.patch)   # the diff names paths from the repository root
   (cd .. && invoke build -ca gfx942 -f 'gfx942/Equality/*')

``patch`` refuses an edit that the generator refuses, prints the generator's reason and never writes
an invalid file. Apply the diff only if ``patch`` succeeded, and rebuild only after ``git apply``
succeeded. The edited solution gets a different ``SolutionUID``, so an overlay row measured on
the original kernel does not match it.

A legal edit means that TensileLite derives the kernel. It does not mean that the kernel assembles,
computes correctly or runs faster. Rebuild, run the hipBLASLt tests and time the kernel with
``hipblaslt-bench`` on its exact-size rows before you keep the patch. ``run`` never queues or
measures a structural edit and never adds one to an overlay.

Exploring the parameter space
=============================

The parameter space of a logic file is every field TensileLite knows, with each stored kernel as one
line through one value per field. ``space export`` writes it as one offline HTML page. It needs the
generator's loader and no scorer or GPU.

.. code-block:: bash

   python3 -m kintsugi space export --logic "$logic" --output space.html

Open ``space.html`` in a browser. Pick a kernel to see every field it binds, and click a value to
keep only the kernels that bind it.

To ask the generator about one value for one kernel, use ``space why``. It prints the state of the
request, such as accepted or refused, with the generator's message.

.. code-block:: bash

   python3 -m kintsugi space why --logic "$logic" --slot 0 --set PrefetchGlobalRead=3

Reading the optimization graph
==============================

The optimization graph shows why each edit was proposed, what stopped it, what a model forecast and
what was measured. ``run`` writes it as one offline HTML page with ``--html``.

.. code-block:: bash

   python3 -m kintsugi run --logic "$logic" --dry-run --output preview.json --html preview.html

``preview.html`` holds the planned runtime edits with their forecasts and example timings, beside
every structural value TensileLite accepts or refuses.

``visualize`` draws the graph of a saved report, and ``graph`` writes the same graph as JSON. With
only a report they need no GPU, compiler or scorer. The report in this example is in the source
tree.

.. code-block:: bash

   python3 -m kintsugi visualize --report kintsugi/tests/fixtures/viz/example.json --output example.html
   python3 -m kintsugi graph --report kintsugi/tests/fixtures/viz/example.json --output example.json

Serving an agent
================

``mcp`` serves the Kintsugi advisor to an agent over the
`Model Context Protocol <https://modelcontextprotocol.io>`_ on stdin and stdout. The advisor finds
the logic files and kernels for a problem type, ranks them and writes a logic file.

Register the server with your client. Replace ``<work directory>`` with the directory for the
server's jobs and output, and ``<checkout>`` with the path of the source checkout.

.. code-block:: json

   {
     "mcpServers": {
       "kintsugi": {
         "command": "python3",
         "args": ["-P", "-m", "kintsugi.mcp", "--work-dir", "<work directory>"],
         "env": {"PYTHONPATH": "<checkout>/projects/hipblaslt/utilities:<checkout>/projects/hipblaslt/tensilelite"}
       }
     }
   }

``-P`` needs Python 3.11 or later. Drop it on Python 3.10. The server gets only the ``PYTHONPATH``
of this entry, so add the directory of the built ``rocisa`` module to it if planning needs one.

Then ask the agent in your own words, for example to find the fastest kernel for an FP16 GEMM with
M = N = K = 4096 on gfx942. When a request does not say which mode applies, the agent asks.

The server has three modes. ``gpu`` times kernels and runtime edits with ``hipblaslt-bench``.
``analytical`` ranks kernels with a model on the CPU. ``library`` chooses the kernels of an Origami
library on the CPU. Each mode writes a logic file of the kernels it chose. A logic file is not a
compiled library, so rebuild hipBLASLt with it and time it.

A server started with ``--no-existing-logic`` builds zero-shot libraries. Such a build runs on the
CPU and reads no existing logic file. TensileLite generates the candidate kernels, and a performance
model chooses among them.

Finding the full documentation
==============================

The full documentation is a set of Markdown pages in the repository, under
``projects/hipblaslt/utilities/kintsugi/docs/``. Start with ``index.md`` in that directory. It lists
every page with a one-line summary.

The pages cover each task on this page in full, the TensileLite side of Kintsugi, zero-shot library
builds and how to generate the API reference.
