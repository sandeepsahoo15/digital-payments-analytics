"""Shared chart style: one validated colour palette in fixed order, quiet axes, left-aligned titles."""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

PAL = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
INK, INK2, GRID, MUTED = "#191919", "#666666", "#e6e6e6", "#b3b3b3"
BAD = "#dc3c3d"

plt.rcParams.update({
    "font.size": 10, "axes.edgecolor": GRID, "axes.labelcolor": INK2, "xtick.color": INK2,
    "ytick.color": INK2, "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "axes.axisbelow": True,
    "axes.titlecolor": INK, "axes.titleweight": "bold", "axes.titlelocation": "left",
    "axes.titlesize": 11, "figure.dpi": 130, "savefig.bbox": "tight",
})


def lakh(x, _=None):
    """Format rupees in lakh (1 lakh = 100,000) for axis ticks."""
    return f"{x / 1e5:,.0f}L"


def crore(x, _=None):
    """Format rupees in crore (1 crore = 10,000,000) for axis ticks."""
    return f"{x / 1e7:,.1f} Cr"
