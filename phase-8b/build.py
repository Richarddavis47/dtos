"""Build the owner-only shell or the offline edition. Run from this directory."""
from base64 import b64encode
from pathlib import Path
import argparse

ROOT = Path(__file__).resolve().parent
APP = ROOT.parent


def render(private=False):
    def read(name):
        return (ROOT / name).read_text(encoding="utf-8")

    workspace = read("../static/js/trade_workspace.js")
    position = workspace[workspace.index("  function gaugePosition("):workspace.index("  function exactGaugeDifference(")]
    js = "\n".join(read(f"ui/{x}.js") for x in ("fixtures", "primitives", "team", "market", "trade", "shell"))
    css = read("ui/tokens.css") + read("ui/layout.css")
    font = b64encode((ROOT / "assets/outfit.woff2").read_bytes()).decode()
    css = css.replace("FONT_BINARY", font)
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover, interactive-widget=resizes-content">
<meta name="robots" content="noindex,nofollow"><meta name="theme-color" content="#030304">
<meta name="referrer" content="no-referrer"><link rel="icon" href="data:,">
<title>DTOS · Owner preview</title>
<style>/* {read("assets/OFL.txt")} */\n{css}</style></head>
<body class="dt8"><div id="app"></div><dialog aria-labelledby="sheet-name"></dialog>
<div class="sr" role="status" id="status"></div><noscript>This interactive preview requires JavaScript.</noscript>
<script>{read("../static/js/eastern-time.js")}
(() => {{
"use strict";
const portraitsEnabled = {str(private).lower()};
{position}
{js}
}})();
</script></body></html>"""


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("output", type=Path)
    cli.add_argument("--private", action="store_true", help="Only for access-controlled owner and test environments")
    args = cli.parse_args()
    args.output.write_text(render(args.private), encoding="utf-8")
