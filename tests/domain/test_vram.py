from llmperf.domain.vram import (
    ModelGeometry,
    estimate_vram,
    fits,
    geometry_from_metadata,
    gpu_weight_bytes,
)

MB = 2**20
HYBRID_META = {
    "general.architecture": "qwen35",
    "qwen35.block_count": 64,
    "qwen35.attention.head_count": 24,
    "qwen35.attention.head_count_kv": 4,
    "qwen35.embedding_length": 5120,
    "qwen35.attention.key_length": 256,
    "qwen35.attention.value_length": 256,
    "qwen35.full_attention_interval": 4,
}


def test_hybrid_interval_reduces_kv():
    geometry = geometry_from_metadata(HYBRID_META)
    assert geometry == ModelGeometry(
        n_layers=64, n_kv_heads=4, head_dim_k=256, head_dim_v=256, n_attention_layers=16
    )


def test_head_dim_falls_back_to_embedding_over_heads():
    meta = {k: v for k, v in HYBRID_META.items() if "length" not in k or "embedding" in k}
    meta.pop("qwen35.full_attention_interval")
    geometry = geometry_from_metadata(meta)
    assert geometry.head_dim_k == 5120 // 24
    assert geometry.n_attention_layers == 64


def test_per_layer_kv_heads_array():
    meta = dict(HYBRID_META, **{"qwen35.attention.head_count_kv": [0, 4, 0, 8]})
    meta.pop("qwen35.full_attention_interval")
    geometry = geometry_from_metadata(meta)
    assert geometry.n_kv_heads == 8
    assert geometry.n_attention_layers == 2


def test_kv_size_q4_vs_q8():
    geometry = geometry_from_metadata(HYBRID_META)
    q4 = estimate_vram(geometry, 6870 * MB, 600 * MB, 16384, "q4_0", "q4_0", mmproj_on_gpu=False)
    q8 = estimate_vram(geometry, 6870 * MB, 600 * MB, 16384, "q8_0", "q8_0", mmproj_on_gpu=False)
    assert q4.kv_mb == 288
    assert q8.kv_mb == 544
    assert q4.mmproj_mb == 0
    assert q4.total_mb == 6870 + 288 + 512


def test_mmproj_counted_when_on_gpu():
    geometry = geometry_from_metadata(HYBRID_META)
    estimate = estimate_vram(geometry, 6870 * MB, 600 * MB, 16384, "q4_0", "q4_0", True)
    assert estimate.mmproj_mb == 600


def test_fits_respects_headroom():
    geometry = geometry_from_metadata(HYBRID_META)
    estimate = estimate_vram(geometry, 6870 * MB, 0, 16384, "q4_0", "q4_0", False)
    assert fits(estimate, total_mb=16311, other_used_mb=0)
    assert not fits(estimate, total_mb=8192, other_used_mb=500)


def test_experts_kept_on_cpu_reduce_gpu_weights_only_for_moe():
    moe = ModelGeometry(48, 4, 128, 128, 48, n_experts=128)
    dense = ModelGeometry(48, 4, 128, 128, 48)
    size = 17_000_000_000
    assert gpu_weight_bytes(size, moe, 0) == size
    assert gpu_weight_bytes(size, dense, 24) == size
    half = gpu_weight_bytes(size, moe, 24)
    assert size * 0.5 < half < size * 0.6
    assert gpu_weight_bytes(size, moe, 999) == gpu_weight_bytes(size, moe, 48)


def test_expert_count_is_read_from_metadata():
    meta = (
        {**HYBRID_META, "qwen35.expert_count": 128} if "qwen35.block_count" in HYBRID_META else None
    )
    if meta is None:
        arch = HYBRID_META["general.architecture"]
        meta = {**HYBRID_META, f"{arch}.expert_count": 128}
    assert geometry_from_metadata(meta).n_experts == 128
