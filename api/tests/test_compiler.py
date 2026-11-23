"""The compiler keeps only cited items with valid expressions (no LLM or database needed)."""
from app.specs import compiler
from app.specs.models import Metric, Rule, SlabRow, SlabTable


def rule(rule_id: str, chunk: str, condition: str = "a >= 1") -> Rule:
    return Rule(source_chunk_id=chunk, rule_id=rule_id, text=rule_id, condition=condition, outcome="Fail",
                waivable=False)


def test_drops_items_without_source_chunk_id():
    dropped: list[str] = []
    items = [rule("R1", "P01-0001"), rule("R2", ""), rule("R3", "   "), rule("R4", "P99-0001")]
    kept = compiler.keep_cited(items, {"P01-0001"}, "rule", dropped)
    assert [r.rule_id for r in kept] == ["R1"]
    assert len(dropped) == 3


def test_drops_invalid_expressions():
    dropped: list[str] = []
    items = [rule("R1", "c", "a >= 1"), rule("R2", "c", "__import__('os')"), rule("R3", "c", "a ** 2 > 1"),
             rule("R4", "c", "slab('nope', a) > 1")]
    kept = compiler.keep_valid(items, "condition", "rule", dropped, slab_tables={"known"})
    assert [r.rule_id for r in kept] == ["R1"]
    assert len(dropped) == 3


def test_slab_supplies_its_output_key():
    slab = SlabTable(source_chunk_id="c", key="NMI and FOIR slab", name="NMI and FOIR slab", output_key="foir_cap_pct",
                     input_key="nmi_monthly_inr",
                     rows=[SlabRow(lower=None, upper=50000, lower_inclusive=False, upper_inclusive=True, match=None,
                                   value=50)])
    [s] = compiler.valid_slabs([slab], [])
    [m] = compiler.slab_metrics([s])
    assert s.key == "nmi_and_foir_slab"
    assert (m.key, m.formula, m.source_chunk_id) == ("foir_cap_pct", "slab('nmi_and_foir_slab', nmi_monthly_inr)", "c")


def test_metrics_in_dependency_order_and_cycles_dropped():
    def metric(key: str, formula: str) -> Metric:
        return Metric(source_chunk_id="c", key=key, formula=formula, inputs=[], unit="", rounding=2)

    dropped: list[str] = []
    ordered = compiler.metric_order([metric("foir", "obl / nmi * 100"), metric("nmi", "pay + 1"),
                                     metric("obl", "emi + 2"), metric("x", "y"), metric("y", "x")], dropped)
    keys = [m.key for m in ordered]
    assert keys.index("nmi") < keys.index("foir") and keys.index("obl") < keys.index("foir")
    assert "x" not in keys and "y" not in keys and len(dropped) == 2
