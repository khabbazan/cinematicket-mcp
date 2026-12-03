"""Builds docs/demo.gif: an animated chat mock rendered from REAL tool output (docs/demo_data.json) with headless
Chrome and assembled with Pillow. Run: python3 docs/make_demo.py   (needs Google Chrome and Pillow)."""

import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image

HERE = Path(__file__).parent
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
W, H = 960, 720
DATA = json.loads((HERE / "demo_data.json").read_text(encoding="utf-8"))
QUESTION = "فیلم «حاشیه» امشب در تهران بعد از ساعت ۱۹ سانس خالی داره؟ نظر مخاطب‌ها درباره‌اش چیه؟"

rows = []
for line in DATA["sessions_md"].splitlines():
    cells = [c.strip() for c in line.strip("|").split("|")]
    if len(cells) == 8 and cells[0] and cells[0] != "#" and not cells[0].startswith("-"):
        link = re.search(r"\((https[^)]+)\)", cells[7])
        rows.append((cells[1], cells[2], cells[4], cells[5], link.group(1) if link else ""))
rows = rows[:4]
rv, mv = DATA["reviews"], DATA["movie"]
share = rv["audience_share_pct"]
fa = lambda x: str(x).translate(str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹"))  # noqa: E731

STRENGTHS = [
    "تعلیق و گره‌گشایی پایانی که تماشاگر را «میخکوب» می‌کند",
    "موضوع اجتماعی و تلخ، اما «ارزش دیدن» دارد",
    "داستان‌پردازی و موضوع خوب به نظر بسیاری از مخاطبان",
]
WEAKNESSES = [
    "بازی و کارگردانی ضعیف و بیشتر شبیه تله‌فیلم",
    "ریتم کند در ابتدا و پیش‌بینی‌پذیری بعضی سکانس‌ها",
    "پایان‌بندی برای بخشی از مخاطبان خوشایند نبود؛ مناسب کودکان نیست",
]

TOOLS = [
    ("ct_search_movies", "city=تهران · query=حاشیه", "۰٫۹ ثانیه"),
    ("ct_sessions", "movie_id=9490 · date=today · only_available", "۰٫۶ ثانیه"),
    ("ct_reviews", "id=9490 · pages=4", "۱٫۱ ثانیه"),
]

CSS = """
*{box-sizing:border-box}body{margin:0;width:960px;height:720px;background:#1f1f21;color:#ececec;font:15px/1.7 'Geeza Pro','Tahoma','Arial',sans-serif;direction:rtl;overflow:hidden;position:relative}
.chat{position:absolute;inset:0 0 84px 0;padding:24px 40px;display:flex;flex-direction:column;justify-content:flex-end;gap:14px}
.user{align-self:flex-start;background:#2f2f33;border-radius:16px;padding:10px 16px;max-width:78%}
.chip{display:flex;gap:10px;align-items:center;font:13px/1.4 'Menlo',monospace;direction:ltr;background:#27272a;border:1px solid #38383d;border-radius:8px;padding:6px 10px;color:#b9b9c0;width:max-content;max-width:100%}
.chip b{color:#7dd3a8;font-weight:600}.chip i{color:#8a8a94;font-style:normal}.spin{color:#e9b44c}
.card{background:#252528;border:1px solid #35353a;border-radius:12px;padding:14px 16px}
.head{display:flex;gap:14px;align-items:center}.head img{width:62px;height:88px;object-fit:cover;border-radius:6px}
.head h3{margin:0;font-size:18px}.meta{color:#a9a9b3;font-size:13px}
table{border-collapse:collapse;width:100%;font-size:13.5px}th,td{padding:5px 8px;text-align:right;border-bottom:1px solid #35353a}th{color:#9a9aa5;font-weight:500}
.ok{color:#7dd3a8}a{color:#e9b44c;text-decoration:none;border:1px solid #6b5520;border-radius:6px;padding:0 8px}
.bar{height:9px;border-radius:5px;background:#38383d;overflow:hidden;margin:6px 0 2px}.bar>div{height:100%;background:linear-gradient(90deg,#e9b44c,#f0cf84)}
.cols{display:flex;gap:12px}.cols>div{flex:1;border-radius:10px;padding:10px 12px;font-size:13.5px}
.good{background:#1f2e27;border:1px solid #2f5a45}.bad{background:#32211f;border:1px solid #6a3a35}.cols h4{margin:0 0 4px}
.cols li{margin:2px 0}ul{margin:0;padding:0 18px}
.note{font-size:12.5px;color:#a9a9b3}.sig{font-size:12.5px;color:#8f8f99;border-top:1px dashed #3a3a40;padding-top:6px}
.input{position:absolute;left:34px;right:34px;bottom:24px;height:50px;border:1px solid #3d3d42;border-radius:16px;background:#262628;padding:11px 18px;color:#ececec}
.ph{color:#77777f}.caret{display:inline-block;width:2px;height:18px;background:#e9b44c;vertical-align:middle}
"""


def html(step: int) -> str:
    typed = max(0, min(step, 8))  # 0..8 typing progress, message is sent at step 9
    words = QUESTION.split(" ")
    part = " ".join(words[: round(len(words) * typed / 8)])
    sent = step >= 9
    out = ["<meta charset=utf-8><style>" + CSS + "</style><div class=chat>"]
    if sent:
        out.append(f"<div class=user>{QUESTION}</div>")
    shown = max(0, min(3, step - 9))
    for index, (name, args, took) in enumerate(TOOLS[: shown + (1 if shown < 3 and step >= 9 else 0)]):
        done = index < shown
        out.append(
            f"<div class=chip><span class='{'ok' if done else 'spin'}'>{'✓' if done else '◐'}</span><b>{name}</b><i>{args}</i><i>{took if done else '…'}</i></div>"
        )
    if step >= 13:
        out.append(
            f"<div class='card head'><img src='{mv['poster']}'><div><h3>{mv['title']} <span class=meta>· {mv['directors'][0]} · {fa(mv['duration_min'])} دقیقه</span></h3><div class=meta>★ {fa(round(rv['rate'], 1))} از ۵ ({fa(rv['rates_count'])} رأی) · {fa(mv['showtimes']['cinemas'])} سینما در تهران · ارزان‌ترین بلیت {fa('{:,}'.format(mv['showtimes']['cheapest_toman']).replace(',', '٬'))} تومان</div></div></div>"
        )
    if step >= 14:
        shown_rows = rows[: max(0, step - 13)]
        body = "".join(
            f"<tr><td>{c}</td><td>{h}</td><td>{t}</td><td>{p}</td><td class=ok>✅ قابل رزرو</td><td><a>رزرو</a></td></tr>"
            for c, h, t, p, _ in shown_rows
        )
        out.append(
            f"<div class=card><table><tr><th>سینما</th><th>سالن</th><th>ساعت</th><th>قیمت (تومان)</th><th>وضعیت</th><th>لینک</th></tr>{body}</table></div>"
        )
    if step >= 18:
        out.append(
            f"<div class=card><div class=meta>نظر مخاطب‌ها · {fa(rv['analysed_comments'])} نظر بررسی‌شده از {fa(rv['total_comments'])}</div><div class=bar><div style='width:{share}%'></div></div><div class=note>{fa(share)}٪ از نظرها از «مخاطب»هاست (کسانی که بلیت خریده‌اند)</div></div>"
        )
    if step >= 19:
        good = "".join(f"<li>{s}</li>" for s in STRENGTHS[: step - 18])
        bad = "".join(f"<li>{s}</li>" for s in WEAKNESSES[: step - 18])
        out.append(
            f"<div class=cols><div class=good><h4>👍 نقاط قوت</h4><ul>{good}</ul></div><div class=bad><h4>👎 نقاط ضعف</h4><ul>{bad}</ul></div></div>"
        )
    if step >= 22:
        out.append(
            "<div class=sig>توجه: این نتایج به صورت غیر رسمی از منبع سینماتیکت بدست اومدند. github.com/khabbazan/cinematicket-mcp</div>"
        )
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


STEPS = 24
DURATIONS = {0: 900, 8: 500, 9: 500, 12: 700, 13: 700, 17: 600, 18: 900, 21: 900, 22: 2600, 23: 2600}


def main() -> None:
    frames = []
    with tempfile.TemporaryDirectory() as tmp:
        for step in range(STEPS):
            page = Path(tmp) / f"s{step}.html"
            page.write_text(html(step), encoding="utf-8")
            png = Path(tmp) / f"s{step}.png"
            subprocess.run(
                [CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--window-size={W},{H}",
                 "--virtual-time-budget=6000", f"--screenshot={png}", f"file://{page}"],
                check=True, capture_output=True,
            )  # fmt: skip
            frames.append(
                Image.open(png)
                .convert("RGB")
                .quantize(colors=128, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
            )
    durations = [DURATIONS.get(i, 260 if i < 8 else 650) for i in range(STEPS)]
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
