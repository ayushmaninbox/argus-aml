"""Data ingestion layer — loading, cleaning, and sampling the IBM AML dataset."""

from .loader import load_data, sample_data

__all__ = ["load_data", "sample_data"]
