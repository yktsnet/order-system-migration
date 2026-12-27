# CLAUDE.md

Claude Code must follow this file as its highest-priority instructions.

## Commands
- API build (syntax and type check): `dotnet build src/Api`
- API test: `dotnet test src/Api.Tests` (xUnit)
- Frontend type check/build: `cd src/Web && npm ci && npm run build`
- Agent syntax check: `cd src/Agent && python -m py_compile *.py`
- Agent test: `cd src/Agent && python -m pytest` (LLM/DB are mocked)

## Architecture essentials
- 3 services: .NET 10 Minimal API (`src/Api`) / React frontend (`src/Web`) / Python AI Agent (`src/Agent`).
- The natural-language AI interface uses LangGraph + Text-to-SQL (`src/Agent/agent.py`). Only SELECT is allowed in the SQL it issues, and executions are recorded in AgentLog for audit.
- Object storage is LocalStack (AWS S3 compatible). Changing only `AWS__ServiceURL` moves it to production S3.

## Conventions

- Keep C# formatting uniform with `dotnet format`. Write code on the assumption that nullable reference types are enabled.
- Keep domain calculations (tax calculation, order logic) in `Services/TaxService.cs` and `OrderService.cs`, apart from the endpoints, so they stay testable.
- Keep order operations explicitly split into 2 actions, "cancel" and "register". To avoid inconsistencies caused by user error, do not implement direct modification of an existing order.
- The Python Agent allows **only SELECT statements** in Text-to-SQL. Generated and executed SQL is recorded in AgentLog for audit. Mock the LLM and DB in tests.
- In TypeScript, declare types explicitly and keep API response types in `src/Web/src/types.ts`.
- **Assume a Nix environment**: Nix manages the host. Global installs such as `pip install` / `npm install -g` are prohibited (they pollute the environment). Only when you need a tool that isn't installed by default, run it in a disposable shell with `nix-shell -p {pkg} --run "..."`.
- `legacy/` is the WinForms app being migrated from, for reference. Do not change it.

## 検証手段
- Before a PR, Claude's checks go only as far as `dotnet build`/`dotnet test`, `npm run build` for the frontend, and `py_compile`/`pytest` for the Agent.
- The user checks the behavior (Docker startup, browser, LocalStack) locally on a Mac. Write the steps under `## 検証手順` in the PR.

## Guarantees

Each promise about the externally observable behavior of a public function, method, class, or endpoint is written as a `Guarantee: <one English sentence>` comment right before the test that holds it. Internal implementation that needs a connection to a real DB or real LLM (such as processing tied directly to Npgsql and the Gemini API call itself) is outside the guarantees. Behavior not in the list is not a promise and may change without notice. The list, `docs/guarantees.md`, has the same standing as a document like design-decisions.md.

- Before adding, changing or removing a guarantee, put the English sentence and its Japanese translation in the issue's 保証 section and get the user's approval
- After editing the comments, regenerate `docs/guarantees.md` with `python3 .claude/scripts/guarantees.py list --write`. Do not edit the list by hand
- Before committing, run `python3 .claude/scripts/guarantees.py changed` and ask the user about any existing guarantee it reports that was not approved

> Prohibitions and enforcement (such as blocking docker / ssh / rsync / git push) are managed by the deny rules in `.claude/settings.json`. Do not write them in this file.
