# Definition of Done (team agreement)

A story is **Done** only when all of these are true:

- [ ] Every acceptance criterion of the story is met and demonstrated to the Product Owner.
- [ ] Business rules are covered by unit tests in `tests/` (written test-first where possible).
- [ ] Gherkin scenario added/updated in `features/` for stories that carry a key rule.
- [ ] `flake8` reports no problems and `pytest` + `behave` pass locally.
- [ ] Work is merged through a pull request that at least one other member reviewed.
- [ ] CI is green on `main`.
- [ ] README updated if setup or usage changed.
- [ ] The Jira issue is moved to Done and the PO accepted it in the Sprint Review.
