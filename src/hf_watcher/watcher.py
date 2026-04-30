"""HuggingFace API wrapper for model monitoring."""

import httpx
from typing import Optional
from datetime import datetime, timezone

HF_API = "https://huggingface.co/api/models"


def fetch_org_models(org: str, timeout: int = 30) -> list[dict] | None:
    """Fetch all models for an org, sorted by lastModified descending."""
    url = f"{HF_API}?author={org}&sort=lastModified&direction=-1&limit=100"
    try:
        with httpx.Client(timeout=timeout, follow_redirects=True) as client:
            resp = client.get(url)
            resp.raise_for_status()
            return resp.json()
    except Exception as e:
        return None


def fetch_model_detail(model_id: str, timeout: int = 15) -> dict | None:
    """Fetch single model metadata."""
    try:
        with httpx.Client(timeout=timeout, follow_redirects=True) as client:
            resp = client.get(f"{HF_API}/{model_id}")
            resp.raise_for_status()
            return resp.json()
    except Exception:
        return None


def extract_org_slug(model: dict) -> str:
    """Extract org slug from model ID."""
    return model.get("modelId", "").split("/")[0]


def model_summary(model: dict) -> dict:
    """Extract a concise summary from a HF model entry."""
    mid = model.get("modelId", "")
    return {
        "id": mid,
        "name": mid.split("/")[-1],
        "pipeline": model.get("pipeline_tag", ""),
        "likes": model.get("likes", 0),
        "downloads": model.get("downloads", 0),
        "updated": model.get("lastModified", ""),
        "tags": model.get("tags", [])[:5],
    }


def is_monitorable(model: dict) -> bool:
    """Filter out noisy models (quantized, embedding, etc)."""
    mid = model.get("modelId", "").lower()
    tag = model.get("pipeline_tag", "") or ""
    # Skip quantized variants
    for skip in ("-gguf", "-gptq", "-awq", "-fp8", "q4_", "q8_", "int4", "int8"):
        if skip in mid:
            return False
    # Skip non-generative pipelines
    skip_tags = {
        "text-embedding", "sentence-similarity", "image-embedding",
        "feature-extraction", "text-to-image", "image-to-text",
        "image-classification", "object-detection", "audio-classification",
        "automatic-speech-recognition", "text-to-speech", "text-to-audio",
        "fill-mask", "token-classification", "zero-shot-classification",
    }
    if tag in skip_tags:
        return False
    # Skip datasets, spaces, papers
    if model.get("type") in ("dataset", "space", "paper"):
        return False
    return True
