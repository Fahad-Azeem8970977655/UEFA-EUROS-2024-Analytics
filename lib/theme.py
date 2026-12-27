"""Colours, Plotly template and chart styling (Euro 2024 logo palette)."""
import plotly.graph_objects as go
import plotly.io as pio

C = dict(
    bg="#FFFFFF", ink="#0B1A52", card="#0B1A52", card2="#12257A", line="rgba(11,26,82,.12)", text="#0B1A52", muted="#5A6A9A", gold="#A66F00",
    logo="#003DE9", blue="#2F6BFF", sky="#4DA3FF", cyan="#22D3EE", yellow="#FFC21A", orange="#FF8A1F",
    red="#FF4B3A", green="#16C47F", violet="#B07CFF", pink="#FF6FB5", white="#FFFFFF", grey="#8EA0D8",
)
COLORWAY = [C["yellow"], C["sky"], C["green"], C["red"], C["violet"], C["orange"], C["cyan"], C["pink"]]
SEQ = [[0, "#A9C2FF"], [0.35, "#2F6BFF"], [0.7, "#0FB5D0"], [1, "#F5A800"]]          # low -> high (readable on white)
DIV = [[0, "#FF4B3A"], [0.5, "#EEF1FB"], [1, "#16C47F"]]                              # bad -> neutral -> good
OUTCOME = {"Goal": C["yellow"], "Saved": C["sky"], "Blocked": C["grey"], "Off target": C["red"], "Post": "#1F2937"}
HOME_AWAY = {"home": C["sky"], "away": C["orange"]}
POS_COL = {"GK": C["yellow"], "DEF": C["sky"], "MID": C["green"], "FWD": C["red"]}
STAGE_ORDER = ["Group Stage", "Round of 16", "Quarter-finals", "Semi-finals", "Final"]

_ax = dict(gridcolor="rgba(11,26,82,.08)", zerolinecolor="rgba(11,26,82,.25)", linecolor="rgba(11,26,82,.30)",
           tickfont=dict(size=11, color=C["muted"]), title_font=dict(size=12, color=C["text"]))
pio.templates["euro"] = go.layout.Template(layout=dict(
    font=dict(family="Inter, Segoe UI, Roboto, sans-serif", color=C["text"], size=12), colorway=COLORWAY,
    paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", xaxis=_ax, yaxis=_ax,
    legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0, bgcolor="rgba(0,0,0,0)", font=dict(size=11)),
    hoverlabel=dict(bgcolor=C["card2"], font=dict(color="white", size=12), bordercolor=C["yellow"]),
    margin=dict(l=55, r=20, t=50, b=50)))
pio.templates.default = "euro"


def style(fig, h=380, x=None, y=None, legend=True, xangle=None, ytick=None):
    """Consistent sizing: legend on top (never over the axes), axis titles, no overlap."""
    fig.update_layout(height=h, showlegend=legend, margin=dict(l=58, r=22, t=46 if legend else 18, b=58 if x else 40))
    if x is not None:
        fig.update_xaxes(title_text=x, title_standoff=8)
    if y is not None:
        fig.update_yaxes(title_text=y, title_standoff=8)
    fig.update_xaxes(automargin=True)
    fig.update_yaxes(automargin=True)
    if xangle is not None:
        fig.update_xaxes(tickangle=xangle)
    return fig
