"""Browser tests for the Linear hand-off. Linear's API is mocked; no key or account needed.
Run: pip install playwright && python tests/test_linear.py   (CHROME=/path/to/chrome to use an installed browser)"""
import json, os, pathlib
from playwright.sync_api import sync_playwright

PAGE = pathlib.Path(__file__).parents[1].joinpath("index.html").as_uri()
CORS = {"Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "*"}
KEY = "lin_api_FAKEFAKEFAKE1234"

def main():
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=os.environ.get("CHROME"), args=["--no-sandbox"])
        calls, errors, mode = [], [], {"v": "ok"}
        dupes = {"v": [{"id": "u1", "identifier": "ENG-7", "title": "<img src=x onerror=alert(1)>", "url": "javascript:alert(1)", "state": {"name": "Todo"}}]}

        def handle(route):
            if route.request.method == "OPTIONS":
                return route.fulfill(status=204, headers=CORS)
            body = route.request.post_data_json
            calls.append((body, route.request.headers))
            def send(data, status=200): route.fulfill(status=status, headers=CORS, content_type="application/json", body=json.dumps(data))
            if mode["v"] == "auth": return send({"errors": [{"message": "x", "extensions": {"code": "AUTHENTICATION_ERROR"}}]}, 400)
            if mode["v"] == "limit": return send({"errors": [{"message": "x", "extensions": {"code": "RATELIMITED"}}]}, 400)
            if mode["v"] == "err200": return send({"data": None, "errors": [{"message": "x", "extensions": {"userPresentableMessage": "Title too long"}}]})
            if mode["v"] == "drop": return route.abort()
            q = body["query"]
            if "TriageConnect" in q: return send({"data": {"teams": {"nodes": [{"id": "t1", "key": "ENG", "name": "Eng"}, {"id": "t2", "key": "PRD", "name": "Product"}]},
                "issueLabels": {"nodes": [{"id": "ws", "name": "Bug", "isGroup": False, "team": None}, {"id": "tb", "name": "bug", "isGroup": False, "team": {"id": "t1"}}, {"id": "g", "name": "Feature", "isGroup": True, "team": None}]}}})
            if "TriageSearch" in q: return send({"data": {"searchIssues": {"nodes": dupes["v"]}}})
            if "TriageCreate" in q: return send({"data": {"issueCreate": {"success": True, "issue": {"id": "n", "identifier": "ENG-9", "title": body["variables"]["input"]["title"], "url": "https://linear.app/x/issue/ENG-9"}}}})
            return send({"data": {"commentCreate": {"success": True, "comment": {"id": "c", "url": "https://linear.app/x/issue/ENG-7#c"}}}})

        def fresh():
            pg = b.new_page()
            pg.on("pageerror", lambda e: errors.append(str(e)))
            pg.on("dialog", lambda d: (errors.append("dialog: script ran"), d.dismiss()))
            pg.route("https://api.linear.app/**", handle)
            pg.goto(PAGE); calls.clear(); mode["v"] = "ok"
            return pg
        def sample(pg, i): pg.click(f'#chips button[data-i="{i}"]')
        def connect(pg): pg.fill("#linKey", KEY); pg.click("#linConnect"); pg.wait_for_selector("#linTeam option", state="attached")
        out = lambda pg: pg.inner_text("#linOut")
        n = 0
        def ok(cond, name):
            nonlocal n; assert cond, "FAILED: " + name; n += 1; print("ok ", name)

        pg = fresh(); sample(pg, 2)
        ok(pg.input_value("#linTitle") == "Data export hangs, then returns 502", "title comes from the subject")
        body = pg.input_value("#linBody")
        ok("> Hi, I'm Priya" in body and "**HTTP codes:** 502" in body and "#48213" in body, "customer's words and details carried over")
        ok("Steps to reproduce" in body and "Console / network errors" not in body, "only unanswered questions are listed")
        ok(pg.input_value("#linType") == "bug" and not calls, "bug by default, no requests before connecting")
        ok(pg.input_value("#linPriority") == "3", "failed export is Medium, not Low")
        pg.click('#chips button[data-i="4"]'); ok(pg.inner_text("#outPill").lower() == "p4", "how-to about failed deliveries stays Low")
        sample(pg, 0); ok(pg.input_value("#linTitle") == "SSO login down for entire company" and pg.input_value("#linPriority") == "1", "URGENT prefix dropped, P1 becomes Urgent")
        sample(pg, 3); ok(pg.input_value("#linTitle") == "Bulk tag editing" and pg.input_value("#linType") == "feature", "feature request typed correctly")
        sample(pg, 1); ok("probably isn't an engineering issue" in pg.inner_text("#linFit"), "billing ticket warns before filing")

        pg.fill("#ticket", "Subject: Error for a@b.co\n\nError on save. Card 4242 4242 4242 4242, call (916) 555-0100, key sk_live_abcdefgh1234, mail a@b.co. Order #48213"); pg.wait_for_timeout(350)
        t = pg.input_value("#linTitle") + pg.input_value("#linBody")
        ok(not any(x in t for x in ["a@b.co", "4242", "555-0100", "sk_live"]) and "#48213" in t, "contact details, cards and keys removed; order ID kept")

        pg = fresh(); sample(pg, 2); connect(pg)
        ok(calls[0][1]["authorization"] == KEY and pg.input_value("#linKey") == "", "raw key in header, field cleared")
        ok(KEY not in pg.evaluate("JSON.stringify([{...localStorage},{...sessionStorage},document.cookie,location.href,document.documentElement.outerHTML])"), "key not stored in the page, URL, cookies or storage")
        ok(pg.is_disabled("#linCreate"), "create locked until duplicates are checked")
        pg.click("#linCheck"); pg.wait_for_selector("#linOut button")
        ok(pg.locator("#linOut img").count() == 0 and pg.locator("#linOut a").count() == 0, "hostile title escaped, javascript: link dropped")
        pg.fill("#linTitle", "Changed"); ok(pg.is_disabled("#linCreate"), "editing the title requires a new check")
        pg.click("#linCheck"); pg.wait_for_selector("#linOut button"); pg.dblclick("#linCreate"); pg.wait_for_selector("#linOut a")
        made = [c[0]["variables"]["input"] for c in calls if "TriageCreate" in c[0]["query"]]
        ok(len(made) == 1 and made[0]["labelIds"] == ["tb"] and made[0]["teamId"] == "t1" and made[0]["priority"] in (1, 2, 3, 4), "double-click files once, team label preferred")
        ok("ENG-9" in out(pg) and pg.is_disabled("#linCreate"), "links the new issue and locks")
        sample(pg, 3); pg.click("#linCheck"); pg.wait_for_selector("#linOut button"); pg.click("#linOut button"); pg.wait_for_selector("#linOut a")
        ok(calls[-1][0]["variables"]["input"]["issueId"] == "u1" and "ENG-7" in out(pg), "adds a report to an existing issue")
        sample(pg, 2); dupes["v"] = []; pg.click("#linCheck"); pg.wait_for_selector("#linOut .finding.ok"); ok("No likely duplicates" in out(pg), "no-match message"); 

        for m, want in [("limit", "rate limiting"), ("err200", "Title too long"), ("drop", "Check Linear before you retry")]:
            mode["v"] = m; pg.click("#linCreate"); pg.wait_for_selector("#linOut .finding.bad"); ok(want in out(pg), f"error explained: {m}")
        pg = fresh(); sample(pg, 2); pg.evaluate("document.getElementById('linDemo').click(); loadSample(0)"); pg.wait_for_selector("#linReady:not([hidden])"); ok(True, "changing ticket mid-connect still connects")
        pg = fresh(); sample(pg, 2); mode["v"] = "auth"; pg.fill("#linKey", "bad"); pg.click("#linConnect"); pg.wait_for_selector("#linOut .finding.bad")
        ok("didn't accept that key" in out(pg) and pg.is_hidden("#linReady"), "bad key explained")

        pg = fresh(); sample(pg, 2); pg.click("#linDemo"); pg.wait_for_selector("#linReady:not([hidden])"); pg.click("#linCheck"); pg.wait_for_selector("#linOut button")
        ok("DEMO-12" in out(pg) and not calls, "demo finds the export duplicate with no network calls")
        sample(pg, 0); pg.click("#linCheck"); pg.wait_for_selector("#linOut button"); ok("DEMO-44" in out(pg), "demo finds the SSO duplicate")
        pg.click("#linCreate"); pg.wait_for_selector("#linOut .finding.ok"); ok("would have created" in out(pg), "demo never claims a real issue")
        for w in (1280, 375):
            pg.set_viewport_size({"width": w, "height": 900}); ok(pg.evaluate("document.documentElement.scrollWidth<=innerWidth"), f"no sideways scroll at {w}px")
        ok(not errors, f"no page errors {errors}")
        print(f"\n{n} checks passed"); b.close()

if __name__ == "__main__": main()
