from datetime import timedelta
from hashlib import sha256
from hmac import compare_digest, new as hmac_new
from html import escape
import re

from fastapi import APIRouter, HTTPException
from fastapi.responses import HTMLResponse

from ..club import ClubToken, member
from ..db import fetch_one, tx
from ..member_events import event_status
from ..schedule import CLUB_TZ, club_now, event_times
from ..settings import settings
from .wechat import https_origin

router = APIRouter(tags=["球局分享"])
TOKEN = re.compile(r"[0-9]{1,12}\.[0-9a-f]{64}")
PREVIEW_HEADERS = {"Cache-Control": "no-store", "X-Robots-Tag": "noindex, nofollow",
                   "Referrer-Policy": "no-referrer"}
STATUS_LABELS = {"open": "招募中", "closed": "报名已关闭", "playing": "进行中", "ended": "已结束", "canceled": "已取消"}


def mac(aid: int, expires: int) -> str:
    return hmac_new(settings.event_share_secret.encode(), f"event-share:{aid}:{expires}".encode(), sha256).hexdigest()


def preview_event(conn, aid):
    return fetch_one(conn, """
        SELECT a.title,a.open_time,a.close_time,a.registration_deadline,a.state,a.format,
               a.venue_id,a.level_min,a.level_max,v.name AS venue_name
        FROM actions a JOIN venues v ON v.id=a.venue_id
        WHERE a.id=:aid AND a.state IN (2,3,4,5,6)
    """, {"aid": aid})


def shanghai_timestamp(value) -> int:
    return int(value.replace(tzinfo=CLUB_TZ).timestamp())


@router.post("/api/club/events/{aid}/share")
def create_share(aid: int, token: ClubToken):
    with tx() as conn:
        member(conn, token)
        origin = https_origin()
        if not origin or len(settings.event_share_secret) < 32:
            return {"url": None}
        if not 0 < aid <= 2**63 - 1:
            raise HTTPException(404, "球局不存在")
        row = preview_event(conn, aid)
    times = event_times(row) if row else None
    if not times:
        return {"url": None}
    expires = shanghai_timestamp(times[2] + timedelta(days=7))
    if expires <= shanghai_timestamp(club_now()):
        return {"url": None}
    return {"url": f"{origin}/share/events/{aid}/{expires}.{mac(aid, expires)}",
            "image": f"{origin}/club-share.webp"}


@router.get("/share/events/{aid}/{token}", response_class=HTMLResponse, include_in_schema=False)
def share_preview(aid: int, token: str):
    origin = https_origin()
    now = club_now()
    if origin and len(settings.event_share_secret) >= 32 and 0 < aid <= 2**63 - 1 and TOKEN.fullmatch(token):
        expiry, signature = token.split(".", 1)
        expires = int(expiry)
        if expires > shanghai_timestamp(now) and compare_digest(signature, mac(aid, expires)):
            with tx() as conn:
                row = preview_event(conn, aid)
            times = event_times(row) if row else None
            if times and now < times[2] + timedelta(days=7):
                return HTMLResponse(render_preview(aid, token, origin, row, times, now), headers=PREVIEW_HEADERS)
    return HTMLResponse(
        '<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" '
        'content="width=device-width,initial-scale=1"><title>邀请链接不可用</title>'
        '<h1>邀请链接不可用</h1><p>请向发起分享的会员获取最新链接。</p></html>',
        status_code=404, headers=PREVIEW_HEADERS,
    )


def render_preview(aid, token, origin, row, times, now):
    _, start, end = times
    finish = end.strftime("%H:%M") if start.date() == end.date() else f"{end.month}月{end.day}日 {end:%H:%M}"
    schedule = f"{start.month}月{start.day}日 {start:%H:%M}–{finish}（北京时间）"
    title, venue, style = map(escape, (row["title"], row["venue_name"], row["format"] or "网球"))
    low, high = row["level_min"], row["level_max"]
    level = "不限水平" if low is None or high is None else f"水平 {low:.1f}–{high:.1f}"
    status = event_status(row, now)
    desc = f"{schedule}｜{venue}｜{style}｜{level}"
    url = escape(f"{origin}/share/events/{aid}/{token}", quote=True)
    image = escape(f"{origin}/club-share.webp", quote=True)
    action = "查看详情并报名" if status == "open" else "查看球局详情"
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <meta name="robots" content="noindex,nofollow">
  <title>{title} · 常网俱乐部</title>
  <meta name="description" content="{desc}">
  <meta property="og:type" content="website">
  <meta property="og:site_name" content="常网俱乐部">
  <meta property="og:title" content="{title}">
  <meta property="og:description" content="{desc}">
  <meta property="og:url" content="{url}">
  <meta property="og:image" content="{image}">
  <meta property="og:image:type" content="image/webp">
  <meta property="og:image:alt" content="常网俱乐部网球场">
  <style>
    * {{box-sizing:border-box}}
    body {{margin:0;background:#edf2eb;color:#17372a;font:16px/1.6 system-ui,sans-serif}}
    main {{margin:1.5rem auto;width:min(100% - 2rem,38rem);background:white;border-radius:1rem;overflow:hidden}}
    img {{display:block;width:100%;aspect-ratio:16/7;object-fit:cover}}
    section {{padding:clamp(1.1rem,5vw,2rem)}}
    h1 {{font-size:clamp(1.55rem,6vw,2.35rem);line-height:1.2;overflow-wrap:anywhere;margin:.45rem 0}}
    header,p {{margin:.3rem 0 1rem}}
    dl {{border-block:1px solid #dbe7de;margin:1.1rem 0;padding:.7rem 0}}
    dl div {{display:grid;grid-template-columns:3.75rem 1fr;gap:.55rem;padding:.3rem 0}}
    dt {{color:#52665a}} dd {{margin:0;overflow-wrap:anywhere}}
    a {{display:inline-flex;justify-content:center;align-items:center;min-height:44px;width:100%;
         background:#205840;color:white;border-radius:.6rem;text-decoration:none;font-weight:650}}
    a:focus-visible {{outline:3px solid #99621c;outline-offset:3px}}
    .status {{color:#36644f;font-weight:650}} .note {{margin:.65rem 0 0;color:#52665a;font-size:.9rem}}
  </style>
</head>
<body>
<main>
  <img src="{image}" alt="常网俱乐部网球场">
  <section aria-label="球局邀请">
    <header>常网俱乐部</header>
    <h1>{title}</h1>
    <p class="status">{STATUS_LABELS[status]}</p>
    <dl>
      <div><dt>时间</dt><dd>{schedule}</dd></div>
      <div><dt>场馆</dt><dd>{venue}</dd></div>
      <div><dt>类型</dt><dd>{style}</dd></div>
      <div><dt>水平</dt><dd>{level}</dd></div>
    </dl>
    <a href="/main/events/{aid}">{action}</a>
    <p class="note">完整详情和报名仅向正常会员开放。</p>
    <p class="note">在微信中可从右上角菜单转发这份邀请。</p>
  </section>
</main>
</body>
</html>"""
