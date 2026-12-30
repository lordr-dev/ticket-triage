"""Browser tests for the Linear hand-off. Linear's API is mocked; no key or account needed.
Run: pip install playwright && python tests/test_linear.py   (CHROME=/path/to/chrome to use an installed browser)"""
import datetime, json, os, pathlib
from playwright.sync_api import sync_playwright

PAGE = pathlib.Path(__file__).parents[1].joinpath("index.html").as_uri()
CORS = {"Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "*"}
KEY = "lin_api_FAKEFAKEFAKE1234"

def main():
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=os.environ.get("CHROME"), args=["--no-sandbox"])
        calls, errors, mode = [], [], {"v": "ok"}
        dupes = {"v": [{"id": "u1", "identifier": "ENG-7", "title": "Data export and bulk tag editing <img src=x onerror=alert(1)>", "url": "javascript:alert(1)", "state": {"name": "Todo"}}]}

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

        def fresh(now=None):
            pg = b.new_page(timezone_id="America/Los_Angeles", locale="en-US")
            if now: pg.clock.install(time=now)
            pg.on("pageerror", lambda e: errors.append(str(e)))
            pg.on("dialog", lambda d: (errors.append("dialog: script ran"), d.dismiss()))
            pg.route("https://api.linear.app/**", handle)
            pg.goto(PAGE); calls.clear(); mode["v"] = "ok"
            return pg
        def sample(pg, i): pg.click(f'#queue [data-id="{i + 1}"]')
        def connect(pg):
            pg.click("#linOpen"); pg.fill("#linKey", KEY); pg.press("#linKey", "Enter"); pg.wait_for_selector("#linTeamRow:not([hidden])")
        def accept(pg): pg.click("#actAccept"); pg.wait_for_selector("#linCreate")
        def paste(pg, text): pg.click("#newBtn"); pg.fill("#ticket", text); pg.wait_for_timeout(300)
        out = lambda pg: pg.inner_text("#panel")
        row = lambda pg, i: pg.inner_text(f'#queue [data-id="{i + 1}"]')
        made = lambda: [c[0]["variables"]["input"] for c in calls if "TriageCreate" in c[0]["query"]]
        n = 0
        def ok(cond, name):
            nonlocal n; assert cond, "FAILED: " + name; n += 1; print("ok ", name)

        # Drafting
        pg = fresh(); sample(pg, 2)
        ok(pg.input_value("#linTitle") == "Data export hangs, then returns 502", "title comes from the subject")
        body = pg.input_value("#linBody")
        ok("> Hi, I'm Priya" in body and "**HTTP codes:** 502" in body and "#48213" in body, "customer's words and details carried over")
        ok("Steps to reproduce" in body and "Console / network errors" not in body, "only unanswered questions are listed")
        ok(pg.input_value("#linType") == "bug" and not calls, "bug by default, no requests before connecting")
        ok(pg.input_value("#linPriority") == "3", "failed export is Medium, not Low")
        sample(pg, 4); ok(pg.input_value("#linPriority") == "4", "how-to about failed deliveries stays Low")
        sample(pg, 0); ok(pg.input_value("#linTitle") == "SSO login down for entire company" and pg.input_value("#linPriority") == "1", "URGENT prefix dropped, P1 becomes Urgent")
        sample(pg, 3); ok(pg.input_value("#linTitle") == "Bulk tag editing" and pg.input_value("#linType") == "feature", "feature request typed correctly")
        paste(pg, "Subject: Error for a@b.co\n\nError on save. Card 4242 4242 4242 4242, call (916) 555-0100, key sk_live_abcdefgh1234, mail a@b.co. Order #48213")
        t = pg.input_value("#linTitle") + pg.input_value("#linBody")
        ok(not any(x in t for x in ["a@b.co", "4242", "555-0100", "sk_live"]) and "#48213" in t, "contact details, cards and keys removed; order ID kept")
        paste(pg, "<img src=x onerror=alert(1)> is broken"); ok(pg.locator("#app img").count() == 0, "ticket HTML is escaped")

        # Clear to a first-time visitor
        pg = fresh(); sample(pg, 0); summary = lambda: pg.inner_text("#summary")
        ok("Sample tickets" in pg.inner_text("#intro"), "page says what it is and what to do")
        ok(pg.inner_text("#ticketHead") == "URGENT: SSO login down for entire company" and "Subject:" not in pg.inner_text("#ticketView"), "customer's subject is the heading, not repeated")
        ok(all(x in summary() for x in ["Urgent", "Login / SSO", "Reply within 1 hour", "file in Linear", "Identity"]), "result and suggestion stated up front")
        prim = lambda: pg.eval_on_selector_all("#actions .primary", "e => e.map(x => x.id)")
        ok(prim() == ["actAccept"], "bug: filing is the highlighted action")
        sample(pg, 1); ok(prim() == ["actDecline"] and "keep in support" in summary(), "billing: keeping it in support is the highlighted action")
        ok("File in Linear" in pg.inner_text("#actions") and "Keep in support" in pg.inner_text("#actions"), "buttons say what they do")
        pg.select_option("#linPriority", "1"); ok("Urgent" in summary() and "1 hour" in summary() and pg.inner_text("#pSla") == "1 hour", "reply time follows a changed priority")
        ok("Urgent" in row(pg, 1), "queue spells out the priority")
        ok(pg.evaluate("['bad','warn','info'].every(c => { const k = getComputedStyle(document.querySelector('#legend .m-'+c)).borderBottomColor, m = document.querySelector('#ticketView .m-'+c); return !m || getComputedStyle(m).borderBottomColor === k }) && new Set([...document.querySelectorAll('#legend i')].map(e => getComputedStyle(e).borderBottomColor)).size === 3"), "underline key uses the same colours as the ticket")
        ok("Nothing" not in pg.inner_text("#askLead + #ask") and "nothing left to ask" in pg.inner_text("#askLead").lower(), "says so when nothing is missing")
        ok("points" in pg.inner_text("#why") and "7 or more" in pg.inner_text("#why"), "score explained")
        pg.click("#newBtn"); ok(pg.is_hidden("#results") and pg.is_hidden("#summary") and pg.is_hidden("#ticketProps") and pg.is_hidden("#actions"), "blank ticket shows no made-up results")
        pg.click("#editBtn"); ok(pg.inner_text("#count") == "5" and pg.locator("#queue .item").count() == 5, "blank ticket can be discarded")
        pg.click("#newBtn"); sample(pg, 0); ok(pg.locator("#queue .item").count() == 5, "leaving a blank ticket doesn't clutter the queue")
        pg.click("#newBtn"); pg.fill("#ticket", "Exports are not working"); pg.wait_for_timeout(300); ok(pg.is_visible("#results"), "results appear once there is text")
        sample(pg, 0); pg.click("#actDecline"); pg.click('[data-do="next"]'); ok(pg.inner_text("#tid") == "T-2", "one click to the next ticket after deciding")

        # Ask list: only what the customer hasn't already said
        ask = lambda pg: pg.inner_text("#ask")
        pg = fresh(); sample(pg, 2)
        ok("Console" not in ask(pg) and "Steps to reproduce" in ask(pg), "bug: error text given, steps still asked")
        ok("Console / network errors" in pg.inner_text("#askGiven"), "answered questions are listed as already given")
        paste(pg, "Our CSV export and download of the monthly export, job #48213, stops with a 502")
        ok("error code" not in ask(pg) and "job ID" not in ask(pg) and "Format" not in ask(pg) and "Data range" in ask(pg), "export: code, job ID and format given, range still asked")
        sample(pg, 1); ok(ask(pg) == "" and "could you send over" not in pg.input_value("#reply"), "billing: invoice, card, date and amount all given, so nothing to ask")
        sample(pg, 0); ok("Identity provider" not in ask(pg) and "Which users" not in ask(pg) and "Browser" in ask(pg), "SSO: provider and scope given, browser still asked")
        ok("Your browser" in pg.input_value("#reply") and "Your identity provider" not in pg.input_value("#reply") and "Identity provider" not in pg.input_value("#linBody"), "reply and issue agree with the list")
        ok("timezone" in ask(pg) and "Exact time" not in ask(pg) and "Your timezone" in pg.input_value("#reply"), "9am with no timezone: the time is given, the timezone is still asked")
        for text, given in [("SSO login fails since 9am PT", True), ("SSO login fails since 14:00 UTC", True), ("SSO login fails since 9am Pacific time", True), ("SSO login fails since 9am, says IT", False)]:
            paste(pg, text); ok(("timezone" not in ask(pg)) == given, f"timezone {'found' if given else 'not found'}: {text}")
        sample(pg, 3); ok("handle it today" not in ask(pg), "feature: current workaround given")
        sample(pg, 4); ok("tried so far" not in ask(pg), "how-to: what they tried given")
        paste(pg, "I was charged twice on 11/14, please refund me")
        ok("Date of the charge" not in ask(pg) and "Amount of the charge" in ask(pg), "a date alone doesn't answer the amount")
        paste(pg, "The export failed. We pay $500 a month for this.")
        ok("error code" in ask(pg), "a price isn't an error code")
        paste(pg, "There is a bug, the page crashes. I haven't attached a screenshot and I can't get a HAR file.")
        ok("Screenshot" in ask(pg) and "HAR file" in ask(pg), "saying something is missing doesn't count as giving it")
        paste(pg, "There is a bug, the page crashes.\n1. Open settings\n2. Click save\nScreenshot attached. Here's a HAR file too.")
        ok("Steps" not in ask(pg) and "Screenshot" not in ask(pg) and "HAR" not in ask(pg), "steps, screenshot and HAR recognised")
        paste(pg, "Hi everyone, login is broken. We have 400 users on Safari.")
        ok("Which users" in ask(pg) and "Browser" in ask(pg), "a greeting, headcount or browser without a version isn't an answer")

        # Queue and keyboard
        pg = fresh()
        ok(pg.inner_text("#count") == "5" and "SSO login" in pg.inner_text("#queue .item >> nth=0"), "queue sorted by priority")
        pg.keyboard.press("j"); ok(pg.inner_text("#tid") == "T-2", "J moves down"); pg.keyboard.press("k"); ok(pg.inner_text("#tid") == "T-1", "K moves up")
        pg.keyboard.press("j"); pg.keyboard.press("2"); ok("Kept in support" in row(pg, 1) and pg.inner_text("#count") == "4" and not calls, "2 declines and sends nothing")
        pg.click('[data-do="reopen"]'); ok(pg.inner_text("#count") == "5", "declined ticket can return to triage")
        pg.keyboard.press("h"); pg.keyboard.press("Enter"); ok("Snoozed" in pg.inner_text("#queue") and pg.inner_text("#tid") == "T-3", "H then Enter snoozes and moves on")
        pg.click("#linTitle"); pg.keyboard.type("2hj1"); ok(pg.inner_text("#count") == "4" and "2hj1" in pg.input_value("#linTitle"), "typing in a field doesn't trigger shortcuts")
        sample(pg, 0); sample(pg, 2); ok("2hj1" in pg.input_value("#linTitle"), "edits stay with their ticket")

        # Snooze. The clock is faked: Tuesday 29 December 2026, 4:30 PM in Los Angeles
        at = lambda *a: datetime.datetime(*a, tzinfo=datetime.timezone(datetime.timedelta(hours=-8)))
        tues = at(2026, 12, 29, 16, 30)
        count = lambda pg: pg.inner_text("#count")
        pg = fresh(tues); pg.keyboard.press("h")
        ok(all(x in out(pg) for x in ["In 1 hour", "Tomorrow", "Next week"]) and count(pg) == "5", "H offers times and doesn't snooze yet")
        pg.keyboard.press("Escape"); ok(pg.is_hidden("#panel") and count(pg) == "5", "Escape backs out")
        pg.keyboard.press("h"); pg.click('[data-snooze="hour"]')
        ok("Back Tue, Dec 29, 5:30 PM" in row(pg, 0) and count(pg) == "4", "queue shows when it comes back")
        pg.fill("#reply", "half-written"); pg.clock.fast_forward("59:00"); ok(count(pg) == "4", "still snoozed a minute early")
        pg.clock.fast_forward("01:30"); ok(count(pg) == "5" and "Back from snooze" in row(pg, 0), "comes back on its own")
        ok(pg.inner_text("#tid") == "T-2" and pg.input_value("#reply") == "half-written", "a returning ticket doesn't interrupt the open one")
        sample(pg, 0); pg.evaluate("document.activeElement.blur()"); pg.keyboard.press("2")
        ok("Back from snooze" not in row(pg, 0), "the label clears once it's handled")
        pg = fresh(tues); pg.keyboard.press("h"); pg.click('[data-snooze="tomorrow"]'); ok("Wed, Dec 30, 9:00 AM" in row(pg, 0), "tomorrow means 9 AM")
        sample(pg, 1); pg.keyboard.press("h"); pg.click('[data-snooze="week"]'); ok("Mon, Jan 4, 9:00 AM" in row(pg, 1), "next week means Monday 9 AM")
        ok(pg.inner_text("#queue").index("Dec 30") < pg.inner_text("#queue").index("Jan 4"), "soonest snooze listed first")
        sample(pg, 1); ok("Mon, Jan 4" in out(pg), "open snoozed ticket says when"); pg.click('[data-do="reopen"]')
        pg.clock.fast_forward(240 * 3600_000); ok(count(pg) == "5" and "Back from snooze" not in row(pg, 1), "brought back early, it doesn't return twice")
        pg = fresh(at(2027, 1, 3, 10, 0)); pg.keyboard.press("h"); ok("Tomorrow" in out(pg) and "Next week" not in out(pg), "on Sunday, tomorrow and next week are one option")
        pg = fresh(tues); pg.keyboard.press("h"); pg.fill("#snoozeAt", "2026-12-29T16:00"); pg.click("#snoozeSet"); ok(count(pg) == "5" and "in the future" in pg.inner_text("#toast"), "a past time is refused")
        pg.fill("#snoozeAt", "2027-02-10T08:15"); pg.press("#snoozeAt", "Enter"); ok("Feb 10, 8:15 AM" in row(pg, 0), "custom time")
        [pg.clock.fast_forward(360 * 3600_000) for _ in range(2)]; ok(count(pg) == "4", "long snoozes aren't cut short")
        pg = fresh(tues)
        for _ in range(5): pg.keyboard.press("h"); pg.keyboard.press("Enter")
        ok(pg.is_visible("#none"), "everything can be snoozed"); pg.clock.fast_forward("01:01:00"); ok(count(pg) == "5" and pg.inner_text("#tid") == "T-1", "an empty inbox opens the first ticket back")

        # Linear
        pg = fresh(); sample(pg, 2); connect(pg)
        ok(calls[0][1]["authorization"] == KEY, "raw key in the header")
        ok(KEY not in pg.evaluate("JSON.stringify([{...localStorage},{...sessionStorage},document.cookie,location.href,document.documentElement.outerHTML,[...document.querySelectorAll('input,textarea')].map(e=>e.value)])"), "key not left in the page, URL, cookies or storage")
        pg.keyboard.press("Escape"); pg.evaluate("document.activeElement.blur()"); pg.keyboard.press("1"); pg.wait_for_selector("#linCreate")
        ok(not made(), "1 searches for duplicates before anything is filed")
        ok(pg.locator("#panel img").count() == 0 and pg.locator("#panel a").count() == 0, "hostile title escaped, javascript: link dropped")
        pg.fill("#linTitle", "Changed"); ok(pg.locator("#linCreate").count() == 0, "editing the title requires a new search")
        accept(pg); pg.select_option("#linTeam", "t2"); ok(pg.locator("#linCreate").count() == 0, "changing team requires a new search")
        pg.select_option("#linTeam", "t1"); accept(pg); pg.evaluate("const b=document.getElementById('linCreate'); b.click(); b.click()"); pg.wait_for_selector("#panel a")
        ok(len(made()) == 1 and made()[0]["labelIds"] == ["tb"] and made()[0]["teamId"] == "t1" and made()[0]["priority"] == 3, "double-click files once, team label preferred")
        ok("ENG-9" in out(pg) and pg.is_hidden("#actions") and "Filed in Linear" in row(pg, 2), "accepted ticket links its issue and locks")
        ok("passed this to our engineering team" in pg.input_value("#reply"), "reply tells the customer it was passed on")
        sample(pg, 1); accept(pg); ok("normally stay with Billing" in out(pg), "billing ticket warns before filing"); pg.click('[data-do="cancel"]')
        sample(pg, 3); pg.click("#actDupe"); ok(pg.locator("#actions .primary").count() == 0, "an open panel is the only thing highlighted"); pg.click("#panel [data-issue]"); pg.wait_for_selector("#panel a")
        ok(calls[-1][0]["variables"]["input"]["issueId"] == "u1" and "Duplicate" in row(pg, 3), "duplicate adds a comment to the existing issue")
        dupes["v"] = []; sample(pg, 0); accept(pg); ok("No likely duplicates" in out(pg), "no-match message")
        for m, want in [("limit", "rate limiting"), ("err200", "Title too long"), ("drop", "Check Linear before you retry")]:
            mode["v"] = m; pg.click("#linCreate"); pg.wait_for_selector("#panel .err"); ok(want in out(pg), f"error explained: {m}")
            mode["v"] = "ok"; pg.click('#panel [data-do="accept"]'); pg.wait_for_selector("#linCreate")
        pg.click("#linDisconnect"); ok(pg.is_hidden("#linTeamRow") and pg.locator("#linCreate").count() == 0, "disconnect clears the pending issue")
        pg = fresh(); mode["v"] = "auth"; pg.click("#linOpen"); pg.fill("#linKey", "bad"); pg.press("#linKey", "Enter"); pg.wait_for_selector("#panel .err")
        ok("didn't accept that key" in out(pg) and pg.is_visible("#linOpen"), "bad key explained")

        # Duplicate matches: Linear's search is loose, so unrelated results are held back
        issue = lambda n, title: {"id": f"i{n}", "identifier": f"ENG-{n}", "title": title, "url": f"https://linear.app/x/issue/ENG-{n}", "state": {"name": "Todo"}}
        onboarding = [issue(1, "Get familiar with Linear"), issue(2, "Set up your teams"), issue(3, "Connect your tools"), issue(4, "Import your data")]
        pg = fresh(); sample(pg, 2); connect(pg); dupes["v"] = onboarding + [issue(5, "Exports return 502 for large workspaces")]; accept(pg)
        ok("ENG-5" in out(pg) and not any(f"ENG-{n} " in out(pg) for n in (1, 2, 3, 4)), "unrelated results held back, real match kept")
        ok(calls[-1][0]["variables"]["first"] == 20, "asks Linear for enough results to filter")
        pg.click('[data-do="weaker"]'); ok("ENG-1 " in out(pg) and pg.locator("#panel [data-issue]").count() == 5, "held-back results can still be shown")
        pg.click('[data-do="cancel"]'); dupes["v"] = onboarding; accept(pg)
        ok("No likely duplicates" in out(pg) and "Show 4 weaker matches" in out(pg), "only unrelated results counts as no match")
        for text, title, want in [("Subject: SSO login down\n\nNobody can get in", "SSO broken", True), ("Subject: Webhook retries fail\n\nHelp", "Retry webhooks with backoff", True),
                                  ("Subject: Page crashes\n\nThe invoice PDF never finishes downloading", "Invoice PDF download", True), ("Subject: Page crashes\n\nOur team uses other tools", "Connect your tools", False)]:
            pg.click('[data-do="cancel"]'); dupes["v"] = [issue(8, title)]; paste(pg, text); accept(pg)
            ok(("ENG-8" in out(pg)) == want, f"'{title}' {'matches' if want else 'does not match'} its ticket")

        # Demo
        pg = fresh(); sample(pg, 2); pg.keyboard.press("1"); pg.click("#linDemo"); pg.wait_for_selector("#panel .match")
        ok("DEMO-12" in out(pg) and not calls, "demo finds the export duplicate with no network calls")
        ok("New issue:" in out(pg), "panel says what will be filed")
        pg.click("#linCreate"); pg.wait_for_selector("text=would have created"); ok("Nothing was sent" in out(pg), "demo result says nothing was sent"); ok(not calls, "demo never claims a real issue")
        for w in (1360, 1121, 1000, 800, 375, 320):
            pg.set_viewport_size({"width": w, "height": 800}); ok(pg.evaluate("document.documentElement.scrollWidth<=innerWidth && [...document.querySelectorAll('.bar,#actions,#docScroll')].every(e=>e.scrollWidth<=e.clientWidth+1)"), f"no sideways scroll at {w}px")
        ok(not errors, f"no page errors {errors}")
        print(f"\n{n} checks passed"); b.close()

if __name__ == "__main__": main()
