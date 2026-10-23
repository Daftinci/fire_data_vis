"""Render the vertical story video (map + line chart) without opening a notebook.

    python scripts/render_story.py                 # full render -> outputs/videos/fire_story_9x16.mp4
    python scripts/render_story.py --stills-only   # only the check images -> outputs/checks/
"""
import argparse
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from fire_vis.config import CHECK_DIR, VIDEO_DIR  # noqa: E402
from fire_vis.data import load_fire_data  # noqa: E402
from fire_vis.geo import load_indonesia, load_land  # noqa: E402
from fire_vis.story import StoryVideo  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", type=Path, default=VIDEO_DIR / "fire_story_9x16.mp4")
    parser.add_argument("--fps", type=float, default=36)
    parser.add_argument("--dpi", type=int, default=200)
    parser.add_argument("--frames", type=int, default=None, help="render only the first N frames (test)")
    parser.add_argument("--check-dir", type=Path, default=CHECK_DIR, help="where --stills-only saves images")
    parser.add_argument("--stills-only", action="store_true", help="save check images and stop")
    args = parser.parse_args()

    df = load_fire_data()
    story = StoryVideo(df, load_land(), load_indonesia())
    del df  # the video only needs the arrays kept inside StoryVideo

    if args.stills_only:
        for path in story.save_stills(args.check_dir, dpi=args.dpi):
            print(path)
        return
    print("rendering", len(story.seq) if args.frames is None else args.frames, "frames ->", args.out)
    print(story.render(args.out, fps=args.fps, dpi=args.dpi, n_frames=args.frames))


if __name__ == "__main__":
    main()
