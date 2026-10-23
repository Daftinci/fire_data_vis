# Fire hotspots in Indonesia, 2026

Visualisations of NASA FIRMS VIIRS (NOAA-21) fire detections in Indonesia: exploratory charts
in a notebook, and a vertical (1080x1920) video for Instagram with an FRP map on top and the
detections per day below.

## Preview

Detections per day (7-day rolling mean), January to October 2026:

![Detections per day](outputs/images/line_chart.png)

Frames of the vertical story video (map = average FRP per day per hexagon, bottom = detections per day):

| January-June (7-day window) | Pause: the chart changes its filter | End of the data (24 h window, 3-hour steps) |
|---|---|---|
| ![fast part](outputs/images/story_01_fast_part.png) | ![filter pause](outputs/images/story_02_filter_pause.png) | ![end](outputs/images/story_03_end.png) |

## Layout

```
data/                    FIRMS download (zip is tracked; the extracted json files are not)
notebooks/
  data_preprocessing.ipynb   exploration, ridgeline plot and the first line/map animations
src/fire_vis/
  config.py              paths and constants (map window, colors, file names)
  data.py                load_fire_data(): extract zip, merge archive + NRT, UTC datetime index,
                         keep only points inside Indonesia; daily_counts()
  geo.py                 Natural Earth boundaries (cached in data/naturalearth/), Indonesia filter
  story.py               StoryVideo: the vertical map + line chart video
scripts/
  render_story.py        render the story video from a terminal
outputs/
  images/                charts and video frames used in this README (tracked)
  videos/  checks/       rendered MP4s and layout check images (not tracked)
```

## Setup

```
pip install -r requirements.txt
```

Natural Earth boundaries are downloaded on first use (needs internet once).

## Render the story video

```
python scripts/render_story.py                   # outputs/videos/fire_story_9x16.mp4 (about 31 s)
python scripts/render_story.py --stills-only     # only layout check images in outputs/checks/
python scripts/render_story.py --frames 60 --dpi 80 --out outputs/videos/test.mp4   # quick test
```

A full render takes 10-20 minutes and a few GB of memory; close other heavy apps first.
The same thing is available in the notebook (`StoryVideo`, last cells).

### What the video shows

- **Map (top):** average FRP per day per hexagon (MW, log color scale). FRP is fire radiative
  power, so the color is total fire energy, not the number of hotspots.
- **Line chart (bottom):** detections per day. January-June is a 7-day rolling mean with one frame
  per day. At 1 July the video pauses while the chart "changes its filter" (zoom to July-October,
  new y scale, chip text), then continues with a trailing 24-hour window every 3 hours.
- Times in the second part are UTC.
