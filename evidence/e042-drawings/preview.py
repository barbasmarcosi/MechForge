"""Render PNG previews of the E042 drawings (for viewing only; not a check). cad interpreter, run from this folder."""
from pathlib import Path

import ezdxf
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt  # noqa: E402
from ezdxf.addons.drawing import Frontend, RenderContext  # noqa: E402
from ezdxf.addons.drawing.matplotlib import MatplotlibBackend  # noqa: E402

for f in sorted(Path('run').glob('*_drawing.dxf')):
    doc = ezdxf.readfile(f); fig = plt.figure(figsize=(8, 6)); ax = fig.add_axes([0, 0, 1, 1])
    Frontend(RenderContext(doc), MatplotlibBackend(ax)).draw_layout(doc.modelspace(), finalize=True)
    fig.savefig(f.with_suffix('.png'), dpi=200, facecolor='white'); plt.close(fig)
