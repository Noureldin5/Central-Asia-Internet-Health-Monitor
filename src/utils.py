"""Tiny helpers shared by several scripts."""


def md_table(df, floatfmt="{:.3f}"):
    """DataFrame -> Markdown table without extra libraries."""
    def fmt(v):
        return floatfmt.format(v) if isinstance(v, float) else str(v)
    cols = list(df.columns)
    lines = ["| " + " | ".join(map(str, cols)) + " |", "|" + "---|" * len(cols)]
    for row in df.itertuples(index=False):
        lines.append("| " + " | ".join(fmt(v) for v in row) + " |")
    return "\n".join(lines)
