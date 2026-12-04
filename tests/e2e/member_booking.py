"""Browser acceptance against an isolated Compose project with fictional data."""
import os
import re
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit
from uuid import uuid4

from playwright.sync_api import expect, sync_playwright

BASE = os.environ.get("CZTC_E2E_URL", "http://127.0.0.1:18111").rstrip("/")
assert urlsplit(BASE).hostname in ("127.0.0.1", "localhost"), "Use an isolated loopback Compose gateway"
ADMIN_PASSWORD = os.environ["CZTC_E2E_ADMIN_PASSWORD"]
MEMBER_PASSWORD = "E2eOnly9!" + uuid4().hex
RUN = uuid4().hex[:7]
TITLE = f"虚构测试双打 {RUN}"
VENUE = f"虚构测试场馆 {RUN}"
TZ = timezone(timedelta(hours=8))


def request(client, method, path, data=None):
    headers = {"Idempotency-Key": str(uuid4()), "X-Club-Request": "1", "Origin": BASE}
    response = client.fetch(BASE + path, method=method, headers=headers, data=data)
    assert response.ok, (response.status, response.text())
    return response.json()


def login(page, username, password=MEMBER_PASSWORD, path="/login"):
    page.goto(BASE + path, wait_until="networkidle")
    page.locator('input[autocomplete="username"]').fill(username)
    page.locator('input[autocomplete="current-password"]').fill(password)
    page.get_by_role("button", name="登录", exact=True).click()


def admin_login(page):
    login(page, "admin", ADMIN_PASSWORD, "/admin/login")
    expect(page.get_by_role("heading", name="俱乐部维护")).to_be_visible()
    expect(page.get_by_role("heading", name="待审核会员")).to_be_visible()


def create_venue(page):
    page.get_by_role("button", name="场馆管理", exact=True).click()
    page.get_by_role("button", name="新增场馆", exact=True).click()
    for label, value in (
        ("场馆名称", VENUE), ("行政区", "测试区"), ("详细地址", "虚构地点，仅测试"),
        ("纬度（WGS84）", "31.8"), ("经度（WGS84）", "119.9"),
    ):
        page.get_by_label(label, exact=True).fill(value)
    page.get_by_role("button", name="保存场馆", exact=True).click()
    expect(page.get_by_role("heading", name=VENUE, exact=False)).to_be_visible()
    card = page.locator("article").filter(has=page.get_by_role("heading", name=VENUE, exact=False))
    card.get_by_role("button", name="新增场地类型", exact=True).click()
    page.get_by_label("场地类型", exact=True).fill("测试硬地")
    page.get_by_label("地面类型", exact=True).fill("硬地")
    page.get_by_role("button", name="保存场地类型", exact=True).click()
    expect(card.get_by_text("测试硬地", exact=False)).to_be_visible()


def seed_members(client, invite):
    for index in range(5):
        username = f"e2e-player-{index}-{RUN}"
        data = {"username": username, "name": f"虚构球友 {index} {RUN}", "password": MEMBER_PASSWORD,
                "tennis_level": 3.5, "district": "测试区", "invite_code": invite}
        assert request(client, "POST", "/api/club/apply", data=data)["membership"] == "active"


def mobile_page(browser):
    return browser.new_context(viewport={"width": 430, "height": 932}, is_mobile=True, has_touch=True,
                               device_scale_factor=3, timezone_id="Asia/Shanghai", ignore_https_errors=True).new_page()


def verify_no_overflow(page):
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"), page.url


def verify_browser_share_button(browser, owner, detail_url):
    with browser.new_context(viewport={"width": 390, "height": 844}, ignore_https_errors=True) as context:
        context.add_cookies(owner.context.cookies())
        page = context.new_page()
        invite_url = f"{BASE}/share/events/{detail_url.rsplit('/', 1)[-1]}/test-invite"
        page.add_init_script("navigator.share = data => { window.systemShare = data; return Promise.resolve(); };")
        page.route("**/api/club/events/*/share", lambda route: route.fulfill(json={
            "url": invite_url, "image": f"{BASE}/club-share.webp",
        }))
        page.goto(detail_url, wait_until="networkidle")
        page.get_by_role("button", name="分享链接").click()
        result = page.evaluate("window.systemShare")
        assert result["url"] == invite_url and result["title"] == TITLE
        assert VENUE in result["text"] and "1/4" not in result["text"]
        assert page.request.get(f"{BASE}/club-share.webp").headers["content-type"] == "image/webp"


def verify_wechat_share(browser, owner, first_url, start):
    session = [cookie for cookie in owner.context.cookies() if cookie["name"] == "club_member_session"]
    first_id = urlsplit(first_url).path.rsplit("/", 1)[-1]
    venue_id = request(owner.request, "GET", "/api/club/events/" + first_id)["venue_id"]
    second_title = f"虚构第二场单打 {RUN}"
    second_id = request(owner.request, "POST", "/api/club/events", {
        "title": second_title, "format": "单打", "venue_id": venue_id, "max_num": 2,
        "level_min": 3.0, "level_max": 4.0, "open_time": (start + timedelta(hours=2)).isoformat(),
        "close_time": (start + timedelta(hours=3)).isoformat(),
    })["id"]
    second_url = f"{BASE}/main/events/{second_id}"

    for platform in ("iPhone", "Android"):
        with browser.new_context(user_agent=f"Mozilla/5.0 ({platform}) MicroMessenger/8.0.81",
                                 viewport={"width": 430, "height": 932}, is_mobile=True, has_touch=True,
                                 ignore_https_errors=True) as context:
            context.add_cookies(session)
            page = context.new_page()
            signed = []

            def fake_sign(route):
                signed.append(route.request.post_data_json["url"])
                route.fulfill(json={"enabled": True, "appId": "mock", "signature": "example",
                                    "nonceStr": "n", "timestamp": 1})

            page.route("**/api/wechat/js-sdk", fake_sign)
            page.route("**/api/club/events/*/share", lambda route: route.fulfill(json={"url": None}))
            page.route("https://res.wx.qq.com/open/js/jweixin-1.6.0.js", lambda route: route.fulfill(
                content_type="text/javascript", body="""
                  window.cards = [];
                  window.wx = {
                    config(d) {
                      if (!d.jsApiList.includes('updateAppMessageShareData')
                          || !d.jsApiList.includes('updateTimelineShareData')) throw Error('Missing JS API');
                    },
                    ready(cb) { cb() },
                    error() {},
                    updateAppMessageShareData(d) { window.cards.push(d); d.success() },
                    updateTimelineShareData(d) { d.success() },
                  };
                """))
            entry = "/main/events?source=wechat%20test"
            page.goto(BASE + entry, wait_until="networkidle")
            page.get_by_text(TITLE, exact=True).click()
            expect(page).to_have_url(first_url)
            page.get_by_role("button", name="分享球局").click()
            expect(page.get_by_text("请点微信右上角", exact=False)).to_be_visible()
            first = page.evaluate("window.cards.at(-1)")
            assert first["title"] == TITLE and first["link"] == first_url
            assert first["imgUrl"].startswith(BASE) and page.request.get(first["imgUrl"]).ok
            assert VENUE in first["desc"] and "双打" in first["desc"] and "1/4" not in first["desc"]

            page.get_by_role("navigation", name="会员导航").get_by_role("link", name="球局").click()
            page.get_by_text(second_title, exact=True).click()
            expect(page).to_have_url(second_url)
            page.get_by_role("button", name="分享球局").click()
            expect(page.get_by_text("请点微信右上角", exact=False)).to_be_visible()
            cards = page.evaluate("window.cards")
            assert cards[-1]["title"] == second_title and cards[-1]["link"] == second_url
            assert "单打" in cards[-1]["desc"] and "3.0–4.0" in cards[-1]["desc"]
            assert any(card["link"] == BASE + "/" for card in cards[1:-1])
            assert signed == ([BASE + entry] if platform == "iPhone" else [first_url, second_url])

            page.unroute("**/api/wechat/js-sdk", fake_sign)
            page.route("**/api/wechat/js-sdk", lambda route: route.fulfill(status=503, json={"detail": "unavailable"}))
            page.reload(wait_until="networkidle")
            page.get_by_role("button", name="分享球局").click()
            expect(page.get_by_text("卡片暂不可用", exact=False)).to_be_visible()
            expect(page.get_by_role("button", name="关闭报名")).to_be_visible()


def run():
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        admin = browser.new_page(viewport={"width": 1280, "height": 900}, ignore_https_errors=True)
        admin.on("dialog", lambda dialog: dialog.accept())
        owner = mobile_page(browser)
        pages = (admin, owner)
        try:
            admin_login(admin)
            admin.goto(BASE + "/admin/main/action/create", wait_until="networkidle")
            expect(admin).to_have_url(BASE + "/admin/main/club")
            expect(admin.get_by_text("历史总览", exact=True)).to_have_count(0)
            create_venue(admin)
            now = datetime.now(TZ)
            admin.get_by_role("button", name="邀请码", exact=True).click()
            admin.get_by_label("有效期（北京时间）").fill((now + timedelta(days=1)).strftime("%Y-%m-%dT%H:%M"))
            admin.get_by_label("可用次数").fill("10")
            admin.get_by_role("button", name="签发邀请码", exact=True).click()
            code = admin.get_by_label("新邀请码", exact=True)
            expect(code).to_have_value(re.compile(r"\S+"))
            invite = code.input_value()
            admin.context.grant_permissions(["clipboard-read", "clipboard-write"])
            admin.get_by_role("button", name="复制邀请码").click()
            expect(admin.get_by_text("邀请码已复制。", exact=True)).to_be_visible()
            assert admin.evaluate("navigator.clipboard.readText()") == invite
            seed_members(admin.request, invite)
            username = "e2e-owner-" + RUN
            owner.goto(BASE + "/register", wait_until="networkidle")
            for field, value in (("账号", username), ("密码", MEMBER_PASSWORD), ("确认密码", MEMBER_PASSWORD),
                                 ("昵称", "虚构发起人 " + RUN), ("邀请码", invite)):
                owner.get_by_label(field, exact=True).fill(value)
            owner.get_by_label("自评水平").select_option("3.5")
            owner.get_by_role("button", name="注册会员").click()
            expect(owner.get_by_role("heading", name="注册成功")).to_be_visible()
            owner.get_by_role("link", name="进入俱乐部").click()
            admin.get_by_role("button", name="刷新状态").click()
            expect(admin.get_by_text("剩余 4 / 10 次", exact=False)).to_be_visible()
            admin.get_by_role("button", name="停用邀请码").click()
            expect(admin.get_by_text("暂无邀请码。", exact=True)).to_be_visible()
            expect(owner.get_by_role("heading", name="球局", exact=True)).to_be_visible()
            date_field = owner.get_by_label("日期", exact=True)
            district_field = owner.get_by_label("区域", exact=True)
            assert date_field.bounding_box()["x"] + date_field.bounding_box()["width"] < district_field.bounding_box()["x"]
            owner.get_by_role("button", name="更多筛选").click()
            expect(owner.get_by_role("combobox", name="球局类型", exact=True)).to_be_visible()
            tab = owner.get_by_role("navigation", name="会员导航")
            expect(tab.get_by_role("link")).to_have_text(["球局", "场馆", "发起", "我的"])
            verify_no_overflow(owner)
            tab.get_by_role("link", name="场馆").click()
            owner.get_by_role("link", name=VENUE, exact=False).click()
            expect(owner.get_by_text("节假日未列明已核实", exact=False)).to_be_visible()
            owner.get_by_role("button", name="查看地图").click()
            expect(owner.locator("iframe.club-map")).to_have_attribute("src", re.compile("openstreetmap"))
            owner.get_by_role("link", name="在这发起球局").click()
            expect(owner.get_by_role("combobox", name="场馆", exact=True).locator("option:checked")).to_have_text(VENUE)
            expect(owner.get_by_label("人数上限（含你）")).to_have_value("4")
            owner.get_by_label("球局名称").fill(TITLE)
            owner.get_by_label("场地类型").select_option(label="测试硬地")
            start = now + timedelta(hours=5)
            owner.get_by_label("开始时间（北京时间）").fill(start.strftime("%Y-%m-%dT%H:%M"))
            owner.get_by_label("结束时间（北京时间）").fill((start + timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M"))
            owner.get_by_label("预计最低费用（元/人）").fill("28")
            owner.get_by_role("button", name="发布球局").click()
            expect(owner.get_by_role("heading", name=TITLE)).to_be_visible()
            expect(owner.get_by_text("1/4", exact=True)).to_be_visible()
            share_url = owner.url
            verify_no_overflow(owner)
            owner.context.grant_permissions(["clipboard-read", "clipboard-write"])
            owner.get_by_role("button", name="复制链接").click()
            expect(owner.get_by_text("链接已复制", exact=False)).to_be_visible()
            copied = owner.evaluate("navigator.clipboard.readText()")
            assert copied == share_url or copied.startswith(BASE + "/share/events/")
            verify_browser_share_button(browser, owner, share_url)
            verify_wechat_share(browser, owner, share_url, start)

            participants = []
            for index in range(5):
                page = mobile_page(browser)
                pages = (*pages, page)
                page.goto(share_url, wait_until="networkidle")
                expect(page.get_by_role("heading", name=TITLE)).to_have_count(0)
                assert urlsplit(page.url).path == "/login"
                page.get_by_label("账号", exact=True).fill(f"e2e-player-{index}-{RUN}")
                page.get_by_label("密码", exact=True).fill(MEMBER_PASSWORD)
                page.get_by_role("button", name="登录", exact=True).click()
                expect(page).to_have_url(share_url)
                if index < 3:
                    page.get_by_role("button", name="直接报名").click()
                    expect(page.get_by_text("你已报名这场球局。")).to_be_visible()
                else:
                    button = page.get_by_role("button", name="加入候补")
                    expect(button).to_be_disabled()
                    page.get_by_role("checkbox", name="我同意有空位时按候补顺序自动补位").check()
                    button.click()
                    expect(page.get_by_text(f"你在候补队列第 {index - 2} 位。")).to_be_visible()
                participants.append(page)
            participants[0].get_by_role("button", name="退出报名").click()
            expect(participants[0].get_by_text("已退出。", exact=True)).to_be_visible()
            participants[3].reload(wait_until="networkidle")
            expect(participants[3].get_by_text("你已报名这场球局。")).to_be_visible()
            participants[4].reload(wait_until="networkidle")
            expect(participants[4].get_by_text("你在候补队列第 1 位。")).to_be_visible()

            owner.reload(wait_until="networkidle")
            owner.get_by_role("link", name="编辑球局").click()
            expect(owner.get_by_label("球局名称")).to_be_disabled()
            owner.get_by_label("活动说明").fill("虚构测试：场地说明已调整")
            owner.get_by_role("button", name="保存修改").click()
            expect(owner.get_by_text("虚构测试：场地说明已调整")).to_be_visible()
            owner.get_by_role("button", name="取消球局", exact=True).click()
            owner.get_by_label("取消原因").fill("虚构测试结束")
            owner.get_by_role("button", name="确认取消并通知成员").click()
            expect(owner.get_by_text("已取消", exact=True)).to_be_visible()
            participants[3].get_by_role("link", name="站内通知").click()
            expect(participants[3].get_by_text("虚构测试结束", exact=False)).to_be_visible()
            expect(participants[3].get_by_text("候补已补位", exact=False)).to_be_visible()
            participants[3].get_by_role("button", name="标为已读").first.click()
            expect(participants[3].get_by_role("button", name="查看球局").first).to_be_visible()
            participants[3].get_by_role("button", name="查看球局").first.click()
            expect(participants[3]).to_have_url(share_url)
            expect(participants[3].get_by_text("已取消", exact=True)).to_be_visible()
            owner.goto(BASE + "/main/records", wait_until="networkidle")
            expect(owner).to_have_url(BASE + "/main/mine")
            expect(owner.get_by_text("历史功能", exact=True)).to_have_count(0)
            owner.get_by_role("link", name="账号设置").click()
            expect(owner.get_by_role("heading", name="账号设置")).to_be_visible()
            owner.get_by_text("修改联系方式", exact=True).click()
            owner.get_by_label("当前密码", exact=True).filter(visible=True).fill(MEMBER_PASSWORD)
            owner.get_by_label("找回邮箱").fill("member@example.test")
            owner.get_by_role("button", name="保存联系方式").click()
            expect(owner.get_by_text("联系方式已保存。", exact=True)).to_be_visible()
            print("Mobile and admin browser acceptance passed: enrollment, sharing, deep-link login, FIFO, edits, cancellation and notifications")
        except Exception:
            directory = os.environ.get("CZTC_E2E_SCREENSHOTS")
            if directory:
                for index, page in enumerate(pages):
                    page.screenshot(path=os.path.join(directory, f"failure-{index}.png"), full_page=True)
            raise
        finally:
            browser.close()


if __name__ == "__main__":
    run()
