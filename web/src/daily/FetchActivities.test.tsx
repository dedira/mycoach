/**
 * Tests of the button fetching the latest activities, against a simulated API answering
 * with the contract's records.
 */
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";

import { App } from "../App";
import type { Problem } from "../api/errors";
import { apiServer } from "../test/setup";
import { AFTER_ONE_POLL, STILL_TRYING } from "../test/waits";
import { activityPage, dueToday, fetchedActivity, fetchJob } from "../test/records";

/** What a fetch of the last 28 days brought: two activities, one set aside. */
const FETCHED = {
  since: "2026-10-31",
  until: "2026-11-27",
  activities: [fetchedActivity(), fetchedActivity({ source_id: "2" })],
  issues: { "1": [], "2": ["elevation_gain_too_steep" as const] },
  missing: {},
};

/** Reads failing before the query gives up: a first attempt and its two retries. */
const ATTEMPTS_OF_ONE_READ = 3;

/** What a start answers when the server is busy: it is not asked again by itself. */
const BUSY_START: Problem = { kind: "busy", detail: "The server is busy." };

/** What a fetch of one activity brought. */
const FETCHED_ONE = { ...FETCHED, activities: [fetchedActivity()], issues: { "1": [] } };

/** What a start answers when other days are being fetched. */
const CLASH: Problem = {
  kind: "conflict",
  detail: "Other days are being fetched; ask again once that fetch ends.",
};

/** What the last fetch answers when none was ever asked for. */
const NEVER_FETCHED: Problem = { kind: "not_found", detail: "No fetch was asked for yet." };

/**
 * Open the app on the daily view.
 */
function openDaily(): void {
  window.history.pushState({}, "", "/");
  render(<App retryDelayMs={0} />);
}

/**
 * Find the button fetching the latest activities.
 *
 * @returns The button.
 */
function fetchButton(): Promise<HTMLElement> {
  return screen.findByRole("button", { name: "Fetch activities" });
}

describe("FetchActivities", () => {
  it("fetches the latest activities, says what came, and reads the activities and the debrief again", async () => {
    let activityReads = 0;
    let todayReads = 0;
    let started = 0;
    apiServer.use(
      http.get("/api/v1/today", () => {
        todayReads += 1;
        return HttpResponse.json(dueToday());
      }),
      http.get("/api/v1/activities", () => {
        activityReads += 1;
        return HttpResponse.json(activityPage());
      }),
      http.post("/api/v1/fetches", () => {
        started += 1;
        return HttpResponse.json(fetchJob(), { status: 202 });
      }),
      http.get("/api/v1/fetches/f-1", () =>
        HttpResponse.json(fetchJob({ status: "succeeded", result: FETCHED })),
      ),
    );

    openDaily();
    const button = await fetchButton();
    await waitFor(() => {
      expect(activityReads).toBe(1);
      expect(todayReads).toBe(1);
    });
    fireEvent.click(button);

    expect(
      await screen.findByText(
        "Fetched 2 activities from Saturday 31 October to Friday 27 November, 1 set aside for impossible measurements.",
      ),
    ).toBeInTheDocument();
    expect(started).toBe(1);
    await waitFor(() => {
      expect(activityReads).toBeGreaterThan(1);
      expect(todayReads).toBeGreaterThan(1);
    });
  });

  it("fetches from the first day picked, or over the default window when none is", async () => {
    const bodies: string[] = [];
    apiServer.use(
      http.post("/api/v1/fetches", async ({ request }) => {
        bodies.push(await request.text());
        return HttpResponse.json(fetchJob(), { status: 202 });
      }),
      http.get("/api/v1/fetches/f-1", () =>
        HttpResponse.json(fetchJob({ status: "succeeded", result: FETCHED })),
      ),
    );

    openDaily();
    fireEvent.click(await fetchButton());
    await screen.findByText(/Fetched 2 activities/);
    fireEvent.change(screen.getByLabelText("Fetch since"), { target: { value: "2026-09-01" } });
    fireEvent.click(await fetchButton());

    await waitFor(() => {
      expect(bodies).toHaveLength(2);
    });
    expect(bodies[0]).toBe("");
    expect(JSON.parse(bodies[1] ?? "")).toEqual({ since: "2026-09-01" });
  });

  it("follows a fetch still running when the view opens, the button disabled meanwhile", async () => {
    let reads = 0;
    apiServer.use(
      http.get("/api/v1/fetches/latest", () => HttpResponse.json(fetchJob({ status: "running" }))),
      http.get("/api/v1/fetches/f-1", () => {
        reads += 1;
        const isDone = reads > 1;
        return HttpResponse.json(
          isDone
            ? fetchJob({ status: "succeeded", result: FETCHED })
            : fetchJob({ status: "running" }),
        );
      }),
    );

    openDaily();

    expect(await screen.findByText("Fetching activities.")).toBeInTheDocument();
    expect(await fetchButton()).toBeDisabled();
    expect(await screen.findByText(/Fetched 2 activities/, {}, AFTER_ONE_POLL)).toBeInTheDocument();
    expect(await fetchButton()).toBeEnabled();
  });

  it("says why a fetch failed, in the API's words", async () => {
    const failure: Problem = {
      kind: "upstream",
      detail: "The activity platform refused the personal key while listing activities.",
    };
    apiServer.use(
      http.post("/api/v1/fetches", () => HttpResponse.json(fetchJob(), { status: 202 })),
      http.get("/api/v1/fetches/f-1", () =>
        HttpResponse.json(fetchJob({ status: "failed", failure })),
      ),
    );

    openDaily();
    fireEvent.click(await fetchButton());

    expect(await screen.findByText(failure.detail)).toBeInTheDocument();
    expect(await fetchButton()).toBeEnabled();
  });

  it("shows the last fetch that ended without saying it runs or reading the activities again", async () => {
    let activityReads = 0;
    let saidRunning = false;
    apiServer.use(
      http.get("/api/v1/activities", () => {
        activityReads += 1;
        return HttpResponse.json(activityPage());
      }),
      http.get("/api/v1/fetches/latest", () =>
        HttpResponse.json(fetchJob({ status: "succeeded", result: FETCHED })),
      ),
      http.get("/api/v1/fetches/f-1", () => {
        saidRunning ||= screen.queryByText("Fetching activities.") !== null;
        return HttpResponse.json(fetchJob({ status: "succeeded", result: FETCHED }));
      }),
    );

    openDaily();

    expect(await screen.findByText(/Fetched 2 activities/)).toBeInTheDocument();
    expect(saidRunning).toBe(false);
    expect(activityReads).toBe(1);
  });

  it("reads the activities again when a fetch found running ends before its first read", async () => {
    let activityReads = 0;
    apiServer.use(
      http.get("/api/v1/activities", () => {
        activityReads += 1;
        return HttpResponse.json(activityPage());
      }),
      http.get("/api/v1/fetches/latest", () => HttpResponse.json(fetchJob({ status: "running" }))),
      http.get("/api/v1/fetches/f-1", () =>
        HttpResponse.json(fetchJob({ status: "succeeded", result: FETCHED })),
      ),
    );

    openDaily();

    expect(await screen.findByText(/Fetched 2 activities/)).toBeInTheDocument();
    await waitFor(() => {
      expect(activityReads).toBeGreaterThan(1);
    });
  });

  it("follows a fetch found running once the last fetch can be read again", async () => {
    const busy: Problem = { kind: "busy", detail: "The server is busy." };
    let latestReads = 0;
    apiServer.use(
      http.get("/api/v1/fetches/latest", () => {
        latestReads += 1;
        const isBusy = latestReads <= ATTEMPTS_OF_ONE_READ;
        return isBusy
          ? HttpResponse.json(busy, { status: 503 })
          : HttpResponse.json(fetchJob({ status: "running" }));
      }),
      http.get("/api/v1/fetches/f-1", () => HttpResponse.json(fetchJob({ status: "running" }))),
    );

    openDaily();

    expect(await screen.findByText("Fetching activities.", {}, AFTER_ONE_POLL)).toBeInTheDocument();
    expect(latestReads).toBeGreaterThan(ATTEMPTS_OF_ONE_READ);
    expect(screen.queryByText(busy.detail)).toBeNull();
    expect(await fetchButton()).toBeDisabled();
  });

  it("reads the last fetch again, saying nothing, when the server answered no problem", async () => {
    let latestReads = 0;
    apiServer.use(
      http.get("/api/v1/fetches/latest", () => {
        latestReads += 1;
        return new HttpResponse(null, { status: 502 });
      }),
    );

    openDaily();

    await waitFor(() => {
      expect(latestReads).toBeGreaterThan(1);
    }, AFTER_ONE_POLL);
    expect(screen.queryByText(/The server failed/)).toBeNull();
    expect(await fetchButton()).toBeEnabled();
  });

  it("shows only why a new fetch could not start once the last one could not be read", async () => {
    const broken: Problem = { kind: "internal", detail: "The server failed." };
    apiServer.use(
      http.get("/api/v1/fetches/latest", () => HttpResponse.json(broken, { status: 500 })),
      http.post("/api/v1/fetches", () => HttpResponse.json(BUSY_START, { status: 503 })),
    );

    openDaily();
    expect(await screen.findByText(broken.detail)).toBeInTheDocument();
    fireEvent.click(await fetchButton());

    expect(await screen.findByText(BUSY_START.detail)).toBeInTheDocument();
    expect(screen.queryByText(broken.detail)).toBeNull();
  });

  it("says why the last fetch cannot be read when it will not pass by itself", async () => {
    const broken: Problem = { kind: "internal", detail: "The server failed." };
    apiServer.use(
      http.get("/api/v1/fetches/latest", () => HttpResponse.json(broken, { status: 500 })),
    );

    openDaily();

    expect(await screen.findByText(broken.detail)).toBeInTheDocument();
    expect(await fetchButton()).toBeEnabled();
  });

  it("shows only why a new fetch could not start, not what the last one brought", async () => {
    let started = 0;
    apiServer.use(
      http.get("/api/v1/fetches/latest", () =>
        HttpResponse.json(fetchJob({ status: "succeeded", result: FETCHED })),
      ),
      http.post("/api/v1/fetches", () => {
        started += 1;
        return HttpResponse.json(BUSY_START, { status: 503 });
      }),
      http.get("/api/v1/fetches/f-1", () =>
        HttpResponse.json(fetchJob({ status: "succeeded", result: FETCHED })),
      ),
    );

    openDaily();
    expect(await screen.findByText(/Fetched 2 activities/)).toBeInTheDocument();
    fireEvent.click(await fetchButton());

    expect(await screen.findByText(BUSY_START.detail)).toBeInTheDocument();
    expect(started).toBe(1);
    expect(screen.queryByText(/Fetched 2 activities/)).toBeNull();
  });

  it("follows the fetch running on the server when a new one clashes with it", async () => {
    let activityReads = 0;
    let latestReads = 0;
    let jobReads = 0;
    apiServer.use(
      http.get("/api/v1/activities", () => {
        activityReads += 1;
        return HttpResponse.json(activityPage());
      }),
      http.get("/api/v1/fetches/latest", () => {
        latestReads += 1;
        const isFirst = latestReads === 1;
        return isFirst
          ? HttpResponse.json(NEVER_FETCHED, { status: 404 })
          : HttpResponse.json(fetchJob({ job_id: "f-2", status: "running" }));
      }),
      http.post("/api/v1/fetches", () => HttpResponse.json(CLASH, { status: 409 })),
      http.get("/api/v1/fetches/f-2", () => {
        jobReads += 1;
        const isDone = jobReads > 1;
        return HttpResponse.json(
          fetchJob({
            job_id: "f-2",
            ...(isDone ? { status: "succeeded", result: FETCHED } : { status: "running" }),
          }),
        );
      }),
    );

    openDaily();
    const button = await fetchButton();
    await waitFor(() => {
      expect(activityReads).toBe(1);
    });
    fireEvent.click(button);

    expect(await screen.findByText("Fetching activities.")).toBeInTheDocument();
    expect(screen.queryByText(CLASH.detail)).toBeNull();
    expect(await screen.findByText(/Fetched 2 activities/, {}, AFTER_ONE_POLL)).toBeInTheDocument();
    await waitFor(() => {
      expect(activityReads).toBeGreaterThan(1);
    });
  });

  it("follows the clashing fetch once a fetch started here ended", async () => {
    let started = 0;
    let clashReads = 0;
    let latestReads = 0;
    apiServer.use(
      http.get("/api/v1/fetches/latest", () => {
        latestReads += 1;
        const isFirst = latestReads === 1;
        return isFirst
          ? HttpResponse.json(NEVER_FETCHED, { status: 404 })
          : HttpResponse.json(fetchJob({ job_id: "f-2", status: "running" }));
      }),
      http.post("/api/v1/fetches", () => {
        started += 1;
        const isFirst = started === 1;
        return isFirst
          ? HttpResponse.json(fetchJob(), { status: 202 })
          : HttpResponse.json(CLASH, { status: 409 });
      }),
      http.get("/api/v1/fetches/f-1", () =>
        HttpResponse.json(fetchJob({ status: "succeeded", result: FETCHED })),
      ),
      http.get("/api/v1/fetches/f-2", () => {
        clashReads += 1;
        const isDone = clashReads > 1;
        return HttpResponse.json(
          fetchJob({
            job_id: "f-2",
            ...(isDone ? { status: "succeeded", result: FETCHED_ONE } : { status: "running" }),
          }),
        );
      }),
    );

    openDaily();
    fireEvent.click(await fetchButton());
    expect(await screen.findByText(/Fetched 2 activities/)).toBeInTheDocument();
    fireEvent.click(await fetchButton());

    expect(await screen.findByText("Fetching activities.")).toBeInTheDocument();
    expect(screen.queryByText(/Fetched 2 activities/)).toBeNull();
    expect(screen.queryByText(CLASH.detail)).toBeNull();
    expect(await fetchButton()).toBeDisabled();
    expect(await screen.findByText(/Fetched 1 activity/, {}, AFTER_ONE_POLL)).toBeInTheDocument();
  });

  it("reads the activities again when the clashing fetch already ended once it is found", async () => {
    let activityReads = 0;
    let latestReads = 0;
    apiServer.use(
      http.get("/api/v1/activities", () => {
        activityReads += 1;
        return HttpResponse.json(activityPage());
      }),
      http.get("/api/v1/fetches/latest", () => {
        latestReads += 1;
        const isFirst = latestReads === 1;
        return isFirst
          ? HttpResponse.json(NEVER_FETCHED, { status: 404 })
          : HttpResponse.json(fetchJob({ job_id: "f-2", status: "succeeded", result: FETCHED }));
      }),
      http.post("/api/v1/fetches", () => HttpResponse.json(CLASH, { status: 409 })),
      http.get("/api/v1/fetches/f-2", () =>
        HttpResponse.json(fetchJob({ job_id: "f-2", status: "succeeded", result: FETCHED })),
      ),
    );

    openDaily();
    const button = await fetchButton();
    await waitFor(() => {
      expect(activityReads).toBe(1);
    });
    fireEvent.click(button);

    expect(await screen.findByText(/Fetched 2 activities/)).toBeInTheDocument();
    expect(screen.queryByText(CLASH.detail)).toBeNull();
    await waitFor(() => {
      expect(activityReads).toBeGreaterThan(1);
    });
  });

  it("says why a new fetch clashed when no running fetch can be found", async () => {
    const broken: Problem = { kind: "internal", detail: "The server failed." };
    let latestReads = 0;
    apiServer.use(
      http.get("/api/v1/fetches/latest", () => {
        latestReads += 1;
        const isFirst = latestReads === 1;
        return isFirst
          ? HttpResponse.json(NEVER_FETCHED, { status: 404 })
          : HttpResponse.json(broken, { status: 500 });
      }),
      http.post("/api/v1/fetches", () => HttpResponse.json(CLASH, { status: 409 })),
    );

    openDaily();
    fireEvent.click(await fetchButton());

    expect(await screen.findByText(CLASH.detail)).toBeInTheDocument();
    expect(await fetchButton()).toBeEnabled();
  });

  it("still says the fetch runs while its job cannot be read for a passing reason", async () => {
    const away: Problem = { kind: "unavailable", detail: "A service is away." };
    let reads = 0;
    apiServer.use(
      http.post("/api/v1/fetches", () => HttpResponse.json(fetchJob(), { status: 202 })),
      http.get("/api/v1/fetches/f-1", () => {
        reads += 1;
        return HttpResponse.json(away, { status: 503 });
      }),
    );

    openDaily();
    fireEvent.click(await fetchButton());

    expect(await screen.findByText("Fetching activities.")).toBeInTheDocument();
    await waitFor(() => {
      expect(reads).toBe(ATTEMPTS_OF_ONE_READ);
    });
    expect(screen.getByText("Fetching activities.")).toBeInTheDocument();
    expect(screen.queryByText(STILL_TRYING)).toBeNull();
    expect(screen.queryByText(away.detail)).toBeNull();
    expect(await fetchButton()).toBeDisabled();
  });

  it("says a fetch found running is fetched, then that it cannot be reached, while its job fails", async () => {
    const away: Problem = { kind: "unavailable", detail: "A service is away." };
    apiServer.use(
      http.get("/api/v1/fetches/latest", () => HttpResponse.json(fetchJob({ status: "running" }))),
      http.get("/api/v1/fetches/f-1", () => HttpResponse.json(away, { status: 503 })),
    );

    openDaily();

    expect(await screen.findByText("Fetching activities.")).toBeInTheDocument();
    expect(await screen.findByText(STILL_TRYING, {}, AFTER_ONE_POLL)).toBeInTheDocument();
    expect(await fetchButton()).toBeDisabled();
  });

  it("says the coach cannot be reached once the fetch keeps failing for a passing reason", async () => {
    const away: Problem = { kind: "unavailable", detail: "A service is away." };
    apiServer.use(
      http.post("/api/v1/fetches", () => HttpResponse.json(fetchJob(), { status: 202 })),
      http.get("/api/v1/fetches/f-1", () => HttpResponse.json(away, { status: 503 })),
    );

    openDaily();
    fireEvent.click(await fetchButton());

    expect(await screen.findByText(STILL_TRYING, {}, AFTER_ONE_POLL)).toBeInTheDocument();
    expect(screen.getByText("Fetching activities.")).toBeInTheDocument();
    expect(screen.queryByText(away.detail)).toBeNull();
    expect(await fetchButton()).toBeDisabled();
  });

  it("says the coach cannot be reached while the last fetch keeps failing to be read", async () => {
    const busy: Problem = { kind: "busy", detail: "The server is busy." };
    apiServer.use(
      http.get("/api/v1/fetches/latest", () => HttpResponse.json(busy, { status: 503 })),
    );

    openDaily();

    expect(await screen.findByText(STILL_TRYING, {}, AFTER_ONE_POLL)).toBeInTheDocument();
    expect(screen.queryByText(busy.detail)).toBeNull();
    expect(await fetchButton()).toBeEnabled();
  });

  it("says nothing when no fetch was ever asked for", async () => {
    openDaily();

    expect(await fetchButton()).toBeEnabled();
    expect(screen.queryByText(/Fetched/)).toBeNull();
    expect(screen.queryByRole("alert")).toBeNull();
  });
});
