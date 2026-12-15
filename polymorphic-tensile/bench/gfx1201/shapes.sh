# Shared shape table for gfx1201 baseline scripts. Sourced by run_baseline.sh / determinism.sh.
#
# Each entry: "name:K:N" where
#   K = input/hidden feature dim (contraction dim)
#   N = output feature dim
# M (token count) is swept separately by the caller.
#
# Dimensions are the published config.json hidden_size / intermediate_size / num_attention_heads /
# num_key_value_heads for each model (Meta Llama 3 8B/70B, Qwen2.5 7B); not re-derived here.
#   llama3-8b:  hidden=4096,  n_heads=32, n_kv_heads=8,  head_dim=128, intermediate=14336
#   llama3-70b: hidden=8192,  n_heads=64, n_kv_heads=8,  head_dim=128, intermediate=28672
#   qwen2.5-7b: hidden=3584,  n_heads=28, n_kv_heads=4,  head_dim=128, intermediate=18944
# QKV/O/gate+up/down projections follow standard decoder-block shapes:
#   q:        [hidden, n_heads*head_dim]
#   kv:       [hidden, n_kv_heads*head_dim]      (GQA: smaller than q)
#   o:        [n_heads*head_dim, hidden]
#   gate_up:  [hidden, intermediate]              (one of gate_proj/up_proj; same shape)
#   down:     [intermediate, hidden]

SHAPES=(
  "llama3-8b-q:4096:4096"
  "llama3-8b-kv:4096:1024"
  "llama3-8b-o:4096:4096"
  "llama3-8b-gateup:4096:14336"
  "llama3-8b-down:14336:4096"
  "llama3-70b-q:8192:8192"
  "llama3-70b-kv:8192:1024"
  "llama3-70b-o:8192:8192"
  "llama3-70b-gateup:8192:28672"
  "llama3-70b-down:28672:8192"
  "qwen2.5-7b-gateup:3584:18944"
  "qwen2.5-7b-down:18944:3584"
  "square-4096:4096:4096"
  "square-8192:8192:8192"
)

M_SET=(1 16 128 512 2048 8192)
