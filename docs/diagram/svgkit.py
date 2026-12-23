import sys, html
E = html.escape
COL = dict(red="#d0021b", black="#111", orange="#f28c00", gray="#9a9a9a", tan="#d2b48c", blue="#1a2f8f",
           yellow="#f5d000", violet="#7b2fa8", white="#ffffff", brown="#7a4a1e", green="#1e8449",
           purple="#8e44ad", v5="#e67e22", v33="#d4a017")


class Page:
    def __init__(s, W=1500, H=1130):
        s.W, s.H = W, H
        s.o = []
        s.segs = []      # drawn wire segments (x1,y1,x2,y2) for hop detection
        s.top = []       # items drawn last (badges)

    def a(s, x):
        s.o.append(x)

    def text(s, x, y, t, fs=16, anchor="start", w="normal", c="#000", halo=False):
        h = ' paint-order="stroke" stroke="#fff" stroke-width="5"' if halo else ''
        s.a(f'<text x="{x}" y="{y}" font-size="{fs}" text-anchor="{anchor}" font-weight="{w}" fill="{c}"{h}>{E(t)}</text>')

    def rect(s, x, y, w, h, fill="#fff", st="#000", sw=2, rx=6, dash=None):
        d = f' stroke-dasharray="{dash}"' if dash else ''
        s.a(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" stroke="{st}" stroke-width="{sw}"{d}/>')

    def screw(s, x, y, label=None, side="right", fs=15):
        s.a(f'<circle cx="{x}" cy="{y}" r="9" fill="#d9d9d9" stroke="#333" stroke-width="2"/>'
            f'<line x1="{x-6}" y1="{y}" x2="{x+6}" y2="{y}" stroke="#333" stroke-width="2"/>')
        if label:
            if side == "right":
                s.text(x + 15, y + 5, label, fs, w="bold")
            elif side == "left":
                s.text(x - 15, y + 5, label, fs, "end", w="bold")
            elif side == "below":
                s.text(x, y + 26, label, fs, "middle", w="bold")
            elif side == "above":
                s.text(x, y - 15, label, fs, "middle", w="bold")

    def pin(s, x, y, label=None, side="right", fs=15):
        s.a(f'<rect x="{x-6}" y="{y-6}" width="12" height="12" fill="#c9a227" stroke="#333" stroke-width="1.5"/>')
        if label:
            if side == "right":
                s.text(x + 13, y + 5, label, fs, w="bold")
            elif side == "left":
                s.text(x - 13, y + 5, label, fs, "end", w="bold")
            elif side == "below":
                s.text(x, y + 24, label, fs, "middle", w="bold")
            elif side == "above":
                s.text(x, y - 13, label, fs, "middle", w="bold")

    def wire(s, pts, col, w=7, num=None, at=None, stripe=None):
        """orthogonal polyline; auto hop over earlier perpendicular segments"""
        path = []
        for i in range(len(pts) - 1):
            x1, y1 = pts[i]; x2, y2 = pts[i + 1]
            hops = []
            for (a1, b1, a2, b2) in s.segs:
                if y1 == y2 and a1 == a2:   # mine horizontal, theirs vertical
                    if min(x1, x2) + 12 < a1 < max(x1, x2) - 12 and min(b1, b2) + 2 < y1 < max(b1, b2) - 2:
                        hops.append(a1)
                elif x1 == x2 and b1 == b2:  # mine vertical, theirs horizontal
                    if min(y1, y2) + 12 < b1 < max(y1, y2) - 12 and min(a1, a2) + 2 < x1 < max(a1, a2) - 2:
                        hops.append(b1)
            path.append(((x1, y1), (x2, y2), sorted(hops, reverse=(x2 < x1 if y1 == y2 else y2 < y1))))
        d = f"M{pts[0][0]},{pts[0][1]}"
        for (x1, y1), (x2, y2), hops in path:
            r = 11
            if y1 == y2 and hops:
                sg = 1 if x2 > x1 else -1
                for hx in hops:
                    d += f" L{hx - sg*r},{y1} A{r},{r} 0 0 {1 if sg > 0 else 0} {hx + sg*r},{y1}"
            elif x1 == x2 and hops:
                sg = 1 if y2 > y1 else -1
                for hy in hops:
                    d += f" L{x1},{hy - sg*r} A{r},{r} 0 0 {0 if sg > 0 else 1} {x1},{hy + sg*r}"
            d += f" L{x2},{y2}"
        outline = "#555" if col in ("#ffffff", COL["yellow"], COL["tan"]) else "none"
        if outline != "none":
            s.a(f'<path d="{d}" fill="none" stroke="{outline}" stroke-width="{w+3}" stroke-linejoin="round"/>')
        s.a(f'<path d="{d}" fill="none" stroke="{col}" stroke-width="{w}" stroke-linejoin="round" stroke-linecap="round"/>')
        if stripe:
            s.a(f'<path d="{d}" fill="none" stroke="{stripe}" stroke-width="{max(2,w-4)}" stroke-dasharray="10 12" stroke-linejoin="round"/>')
        for i in range(len(pts) - 1):
            s.segs.append((pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1]))
        if num is not None:
            if at is None:
                (x1, y1), (x2, y2) = pts[0], pts[1]
                at = ((x1 + x2) / 2, (y1 + y2) / 2)
            s.badge(at[0], at[1], num)

    def badge(s, x, y, n):
        s.top.append(f'<circle cx="{x}" cy="{y}" r="15" fill="#fff" stroke="#000" stroke-width="2.5"/>'
                     f'<text x="{x}" y="{y+6}" font-size="17" font-weight="bold" text-anchor="middle">{n}</text>')

    def tag(s, x, y, label, col, stripe=None, anchor="end", w=None):
        """cut-wire end tag: a small rounded label in the wire colour"""
        fs = 16
        tw = w or (len(label) * 10 + 18)
        x0 = x - tw if anchor == "end" else x
        dark = col in (COL["red"], COL["black"], COL["blue"], COL["violet"], COL["brown"], COL["gray"], COL["orange"], COL["purple"])
        fill = col
        if stripe:
            pid = f"st{abs(hash((col, stripe)))%99999}"
            s.a(f'<defs><pattern id="{pid}" width="18" height="18" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
                f'<rect width="18" height="18" fill="{col}"/><rect width="7" height="18" fill="{stripe}"/></pattern></defs>')
            fill = f"url(#{pid})"
        s.a(f'<rect x="{x0}" y="{y-14}" width="{tw}" height="28" rx="14" fill="{fill}" stroke="#000" stroke-width="1.5"/>')
        tc = "#fff" if dark and not stripe else "#000"
        halo = ' paint-order="stroke" stroke="#fff" stroke-width="4"' if stripe else ''
        s.a(f'<text x="{x0+tw/2}" y="{y+5}" font-size="{fs}" font-weight="bold" text-anchor="middle" fill="{tc}"{halo}>{E(label)}</text>')

    def svg(s):
        return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {s.W} {s.H}" font-family="DejaVu Sans,Arial,sans-serif" '
                f'style="width:100%;height:100%;display:block">' + "".join(s.o) + "".join(s.top) + '</svg>')


def relay_cube(p, x, y, w, h, col="#1f5fbf", txt="SRD-05VDC"):
    p.rect(x, y, w, h, fill=col, st="#0b2a5b", sw=2, rx=4)
    p.text(x + w / 2, y + h / 2 + 5, txt, 11, "middle", c="#fff")


def term_block(p, x, y_list, labels, side="left", w=34):
    """green screw terminal block on a board edge; screws at y_list"""
    y0, y1 = min(y_list) - 22, max(y_list) + 22
    p.rect(x - w / 2, y0, w, y1 - y0, fill="#2e8b57", st="#145a32", sw=2, rx=4)
    for yy, lb in zip(y_list, labels):
        p.screw(x, yy)
        if side == "left":   # label inside board (to the right of block)
            p.text(x + w / 2 + 8, yy + 6, lb, 17, w="bold")
        else:
            p.text(x - w / 2 - 8, yy + 6, lb, 17, "end", w="bold")


