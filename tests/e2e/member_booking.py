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


def request(client, method, path, token=None, data=None):
    headers = {"X-Club-Token": token} if token else {}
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
    return next(cookie["value"] for cookie in page.context.cookies() if cookie["name"] == "admin_token")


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


def seed_members(client, token, invite):
    for index in range(5):
        username = f"e2e-player-{index}-{RUN}"
        data = {"username": username, "name": f"虚构球友 {index} {RUN}", "password": MEMBER_PASSWORD,
                "tennis_level": 3.5, "district": "测试区", "invite_code": invite}
        request(client, "POST", "/api/club/apply", data=data)
    rows = request(client, "GET", "/admin/api/club/members?membership=pending", token)["items"]
    for row in rows:
        if row["username"].startswith("e2e-player-") and row["username"].endswith(RUN):
            request(client, "POST", f"/admin/api/club/members/{row['id']}/membership", token, {"action": "approve"})


def mobile_page(browser):
    return browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True,
                               device_scale_factor=2, timezone_id="Asia/Shanghai").new_page()


def verify_no_overflow(page):
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"), page.url


def run():
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        admin = browser.new_page(viewport={"width": 1280, "height": 900})
        owner = mobile_page(browser)
        pages = (admin, owner)
        try:
            admin_token = admin_login(admin)
            create_venue(admin)
            now = datetime.now(TZ)
            invite = request(admin.request, "POST", "/admin/api/club/invites", admin_token, {
                "expires": (now + timedelta(days=1)).isoformat(), "max_uses": 10,
            })["code"]
            seed_members(admin.request, admin_token, invite)
            username = "e2e-owner-" + RUN
            owner.goto(BASE + "/register", wait_until="networkidle")
            for field, value in (("账号", username), ("密码", MEMBER_PASSWORD), ("昵称", "虚构发起人 " + RUN), ("邀请码", invite)):
                owner.get_by_label(field, exact=True).fill(value)
            owner.get_by_label("自评水平").select_option("3.5")
            owner.get_by_role("button", name="提交申请").click()
            expect(owner.get_by_text("入会申请已提交", exact=False)).to_be_visible()
            login(owner, username)
            expect(owner.get_by_text("会员状态：待审核")).to_be_visible()
            owner.goto(BASE + "/main/venues")
            expect(owner).to_have_url(BASE + "/main/mine")
            pending = next(cookie["value"] for cookie in owner.context.cookies() if cookie["name"] == "token")
            assert owner.request.get(BASE + "/api/club/venues", headers={"X-Club-Token": pending}).status == 403
            admin.get_by_role("button", name="会员管理", exact=True).click()
            admin.get_by_label("搜索会员").fill(username)
            admin.get_by_role("button", name="查询").click()
            admin.get_by_role("button", name="通过申请").click()
            expect(admin.get_by_text("会员状态已更新。")).to_be_visible()

            login(owner, username)
            expect(owner.get_by_role("heading", name="球局", exact=True)).to_be_visible()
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
            assert owner.evaluate("navigator.clipboard.readText()") == share_url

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
            print("Mobile and admin browser acceptance passed: enrollment, venue prefill, 1/4, deep-link login, FIFO, edits, cancellation and notifications")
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
