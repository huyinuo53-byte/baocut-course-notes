"""Match a video frame to the slide-deck page it shows (needs numpy, pillow, pymupdf; run through `uv run`).

A lecture video often shows a slide mid-animation; the deck has the finished page. Both are reduced to edge maps
at 320x180. `contain` is the share of the frame's edges that the page also has (the frame shows nothing the page
lacks), `cover` the share of the page's edges the frame shows (how finished the frame is). A frame of a speaker,
a demo or a whiteboard contains little of any page.
"""
import re
from pathlib import Path

W, H = 320, 180


def _edges(gray):
    import numpy as np
    g = gray.astype(np.float32)
    gx = np.zeros_like(g)
    gy = np.zeros_like(g)
    gx[:, 1:] = np.abs(g[:, 1:] - g[:, :-1])
    gy[1:, :] = np.abs(g[1:, :] - g[:-1, :])
    return np.maximum(gx, gy) > 28


def _dilate(b, r=2):
    import numpy as np
    p = np.pad(b, r)
    out = np.zeros_like(b)
    for dy in range(2 * r + 1):
        for dx in range(2 * r + 1):
            out |= p[dy:dy + b.shape[0], dx:dx + b.shape[1]]
    return out


def _prep(img):
    import numpy as np
    from PIL import Image
    g = np.asarray(img.convert('L').resize((W, H), Image.Resampling.LANCZOS))
    e = _edges(g)
    return e, _dilate(e)


def load_frame(path):
    from PIL import Image
    return _prep(Image.open(path))


def slide_pdf(paths):
    """The lecture's own deck among the PDFs found for a lecture (papers are skipped)."""
    decks = sorted({Path(p) for p in paths if re.match(r'lecture\d+', Path(p).name)}, key=lambda p: (p.name, -p.stat().st_size))
    return decks[0] if decks else None


def render_pages(pdf):
    """[(page_no, edges, dilated)] for every page of the deck."""
    import fitz
    from PIL import Image
    out = []
    with fitz.open(pdf) as doc:
        for k, page in enumerate(doc, 1):
            pix = page.get_pixmap(matrix=fitz.Matrix(2 * W / page.rect.width, 2 * W / page.rect.width), colorspace=fitz.csGRAY)
            img = Image.frombytes('L', (pix.width, pix.height), pix.samples)
            out.append((k, *_prep(img)))
    return out


def render_page(pdf, page_no, dst, width=2000):
    """Write one deck page as a JPEG the size of the run's other page images."""
    import fitz
    from PIL import Image
    with fitz.open(pdf) as doc:
        page = doc[page_no - 1]
        pix = page.get_pixmap(matrix=fitz.Matrix(width / page.rect.width, width / page.rect.width))
        Path(dst).parent.mkdir(parents=True, exist_ok=True)
        Image.frombytes('RGB', (pix.width, pix.height), pix.samples).save(dst, quality=88)


def best_pages(frame, pages, n=2):
    """Top n pages for a frame: [(page_no, contain, cover)], best first."""
    fe, fd = frame
    nf = max(int(fe.sum()), 1)
    scored = []
    for k, pe, pd in pages:
        contain = float((fe & pd).sum()) / nf
        cover = float((pe & fd).sum()) / max(int(pe.sum()), 1)
        scored.append((k, contain, cover))
    scored.sort(key=lambda x: (x[1] + 0.25 * x[2]), reverse=True)
    return scored[:n]
