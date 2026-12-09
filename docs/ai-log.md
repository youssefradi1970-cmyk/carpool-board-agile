# AI Log

Honest record of where AI tools were used in this project and how the output was checked.
**Every member must be able to explain the AI-assisted parts in their own words.**
Fill in the blanks (___) yourselves, and add a row each time you use AI.

| Date | Who | Tool | What I asked for | What it produced | How I verified it |
|------|-----|------|------------------|------------------|-------------------|
| 2026-12-05 | YRadi | Claude (Anthropic) | Starter Flask + SQLite project for the Commuter Carpool Board (routes, rules, templates, tests, Gherkin features, CI file, Dockerfile) | Full starter project that implements the 15 MVP stories | Ran the app and clicked through the passenger / driver / admin journeys; ran pytest, behave and flake8 (results: pytest 64 passed, coverage 85%, behave 9 scenarios passed, flake8 clean); read services.py and the tests and checked each rule against the acceptance criteria in docs/project/stories.md |
| 2026-12-07 | YRadi | Claude (Anthropic) | Help with Jira: epics, stories, story points, sprints, velocity chart, sprint review and retro texts | Story texts, sprint goals, a step-by-step Jira guide, review and retro drafts | We created everything in Jira ourselves, checked each story against the app, and edited the review and retro texts to match what really happened |

## What we changed or fixed after the AI output
- We built the Jira space, epics, stories and sprints by hand, and rewrote story titles that were too short.
- We wrote stories US-20 and US-21 from real user feedback that we collected ourselves.

## Things the AI got wrong or we had to correct
- The first Jira steps left all sprints open at the same time, so the velocity chart was empty. We completed the sprints one by one to fix it.
- The AI suggested changing the code for US-20 and US-21. We decided not to, and left them in Sprint 5 as To Do.

## Our rule for using AI
- We read and run everything before committing it, and we only commit code we can explain.
