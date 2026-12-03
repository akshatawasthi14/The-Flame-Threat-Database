import { expect, test } from "@playwright/test";

const PASSWORD = "Browser test password only";

async function login(page, name, workspace) {
  await page.getByLabel("Username").fill(name);
  await page.getByLabel("Password", { exact: true }).fill(PASSWORD);
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(page.getByRole("heading", { name: workspace, exact: true })).toBeVisible();
}

async function signOut(page) {
  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page.getByRole("heading", { name: "Sign in", exact: true })).toBeVisible();
}

async function report(page, account) {
  await page.getByLabel("What did you observe?").fill(account);
  await page.locator("input[name=location]").fill("Baxter Building");
  await page.locator("input[name=observed_at]").fill("2026-12-01T18:00");
  await page.getByRole("button", { name: "Submit report" }).click();
  const notice = page.getByText(/^Report #\d+ submitted\.$/);
  await expect(notice).toBeVisible();
  return Number((await notice.textContent()).match(/#(\d+)/)[1]);
}

test("all roles share an incident from submission to reassessment", async ({ page }) => {
  await page.route("https://tile.openstreetmap.org/**", (route) => route.fulfill({
    contentType: "image/png",
    body: Buffer.from("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVQIHWPYt3ftfwAJLgOG1z8o8wAAAABJRU5ErkJggg==", "base64"),
  }));
  await page.goto("/");
  await page.getByRole("button", { name: "Create a reporter account" }).click();
  await page.getByLabel("Username").fill("witness_e2e");
  await page.getByLabel("Password", { exact: true }).fill(PASSWORD);
  await page.getByRole("button", { name: "Register as reporter" }).click();
  const first = await report(page, "The east wing went dark.");
  await expect(page.locator("blockquote")).toHaveText("The east wing went dark.");
  await signOut(page);

  await login(page, "investigator_test", "Investigator");
  await page.getByRole("button", { name: new RegExp("Report #" + first) }).click();
  await page.getByRole("button", { name: "Generate Similar Incidents" }).click();
  await expect(page.getByText(/No relevant incidents found/)).toBeVisible();
  await page.getByLabel("Investigator summary").fill("East wing outage");
  await page.getByLabel("NYC borough").selectOption("Manhattan");
  await page.getByRole("button", { name: "Create incident and attach report" }).click();
  const assigned = page.getByText(/^Report #\d+ assigned to incident #\d+\.$/);
  await expect(assigned).toBeVisible();
  const incident = Number((await assigned.textContent()).match(/incident #(\d+)/)[1]);
  await signOut(page);

  await login(page, "witness_e2e", "Reporter");
  const second = await report(page, "The same corridor lost power.");
  await signOut(page);
  await login(page, "investigator_test", "Investigator");
  await page.getByRole("button", { name: new RegExp("Report #" + second) }).click();
  await page.getByRole("button", { name: "Generate Similar Incidents" }).click();
  await expect(page.getByText(/Possible same event/)).toBeVisible();
  await page.getByRole("button", { name: "Review incident #" + incident }).click();
  await expect(page.getByText("The east wing went dark.", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Attach to existing incident" }).click();
  await expect(page.getByText(`Report #${second} assigned to incident #${incident}.`)).toBeVisible();
  await signOut(page);

  await login(page, "analyst_test", "Analyst review");
  await page.getByRole("button", { name: new RegExp(`Incident #${incident}.*New evidence`) }).click();
  await page.locator("input[name=impact_level]").fill("8");
  await page.locator("input[name=energy_intensity]").fill("7");
  await page.locator("input[name=source_reliability]").fill("0.8");
  await page.getByRole("button", { name: "Generate threat suggestion" }).click();
  await page.getByLabel("Final threat level").selectOption("High");
  await page.getByLabel("Review reason", { exact: true }).fill("Two witnesses verified the interruption.");
  await page.getByRole("button", { name: "Save assessment" }).click();
  await expect(page.getByText("Assessment review saved.")).toBeVisible();
  await page.getByRole("button", { name: "Find related incidents and villains" }).click();
  await expect(page.getByText(/One similar historical case has a confirmed link/)).toBeVisible();
  await page.getByLabel("Review reason", { exact: true }).fill("Reviewed the archive and current evidence.");
  await page.getByRole("button", { name: "Confirm villain link" }).click();
  await expect(page.getByText("Villain link review saved.")).toBeVisible();
  await signOut(page);

  await login(page, "admin_test", "Staff accounts");
  await page.getByLabel("Username").fill("leader_e2e");
  await page.getByLabel("Initial password").fill(PASSWORD);
  await page.locator("select[name=role]").selectOption("leader");
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page.getByText("Created leader account for leader_e2e.")).toBeVisible();
  await signOut(page);

  await login(page, "leader_e2e", "Leader dashboard");
  await expect(page.locator(".leaflet-overlay-pane path").first()).toBeVisible();
  await page.getByRole("button", { name: /Flux Test Warden.*2 linked incidents/ }).click();
  await expect(page.getByRole("heading", { name: "Flux Test Warden", exact: true })).toBeVisible();
  await page.getByLabel(/Borough/).selectOption("Manhattan");
  await page.getByRole("button", { name: "Apply filters" }).click();
  await expect(page.getByText("1 incident", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Incident #" + incident, exact: true }).click();
  await page.getByLabel("Reason for reassessment").fill("Revisit timing across both accounts.");
  await page.getByRole("button", { name: "Request reassessment" }).click();
  await expect(page.getByText(/Leader request.*Revisit timing/)).toBeVisible();
  await page.setViewportSize({ width: 390, height: 844 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  await signOut(page);
  await login(page, "analyst_test", "Analyst review");
  await expect(page.getByRole("button", { name: new RegExp(`Incident #${incident}.*New evidence`) })).toBeVisible();
});
