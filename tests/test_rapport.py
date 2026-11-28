"""Tests voor het samenvatten van overgeslagen stukjes in het rapport."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import convert as h  # noqa: E402


def test_gelijke_redenen_samengevat():
    overgeslagen = [(10, "cilinder A"), (8, "cilinder A"), (5, "boog B")]
    regels = h.vat_samen(overgeslagen)
    assert regels == [
        "niet omgezet: 2× cilinder A (18 driehoekjes)",
        "niet omgezet: boog B (5 driehoekjes)",
    ]


def test_niets_overgeslagen():
    assert h.vat_samen([]) == []
