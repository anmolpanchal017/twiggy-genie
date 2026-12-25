import { chromium } from "playwright";
import assert from "node:assert/strict";
if (process.env.TWIGGY_LOCAL_TEST !== "1")
  throw Error(
    "Only run against isolated scripts.demo with TWIGGY_LOCAL_TEST=1",
  );
const browser = await chromium.launch({
  executablePath: process.env.CHROME_BIN || undefined,
  args: process.env.CHROME_BIN ? ["--no-sandbox"] : [],
});
const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
page.setDefaultTimeout(12000);
page.on("pageerror", (e) => console.error("Page error", e.message));
const click = (name) =>
  page.getByRole("button", { name, exact: true }).first().click();
const snap = async (name) => {
  if (process.env.SHOTS)
    await page.screenshot({ path: process.env.SHOTS + "/" + name + ".png" });
};
try {
  await page.goto("http://127.0.0.1:3000");
  await page.locator(".card").first().waitFor();
  await page.evaluate(() => document.fonts.ready);
  await snap("home");
  await page.setViewportSize({ width: 390, height: 844 });
  await page.waitForTimeout(350);
  await snap("mobile");
  assert(await page.evaluate(() => document.body.scrollWidth <= innerWidth));
  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.locator(".heart").first().click();
  await click("Saved");
  await page.locator("article").first().waitFor();
  await click("Discover");
  await click("North Indian");
  await page.waitForTimeout(350);
  await page.locator(".card").first().click();
  await page.locator(".dish").first().waitFor();
  await page.waitForTimeout(400);
  await snap("menu");
  await page.getByLabel("Search this menu").fill("paneer");
  assert.match(await page.locator(".dish").first().innerText(), /paneer/i);
  await click("Close");
  await click("Try a demo");
  await click("Start demo");
  await page.getByText("₹500 budget").waitFor();
  const send = async (msg) => {
    await page.getByLabel("Ask Genie", { exact: true }).first().fill(msg);
    await click("Send to Genie");
  };
  await send("fruit custard under 300");
  await page.getByText("Yes, place order").waitFor();
  await page.locator("dialog .receipt .lineitem").waitFor();
  await page.waitForTimeout(350);
  await snap("chat");
  await click("Close");
  await click("Start group order");
  await click("Create invite");
  const invite = await page.getByLabel("Invite link").inputValue();
  const friend = await browser.newPage({
    viewport: { width: 375, height: 812 },
  });
  friend.setDefaultTimeout(12000);
  await friend.goto(invite);
  await friend.getByText("Try demo", { exact: true }).click();
  await friend.getByText("Start demo", { exact: true }).click();
  await friend.locator(".party .pick button").first().click();
  await friend.getByText(/You · 1/).waitFor();
  assert(
    await friend
      .locator("dialog")
      .evaluate((el) => el.scrollWidth <= el.clientWidth),
  );
  assert.equal(await friend.getByText(/Move picks/).count(), 0);
  await page.getByText(/Friend · 1/).waitFor();
  await page.getByText(/Move picks/).click();
  await page.locator("dialog").getByText("Review order").click();
  await page.locator("dialog .receipt .lineitem").first().waitFor();
  await friend.close();
  console.log(
    "PASS group invitation, guest pick, host merge and fresh preview",
  );
  await click("Yes, place order");
  await page
    .getByText(/Order placed for/)
    .first()
    .waitFor();
  await page.locator("dialog .status").waitFor();
  await page.locator("dialog .status .timeline").waitFor();
  await page.locator("dialog .composer input").fill("my favourites");
  await page.locator("dialog .send").click();
  await page.locator(".option").first().waitFor();
  assert.match(await page.locator(".option").first().innerText(), /Ordered 1/);
  await page.locator("dialog .status").getByText("Cancel order").click();
  await page
    .locator("dialog .status")
    .getByText("Confirm cancellation")
    .click();
  await page
    .locator("dialog")
    .getByText(/CANCELLED/)
    .first()
    .waitFor();
  await click("Close");
  await page.getByRole("button", { name: "Dismiss order" }).click();
  assert.equal(await page.locator("aside .status").count(), 0);
  await click("Orders");
  await page.locator(".order").first().waitFor();
  await click("Discover");
  await click("Search restaurants");
  await page.getByLabel("Search dishes").fill("paneer");
  await click("Search");
  await page.waitForTimeout(500);
  await page.locator("article .card").first().click();
  await page.locator(".dish").first().waitFor();
  assert.match(await page.locator(".dish").first().innerText(), /paneer/i);
  await click("Add");
  await page.locator("aside .step").waitFor();
  await page.locator("aside .step button").first().click();
  await page.locator("aside .empty").waitFor();
  const mobile = await browser.newPage({
    viewport: { width: 375, height: 812 },
  });
  await mobile.goto("http://127.0.0.1:3000");
  await mobile.locator("article").first().waitFor();
  await mobile.locator(".hero input").fill("Show paneer under 300");
  await mobile.locator(".send").click();
  await mobile.getByText("Try demo", { exact: true }).click();
  await mobile.getByText("Start demo", { exact: true }).click();
  await mobile.locator("dialog .order").first().waitFor();
  assert(
    await mobile
      .locator("dialog")
      .evaluate((d) => d.scrollWidth <= d.clientWidth),
  );
  if (process.env.SHOTS)
    await mobile.screenshot({ path: process.env.SHOTS + "/mobilechat.png" });
  assert.doesNotMatch(
    await mobile.locator(".reply").last().innerText(),
    /Paneer/i,
  );
  await mobile.getByRole("button", { name: "Fastest", exact: true }).click();
  await mobile.getByText(/the fastest/).waitFor();
  const firstPage = await mobile.locator(".option b").allTextContents();
  await mobile
    .getByRole("button", { name: "More options", exact: true })
    .click();
  await mobile.getByText("Here are more matches.").waitFor();
  await mobile.locator(".option").first().waitFor();
  const secondPage = await mobile.locator(".option b").allTextContents();
  const clean = (x) => x.replace(/^\d+\. /, "");
  assert(!firstPage.map(clean).some((n) => secondPage.map(clean).includes(n)));
  await mobile.locator("dialog .composer input").fill("something sweet");
  await mobile.locator("dialog .send").click();
  await mobile
    .locator(".option")
    .filter({ hasText: /custard|rasmalai|jamun|brownie|chikki/i })
    .first()
    .waitFor();
  assert.equal(await mobile.locator(".receipt").count(), 0);
  console.log("PASS mobile more options, distinct cards and dessert category");
  await mobile.locator(".option").first().click();
  await mobile.getByText("Yes, place order").waitFor();
  // Simulate a missing microphone and a dictation provider saying "yes".
  // A transcript must never be submitted automatically.
  await mobile.evaluate(() => {
    Object.defineProperty(navigator, "mediaDevices", {
      value: {
        getUserMedia: async () => {
          throw Error("unavailable");
        },
      },
    });
    window.SpeechRecognition = class {
      start() {
        setTimeout(() => {
          this.onresult({ results: [[{ transcript: "yes" }]] });
          this.onend();
        }, 50);
      }
      stop() {}
    };
  });
  let submitted = 0;
  mobile.on("request", (r) => {
    if (r.url().endsWith("/web/chat")) submitted++;
  });
  await mobile.locator("dialog [aria-label='Record voice']").click();
  await mobile.locator("dialog .voiceRetry").click();
  await mobile.waitForFunction(
    () => document.querySelector("dialog .composer input")?.value === "yes",
  );
  await mobile.getByText("Yes, place order").waitFor();
  assert.equal(submitted, 0);
  console.log("PASS simulated voice retry requires manual submission");
  await mobile.close();
  console.log(
    "PASS guest, mobile, menu, demo, MCP chat, preview, approve, tracking, cancellation, orders",
  );
} catch (e) {
  console.log((await page.locator("body").innerText()).slice(-650));
  throw e;
} finally {
  await browser.close();
}
