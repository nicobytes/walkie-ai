import io
from contextlib import redirect_stdout

from scripts.bench import main as bench_main


def test_bench_list_lists_implemented_experiments():
    buffer = io.StringIO()
    with redirect_stdout(buffer):
        assert bench_main(["--list"]) == 0
    out = buffer.getvalue()
    for exp_id in ("E01", "E02", "E03", "E08"):
        assert exp_id in out
