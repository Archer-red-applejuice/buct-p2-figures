import matplotlib
matplotlib.use("Agg", force=True)
from matplotlib.figure import Figure


def make_figure():
    """返回一个待导出的 matplotlib Figure（自建 mock 用例）。"""
    fig = Figure(figsize=(6, 4), dpi=100)
    ax = fig.add_subplot(111)
    ax.plot([0, 1, 2, 3], [0, 1, 4, 9], linewidth=2.0, label="curve")
    ax.set_xlabel("x")
    ax.set_ylabel("y")
    ax.set_title("Artwork demo")
    ax.legend()
    return fig