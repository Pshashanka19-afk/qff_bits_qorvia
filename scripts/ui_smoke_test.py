"""OPTIONAL end-to-end browser test (needs:  pip install playwright  and  python -m playwright install chromium).
Start the app first (python run.py) in another terminal, then:  python scripts/ui_smoke_test.py"""
import re, sys
from playwright.sync_api import sync_playwright
BASE = "http://127.0.0.1:5000"
errors, results = [], []
def check(name, cond, extra=""):
    results.append((name, bool(cond), extra)); print(("PASS " if cond else "FAIL ") + name + (" | " + str(extra) if extra else ""))

with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={"width": 1366, "height": 900})
    pg.on("pageerror", lambda e: errors.append("pageerror: " + str(e)))
    pg.on("console", lambda m: errors.append("console." + m.type + ": " + m.text) if m.type in ("error",) else None)
    pg.on("requestfailed", lambda r: errors.append("requestfailed: " + r.url))

    # ---- intro (real timing), screenshots
    pg.goto(BASE + "/")
    pg.wait_for_timeout(900);  pg.screenshot(path="docs/screenshots/s_intro1.png")
    pg.wait_for_timeout(2400); pg.screenshot(path="docs/screenshots/s_intro2.png")
    pg.wait_for_timeout(1800); pg.screenshot(path="docs/screenshots/s_intro3.png")
    check("intro visible at start", pg.is_visible("#intro"))
    pg.click("#btn-skip-intro"); pg.wait_for_timeout(900)
    check("skip hides intro", not pg.is_visible("#intro"))

    # ---- fast mode for logic tests
    pg.goto(BASE + "/?fast")
    check("intro absent in fast mode", not pg.is_visible("#intro"))
    check("start button enabled", pg.is_enabled("#btn-start"))
    check("chat locked at start", pg.is_disabled("#msg-input") and pg.is_disabled("#btn-send"))
    pg.screenshot(path="docs/screenshots/s_story_idle.png")

    # ---- no Eve, accepted
    pg.click("#btn-start")
    pg.wait_for_selector("#status-banner.ok", timeout=30000)
    check("accepted banner", "KEY ACCEPTED" in pg.inner_text("#status-banner"), pg.inner_text("#status-banner")[:90])
    check("stage phase accepted", pg.get_attribute("#stage", "data-phase") == "accepted")
    check("chat unlocked", pg.is_enabled("#msg-input") and pg.is_enabled("#btn-send"))
    check("mini stats shown with fingerprints", "Alice key fp" in pg.inner_text("#mini-stats"), pg.inner_text("#mini-stats").replace("\n"," "))

    # typing reaction
    pg.click("#msg-input")
    pg.keyboard.type("H", delay=0)
    pg.wait_for_timeout(5)
    pose1 = pg.get_attribute("#alice", "data-pose")
    pg.keyboard.type("ello Bob", delay=30)
    pg.wait_for_timeout(120)
    pose2 = pg.get_attribute("#alice", "data-pose")
    check("Alice looks at phone when typing starts", pose1 in ("look-phone", "typing"), pose1)
    check("Alice is typing while keys arrive", pose2 in ("typing", "look-phone"), pose2)
    check("Alice phone mirrors text", "Hello Bob" in pg.inner_text("#alice .pt"), pg.inner_text("#alice .pt"))
    pg.screenshot(path="docs/screenshots/s_typing.png")
    pg.keyboard.press("Enter")
    pg.wait_for_selector("#chat-log .msg", timeout=20000)
    pg.wait_for_timeout(300)
    card = pg.inner_text("#chat-log .msg")
    check("message decrypted OK", "Decrypted OK" in card and "Hello Bob" in card)
    check("ciphertext not plaintext", pg.inner_text("#chat-log .msg code.ct") != "Hello Bob")
    check("Bob smiles after delivery", pg.get_attribute("#bob", "data-pose") == "smile-phone", pg.get_attribute("#bob", "data-pose"))
    check("Bob phone shows plaintext", "Hello Bob" in pg.inner_text("#bob .pt"))
    check("input cleared and re-enabled", pg.input_value("#msg-input") == "" and pg.is_enabled("#msg-input"))
    pg.screenshot(path="docs/screenshots/s_delivered.png")
    pg.click("#chat-log .msg .tamper-btn"); pg.wait_for_timeout(300)
    check("tamper shows auth failure", "Authentication FAILED" in pg.inner_text("#chat-log .msg .tamper-result"))

    # second message, other direction
    pg.select_option("#sender-select", "bob")
    pg.fill("#msg-input", "Hi Alice")
    pg.dispatch_event("#msg-input", "input")
    check("Bob types when he is sender", pg.get_attribute("#bob", "data-pose") in ("look-phone", "typing"), pg.get_attribute("#bob", "data-pose"))
    pg.click("#btn-send")
    pg.wait_for_function("document.querySelectorAll('#chat-log .msg').length === 2", timeout=20000)
    check("bob->alice message OK", "Hi Alice" in pg.inner_text("#chat-log .msg") and "Bob → Alice" in pg.inner_text("#chat-log .msg"))
    pg.select_option("#sender-select", "alice")

    # empty message does nothing
    pg.fill("#msg-input", "   "); pg.click("#btn-send"); pg.wait_for_timeout(200)
    check("blank message ignored", pg.locator("#chat-log .msg").count() == 2)

    # ---- Lab
    pg.click(".tab[data-view=lab]"); pg.wait_for_selector("#circuits pre", timeout=10000)
    check("lab visible with counts", pg.inner_text("#count-sent") == "2048", pg.inner_text("#count-sifted"))
    check("protocol table 16 rows", pg.locator("#protocol-table tr").count() == 17)
    check("sample table has rows", pg.locator("#sample-table tr").count() > 1)
    check("gauge drawn", pg.locator("#qber-gauge svg").count() == 1)
    check("fingerprints match", pg.inner_text("#fp-alice") == pg.inner_text("#fp-bob") and len(pg.inner_text("#fp-alice")) == 8)
    check("6 circuit drawings", pg.locator("#circuits pre").count() == 6)
    pg.click("#btn-eve-view"); pg.wait_for_selector("#eve-view table", timeout=10000)
    ev = pg.inner_text("#eve-view")
    check("eve view shows ciphertexts, no plaintext", "Ciphertexts seen (2)" in ev and "Hello Bob" not in ev)
    pg.screenshot(path="docs/screenshots/s_lab.png", full_page=True)

    # ---- Trust
    pg.click(".tab[data-view=trust]")
    check("trust page shows limits", "authenticated" in pg.inner_text("#view-trust") and "not</b> physically" not in pg.inner_text("#view-trust"))
    pg.screenshot(path="docs/screenshots/s_trust.png", full_page=True)

    # ---- Eve on -> rejected
    pg.click(".tab[data-view=story]")
    pg.click(".switch")
    check("eve visible when toggled", pg.is_visible("#eve-wrap"))
    pg.screenshot(path="docs/screenshots/s_eve_idle.png")
    pg.click("#btn-start")
    pg.wait_for_selector("#status-banner.bad", timeout=30000)
    pg.wait_for_timeout(200)
    check("rejected banner", "EAVESDROPPER DETECTED" in pg.inner_text("#status-banner"), pg.inner_text("#status-banner")[:110])
    check("stage phase rejected", pg.get_attribute("#stage", "data-phase") == "rejected")
    check("chat locked after rejection", pg.is_disabled("#msg-input") and pg.is_disabled("#btn-send") and pg.is_disabled("#sender-select"))
    check("Eve alarm pose", pg.get_attribute("#eve", "data-pose") == "alarm", pg.get_attribute("#eve", "data-pose"))
    check("Alice and Bob worried", pg.get_attribute("#alice", "data-pose") == "worried" and pg.get_attribute("#bob", "data-pose") == "worried")
    check("chat log cleared for new session", pg.locator("#chat-log .msg").count() == 0)
    pg.screenshot(path="docs/screenshots/s_rejected.png")
    pg.click(".tab[data-view=lab]"); pg.wait_for_timeout(200)
    check("lab shows Eve columns", "Eve basis" in pg.inner_text("#protocol-table") and pg.locator("#protocol-table tr.err").count() >= 0)
    check("lab status rejected", "REJECTED" in pg.inner_text("#lab-status"))
    pg.screenshot(path="docs/screenshots/s_lab_eve.png", full_page=True)

    # ---- partial Eve slider
    pg.click(".tab[data-view=story]")
    pg.fill("#slider-eve-fraction", "50")
    check("slider label updates", pg.inner_text("#eve-frac-out") == "50%")

    # ---- Eve off, 256 qubits -> safe failure
    pg.click(".switch")
    check("eve hidden when off", not pg.is_visible("#eve-wrap"))
    pg.select_option("#select-n", "256")
    pg.click("#btn-start")
    pg.wait_for_selector("#status-banner.warn", timeout=30000)
    check("256 qubits fails safely", "SESSION FAILED" in pg.inner_text("#status-banner") and pg.is_disabled("#btn-send"), pg.inner_text("#status-banner")[:120])
    pg.screenshot(path="docs/screenshots/s_failed.png")

    # ---- Experiment
    pg.click(".tab[data-view=exp]")
    pg.select_option("#exp-n", "256"); pg.select_option("#exp-repeats", "2")
    pg.click("#btn-run-experiment")
    pg.wait_for_selector("#exp-chart svg", timeout=60000)
    check("experiment chart + 5 rows", pg.locator("#exp-table tr").count() == 6)
    pg.screenshot(path="docs/screenshots/s_exp.png", full_page=True)
    print(pg.inner_text("#exp-table"))
    b.close()

print("\nJS ERRORS:", errors if errors else "none")
fails = [r for r in results if not r[1]]
print("TOTAL %d, FAILED %d" % (len(results), len(fails)))
