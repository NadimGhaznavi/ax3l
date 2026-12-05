"""Build a Plotly cumulative histogram using the reporting checkpoints."""

from collections import Counter
import json

import plotly.graph_objects as go

from ax3l.activity.ScoreDistribution import distribution_frames
from ax3l.activity.PlotTicks import axis_ticks
from ax3l.constants.DScoreDistribution import DScoreDistribution


def histogram(scores: dict[int, int | None]) -> dict:
    checkpoints = distribution_frames(scores)
    counts = Counter(score for score in scores.values() if score is not None)
    low, high = min(counts, default=0), max(counts, default=0)
    bins = list(range(low, high + 1))

    def bars(values: list[int | None]) -> go.Bar:
        current = Counter(score for score in values if score is not None)
        return go.Bar(x=bins, y=[current[score] for score in bins], marker_color="#4c9be8",
                      hovertemplate="Run high score: %{x}<br>Number of runs: %{y}<extra></extra>")

    frames = [go.Frame(name=str(index), data=[bars(values)],
                       layout=go.Layout(title_text=label))
              for index, (label, values) in enumerate(checkpoints)]
    figure = go.Figure(data=[bars(checkpoints[-1][1])], frames=frames)
    figure.update_layout(
        template="plotly_dark", paper_bgcolor="#101720", plot_bgcolor="#151f2b",
        font=dict(family="Courier New, monospace", color="#d5dfeb"),
        title_text=checkpoints[-1][0],
        xaxis=dict(title="Run high score", range=[low - .5, high + .5], **axis_ticks([low, high])),
        yaxis=dict(title="Number of runs", range=[0, max(counts.values(), default=0) * 1.1 or 1],
                   dtick=1 if max(counts.values(), default=0) < 10 else None),
        margin=dict(l=65, r=25, t=55, b=110),
        updatemenus=[dict(type="buttons", direction="left", x=0, y=-.22,
                         buttons=[dict(label="Play progression", method="animate",
                                       args=[None, dict(mode="immediate", fromcurrent=False,
                                                       frame=dict(duration=DScoreDistribution.FRAME_SECONDS * 1000,
                                                                  redraw=True),
                                                       transition=dict(duration=0))]),
                                  dict(label="Pause", method="animate",
                                       args=[[None], dict(mode="immediate", frame=dict(duration=0))])])],
    )
    return json.loads(figure.to_json())
