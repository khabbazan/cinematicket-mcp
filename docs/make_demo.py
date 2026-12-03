"""Builds docs/demo.gif: an animated chat mock rendered from REAL tool output (docs/demo_data.json) with headless
Chrome and assembled with Pillow. Run: python3 docs/make_demo.py   (needs Google Chrome and Pillow)."""

import json
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image

HERE = Path(__file__).parent
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
W, H = 960, 980
DATA = json.loads((HERE / "demo_data.json").read_text(encoding="utf-8"))
ROWS = DATA["rows"]
QUESTION = "بهم بگو تئاتر کمدی در تهران چیا هستن؟"
INTRO = "در سینماتیکت ۳۰ تئاتر کمدی پیدا شد که الان در تهران روی صحنه هستند. این ۱۰ تا پرطرفدارترین‌هاشون هستن و همه‌شون سانس قابل رزرو دارن:"
OUTRO = "بالاترین امتیازها مال «مردگان متحرک» و «حقه باز» (هر دو ۴.۷) و بعد «آقای هلو» (۴.۶) هست."
ASK = "هر کدوم رو بخواید، می‌تونم سانس‌های خالیش رو با لینک رزرو یا خلاصه‌ی نظر تماشاگرها رو براتون بیارم. ۲۰ نمایش بعدی رو هم اگه بخواید، نشون میدم."
SIGNATURE = "توجه: این نتایج به صورت غیر رسمی از منبع سینماتیکت بدست اومدند. github.com/khabbazan/cinematicket-mcp"

CSS = """
*{box-sizing:border-box}body{margin:0;width:960px;height:980px;background:#1a1a1a;color:#ececec;font:17px/1.75 'Geeza Pro','Tahoma','Arial',sans-serif;direction:rtl;overflow:hidden;position:relative}
.chat{position:absolute;inset:0 0 84px 0;padding:22px 36px;display:flex;flex-direction:column;justify-content:flex-end;gap:14px}
.user{align-self:flex-start;background:#262626;border-radius:16px;padding:10px 22px;max-width:78%}
.tool{font:17px/1.4 'Helvetica Neue','Arial',sans-serif;direction:ltr;color:#8c8c8c;padding:6px 0}
table{border-collapse:collapse;width:100%;font-size:16px}th,td{padding:9px 10px;text-align:right;border-bottom:1px solid #3a3a3a}th{font-weight:600;border-bottom:1px solid #4a4a4a}
td a{color:#6ea0ee;text-decoration:underline}
.p{margin:0}
.input{position:absolute;left:34px;right:34px;bottom:24px;height:50px;border:1px solid #3d3d42;border-radius:16px;background:#222;padding:11px 18px;color:#ececec}
.ph{color:#77777f}.caret{display:inline-block;width:2px;height:18px;background:#999;vertical-align:middle}
"""


fa = lambda x: str(x).translate(str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹"))  # noqa: E731


def row(index: int, item: dict) -> str:
    return (
        f"<tr><td>{fa(index + 1)}</td><td><a>{item['title']}</a></td><td>{item['director']}</td>"
        f"<td>{item['rate']} ({item['votes']} رأی)</td><td>{fa(item['sessions'])}</td></tr>"
    )


def html(step: int) -> str:
    typed = max(0, min(step, 6))  # 0..6 typing progress, the message is sent at step 7
    words = QUESTION.split(" ")
    part = " ".join(words[: round(len(words) * typed / 6)])
    sent = step >= 7
    out = ["<meta charset=utf-8><style>" + CSS + "</style><div class=chat>"]
    if sent:
        out.append(f"<div class=user>{QUESTION}</div>")
        out.append("<div class=tool>Cinematicket: Ct search movies &rsaquo;</div>")
    if step >= 10:
        out.append(f"<p class=p>{INTRO}</p>")
    if step >= 11:
        shown = ROWS[: min(len(ROWS), (step - 10) * 5)]
        body = "".join(row(i, item) for i, item in enumerate(shown))
        out.append(
            "<table><tr><th>#</th><th>نمایش</th><th>کارگردان</th><th>امتیاز</th><th>سانس قابل رزرو</th></tr>"
            f"{body}</table>"
        )
    if step >= 13:
        out.append(f"<p class=p>{OUTRO}</p>")
    if step >= 14:
        out.append(f"<p class=p>{ASK}</p>")
    if step >= 15:
        out.append(f"<p class=p>{SIGNATURE}</p>")
    out.append("</div>")
    if sent:
        out.append("<div class=input><span class=ph>پیام بنویس…</span></div>")
    else:
        out.append(
            f"<div class=input>{part}<span class=caret></span></div>"
            if typed
            else "<div class=input><span class=ph>پیام بنویس…</span></div>"
        )
    return "".join(out)


STEPS = 17
DURATIONS = {0: 900, 7: 500, 8: 700, 9: 600, 10: 900, 11: 900, 12: 1200, 13: 1200, 14: 1500, 15: 3000, 16: 3500}


def main() -> None:
    frames = []
    with tempfile.TemporaryDirectory() as tmp:
        for step in range(STEPS):
            page = Path(tmp) / f"s{step}.html"
            page.write_text(html(step), encoding="utf-8")
            png = Path(tmp) / f"s{step}.png"
            subprocess.run(
                [CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--window-size={W},{H}",
                 "--virtual-time-budget=8000", f"--screenshot={png}", f"file://{page}"],
                check=True, capture_output=True,
            )  # fmt: skip
            frames.append(
                Image.open(png)
                .convert("RGB")
                .quantize(colors=192, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
            )
    durations = [DURATIONS.get(i, 260 if i < 7 else 650) for i in range(STEPS)]
    frames[0].save(
        HERE / "demo.gif",
        save_all=True,
        append_images=frames[1:],
        duration=durations,
        loop=0,
        optimize=True,
        disposal=1,
    )
    print("wrote", HERE / "demo.gif", (HERE / "demo.gif").stat().st_size // 1024, "KB")


if __name__ == "__main__":
    sys.exit(main())
