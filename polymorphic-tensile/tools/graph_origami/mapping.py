"""Usage: tools/origami_eval.py mapping [--write]. Inventory both layers of the frozen graph."""

from graph_origami.evidence import BASE, GRAPH, OUT, encode, parse, publish, require, sha, verified


PARAMETERS = 'graph/param-graph.json'
GEMM = 'shared/origami/src/origami/gemm.cpp:'
STREAM = 'shared/origami/src/origami/streamk.cpp:'
TYPES = 'shared/origami/include/origami/types.hpp:'


def fields():
    records = []

    def add(group, sources, targets, status, at, note='', *, names='', nodes=()):
        records.append(dict(origin=group, source=sources.split(), fields=targets.split(), stock=status,
                            parameters=names.split(), nodes=list(nodes), at=at, note=note))

    add('cell', 'M N K batch', 'problem.size problem.batch', 'read', GEMM + 'context_t::context_t',
        'Direct GEMM axes. The local TN convention labels M=N_out and N=tokens; no transposition of sizes.',
        nodes=('N_out', 'tokens', 'Ksize'))
    add('cell', 'arch', 'arch hardware.N_CU hardware.L2_capacity hardware.compute_clock_khz', 'read',
        'shared/origami/src/origami/hardware.cpp:hardware_t::get_hardware_for_arch',
        'Architecture enum and complete profile, not device discovery. Constants: graph/origami/constants.json.',
        nodes=('arch', 'cu_count', 'archCaps.CUCount'))
    add('profile', 'lds_capacity rf_capacity', 'hardware.lds_capacity hardware.rf_capacity', 'profile',
        'shared/origami/src/origami/hardware.cpp:hardware_t::hardware_t', 'Profile inputs, not inferred occupancy.')
    add('cell', 'transA transB', 'problem.a_transpose problem.b_transpose', 'read',
        GEMM + 'compute_local_read_latency', 'N/T, validated against the incumbent.', names='ProblemType')
    add('kernel', 'types.a types.b types.d types.mi',
        'problem.a_dtype problem.b_dtype problem.d_dtype problem.mi_dtype', 'read',
        GEMM + 'context_t::context_t,compute_mt_compute_latency',
        'Preserve enum (including FNUZ), not just byte width. MI uses compute input A or XFloat32.',
        names='ProblemType', nodes=('dtype_bpe',))
    add('kernel', 'types.c', 'problem.c_dtype', 'supplied', GEMM + 'context_t::context_t',
        'No separate C cost on this path.', names='ProblemType')
    add('cell', 'uso', 'problem.uniform_summation_order', 'conditional', GEMM + 'compute_launch_parameters',
        'Boolean only, affects static SK uniform grid, not the DP K start. Modes stay distinct in closure.',
        nodes=('USO',))
    add('policy', 'full_device no_contention', 'problem.num_cus problem.contention_unknown', 'conditional',
        STREAM + 'select_hybrid_mode', '0 (all CUs), false. No contention inference.')
    add('cell', 'MT0 MT1 DU', 'config.mt', 'read', GEMM + 'compute_mt_compute_latency',
        'M,N,K tile, K=DepthU. Geometry frozen within the edit.', names='MacroTile MacroTile0 MacroTile1 DepthU')
    add('size', 'matrixInstruction', 'config.mi', 'read', GEMM + 'compute_mt_compute_latency',
        'First three dimensions. All zero maps to [1,1,64] per makeOrigamiConfig.', names='MatrixInstruction')
    add('cell', 'occupancy', 'config.occupancy', 'read', GEMM + '2743,3485',
        'Explicit occupancy else max(CUOccupancy,1), flag the floor.', names='CUOccupancy', nodes=('occupancy',))
    add('cell', 'TPS WA', 'config.stream_k', 'read', GEMM + 'compute_launch_parameters',
        'DP=0; executed static=3, queue=4, hybrid=5. Stock derives its own grid and reduction.',
        names='TileProcessingStrategy StreamK WorkAssignment', nodes=('StreamK', 'StreamKDynamicQueue'))
    add('cell', 'ws_bpe', 'config.workspace_size_per_elem_c', 'conditional', STREAM + 'select_grid_size',
        'Partial bytes per element; no inference of available memory.', names='_WorkspaceSizePerElemC')
    add('policy', 'unbounded', 'config.workspace_size', 'conditional', STREAM + 'select_grid_size',
        'UINT64_MAX. Not a device workspace or permission to launch.')
    add('size', 'WaveGroup LocalSplitU WavefrontSize',
        'tensile.wave_group_m tensile.wave_group_n tensile.local_split_u tensile.wavefront_size', 'read',
        GEMM + 'kernel_wavefront_size,compute_local_read_latency,compute_lsu_reduction_latency',
        'Use the derived MI wave group, not the three thread-group dimensions.',
        names='MIWaveGroup LocalSplitU WavefrontSize')
    add('size', 'VectorWidthA VectorWidthB DirectToVgprA DirectToVgprB UnrollMajorLDSA UnrollMajorLDSB enableLDSTrA enableLDSTrB',
        'config.vector_width_a config.vector_width_b tensile.direct_to_vgpr_a tensile.direct_to_vgpr_b '
        'tensile.unroll_major_lds_a tensile.unroll_major_lds_b tensile.lds_transpose_read_a tensile.lds_transpose_read_b',
        'read', GEMM + 'compute_local_read_latency', 'VectorWidth is not GlobalReadVectorWidth.',
        names='VectorWidthA VectorWidthB DirectToVgprA DirectToVgprB UnrollMajorLDSA UnrollMajorLDSB enableLDSTrA enableLDSTrB')
    add('size', 'gwvwD SourceSwap', 'config.gwvw_d tensile.source_swap', 'read',
        GEMM + 'compute_epilogue_latency', names='StoreVectorWidth SourceSwap')
    add('cell', 'PGR', 'tensile.prefetch_global_read', 'read', GEMM + '2887,2934,3010',
        'Also enters effective stagger in the graph.', names='PrefetchGlobalRead')
    add('size', 'OneLDSBuffer', 'tensile.one_lds_buffer', 'read', GEMM + '3044', names='1LDSBuffer')
    add('size', 'hasTemporalHint temporalHintA temporalHintB nonTemporalA nonTemporalB',
        'config.cache_hints_a config.cache_hints_b', 'read', GEMM + '1724,2089',
        '1 or 3 maps to 4 for A/B when temporal hints are present, else legacy hint.',
        names='_HasTemporalHint TemporalHintA TemporalHintB NonTemporalA NonTemporalB',
        nodes=('NonTemporal* / cache hints',))
    add('size', 'clusterDim', 'config.cluster_dim', 'conditional', TYPES + 'config_t::is_valid',
        'Positive dimensions required. Only unit clusters represented here.', names='ClusterDim')
    add('cell', 'GSU GA GSUC GSUWGMRR DU', 'tensile.global_split_u tensile.global_accumulation '
        'tensile.global_split_u_coalesced tensile.global_split_u_wgm_round_robin tensile.depth_u',
        'supplied', GEMM + 'compute_formocast_latency,compute_launch_parameters',
        'Not DP split inputs to estimation; DU separately read through mt.k. PartialsBuffer=4.',
        names='GlobalSplitU _GlobalAccumulation GlobalSplitUCoalesced GlobalSplitUWorkGroupMappingRoundRobin DepthU',
        nodes=('GlobalSplitU', 'GlobalSplitUCoalesced', 'SummationSplit'))
    add('cell+size', 'WGM workGroupMappingXCC workGroupMappingXCCGroup',
        'config.workgroup_mapping tensile.workgroup_mapping_xcc tensile.workgroup_mapping_xcc_group',
        'supplied', GEMM + 'predict_workgroup_mapping', 'Stock estimates a traversal on these architectures.',
        names='WorkGroupMapping WorkGroupMappingXCC WorkGroupMappingXCCGroup')
    add('size', 'grvwA grvwB customMainLoopScheduling waveNum',
        'config.grvw_a config.grvw_b config.hand_optimized_main_loop tensile.wave_num', 'supplied',
        GEMM + 'compute_total_latency,compute_formocast_latency', 'Not the local vector-width term.',
        names='GlobalReadVectorWidthA GlobalReadVectorWidthB UseCustomMainLoopSchedule NumWaves',
        nodes=('GlobalReadVectorWidth',))
    add('size', 'BufferLoad BufferStore DirectToLdsA DirectToLdsB PrefetchGL2 PrefetchLocalRead HalfPLR',
        'tensile.buffer_load tensile.buffer_store tensile.direct_to_lds_a tensile.direct_to_lds_b '
        'tensile.prefetch_gl2 tensile.prefetch_local_read tensile.half_plr', 'supplied',
        TYPES + 'tensile_params_t', 'Buffers checked against native defaults, others assigned.',
        names='BufferLoad BufferStore DirectToLdsA DirectToLdsB PrefetchGL2 PrefetchLocalRead HalfPLR')
    add('kernel', 'swizzleA swizzleB', 'tensile.swizzle_a tensile.swizzle_b', 'supplied',
        GEMM + 'compute_formocast_latency', 'ProblemType.SwizzleTensorA/B; not traversal order.')
    add('size', 'TDMInst TDMFuse useSubtileImpl Multicast adaptiveGemm temporalHintA temporalHintB temporalHintD NonTemporalD',
        'tensile.tdm_inst tensile.tdm_fuse config.subtile tensile.multicast tensile.adaptive_gemm '
        'tensile.temporal_hint_a tensile.temporal_hint_b tensile.temporal_hint_d config.cache_hints_d',
        'supplied', GEMM + 'load_temporal_hint,compute_memory_latency_cdna5,compute_epilogue_latency_cdna5',
        'No gfx1250 panel. A/B also pass through cacheHint conversion.',
        names='TDMInst TDMFuse UseSubtileImpl Multicast AdaptiveGemm TemporalHintA TemporalHintB TemporalHintD NonTemporalD')
    add('closure', 'SU shift mapping SU_eff_override', '', 'not_bound', TYPES + 'staggerU_t,config_t',
        'Preserve resolved start count, mapping and shift on the graph, not in problem_t/config_t.',
        names='StaggerU StaggerUMapping _staggerStrideShift StaggerUStride',
        nodes=('StaggerU', 'StaggerUMapping', 'strideShift', 'SU_eff'))
    add('closure', 'layoutA layoutB KRing', '', 'not_bound', GEMM + 'compute_memory_latency',
        'No strip, panel gap, K-ring or packing cost input.', nodes=('StripA', 'PanelPitchA', 'PanelPitchB', 'KRing'))
    add('closure', 'WQS queue_grid queue_parts sk_grid planned_grid planned_reduction', '', 'not_bound',
        GEMM + 'compute_launch_parameters', 'Retained for launch audit, not passed as a stock override.',
        names='WorkQueueStealing StreamKWorkStealing', nodes=('WorkQueueStealing',))
    return records


def inventory(all_keys, records, name):
    mapping = {key for record in records for key in record[name]}
    reads = {key for record in records if record['stock'] in ('read', 'conditional') for key in record[name]}
    require(mapping <= all_keys, f'unknown {name}: {mapping - all_keys}')
    return dict(total=len(all_keys), read_or_conditional=sorted(reads),
                supplied_or_closure_only=sorted(mapping - reads), no_direct_binding=sorted(all_keys - mapping),
                not_consumed=sorted(all_keys - reads))


def build():
    graph, parameters = verified(GRAPH), verified(PARAMETERS)
    records = fields()
    return dict(schema='graph-origami/mapping/1', revision=BASE, stock='compute_total_latency/estimation',
                architectures=['gfx1201', 'gfx942', 'gfx950'],
                occupancy_units=dict(
                    at='projects/hipblaslt/tensilelite/tensilelite/KernelWriterAssembly.py:getOccupancy',
                    stock='Keep N_CU and CUOccupancy inputs unchanged.',
                    traversal='min(workers, scheduling_units * max(CUOccupancy, 1)); metadata, not measured residency',
                    gfx1201='32 WGPs (64 physical CUs divided by two); workgroups per WGP',
                    gfx942='304 CUs; workgroups per CU', gfx950='256 CUs; workgroups per CU'),
                inputs={GRAPH: sha(graph), PARAMETERS: sha(parameters)},
                source=['tools/graph_origami/panel.py:local_kernel,logic_kernel',
                        'tools/graph_origami/backend.py:bind,close,resolved_stagger,arguments,native',
                        'projects/hipblaslt/tensilelite/include/Tensile/UtilsOrigami.hpp:makeOrigamiConfig',
                        'shared/origami/include/origami/hardware.hpp:hardware_t::is_cdna5'],
                semantics=dict(read='Estimator reads this field; sensitivity is not guaranteed.',
                               conditional='Only a gate or a particular execution path reads it.',
                               supplied='Assigned or checked but no direct cost read on these paths.',
                               not_bound='Retained as graph state, not a native stock input.',
                               profile='Hardware constructor input only; see constants.json.',
                               not_consumed='No direct stock input read from this graph key. Does not exclude indirect derivation.'),
                fields=records,
                parameters=inventory(set(parse(parameters)['nodes']), records, 'parameters'),
                nodes=inventory({node['id'] for node in parse(graph)['nodes']}, records, 'nodes'))


def mapping(write):
    output = build()
    publish(OUT / 'mapping.json', encode(output), write)
    for label in ('parameters', 'nodes'):
        group = output[label]
        print(label, group['total'], 'not directly consumed:', len(group['not_consumed']))
