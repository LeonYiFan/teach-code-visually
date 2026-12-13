"""Plot the bundled toy example as an SVG, using only the Python standard library."""
from pathlib import Path
from toy import COLUMNS, summarize


def draw(path):
    rows = summarize(COLUMNS)
    shapes = ['<svg xmlns="http://www.w3.org/2000/svg" width="700" height="278">',
              '<rect width="700" height="278" fill="white"/>',
              '<g font-family="sans-serif" font-size="20" fill="#142f47">',
              '<text x="24" y="28">Simulated data</text>',
              '<text x="230" y="28" fill="#226498">UMI count</text>',
              '<text x="450" y="28" fill="#00766b">Genes detected</text>']
    for i, (spot, row) in enumerate(rows.items()):
        y = 48 + 76*i
        shapes.append(f'<text x="26" y="{y+32}">{spot}</text>')
        for j, color in enumerate(("#226498", "#00766b")):
            h = y + 28*j
            w = row[j] * 175
            shapes += [f'<rect x="76" y="{h}" width="{w}" height="22" fill="{color}"/>',
                       f'<text x="{90+w}" y="{h+18}">{row[j]}</text>']
    path.parent.mkdir(exist_ok=True, parents=True)
    path.write_text("\n".join(shapes + ["</g></svg>"]), encoding="utf-8")
    print(path)


if __name__ == "__main__":
    draw(Path(__file__).resolve().parents[1] / "03_figures" / "fig-01.svg")
