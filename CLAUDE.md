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
- The AI natural language interface is LangGraph + Text-to-SQL (`src/Agent/agent.py`). Only SELECT is allowed in the SQL it issues, and executions are recorded in AgentLog for audit.
- Object storage is LocalStack (AWS S3 compatible). It can move to production S3 just by swapping `AWS__ServiceURL`.

## Conventions

- Keep C# formatting uniform with `dotnet format`. Write on the premise that nullable reference types are enabled.
- Gather domain calculations (tax calculation, order logic) in `Services/TaxService.cs` and `OrderService.cs`, separate from the endpoints, to keep them testable.
- Separate order operations explicitly into the 2 actions "cancel" and "register". To avoid inconsistency from misoperation, do not implement direct modification of an existing order.
- The Python Agent allows **only SELECT statements** in Text-to-SQL. Generated and executed SQL is recorded in AgentLog for audit. Mock the LLM and DB in tests.
- In TypeScript, state types explicitly and gather the types of API responses in `src/Web/src/types.ts`.
- **A Nix environment is assumed**: the host is managed by Nix. Global installs such as `pip install` / `npm install -g` are prohibited (they pollute the environment). Only when a tool that is not installed by default is needed, run it in a disposable shell with `nix-shell -p {pkg} --run "..."`.
- `legacy/` is the WinForms app being migrated from, for reference. Do not change it.

## 検証手段
- Checks before a PR go up to `dotnet build`/`dotnet test`, `npm run build` for the frontend, and `py_compile`/`pytest` for the Agent.
- Checking the behavior (Docker startup, browser check, LocalStack) is done by the user locally on a Mac. Write the steps in `## 検証手順` of the PR.

## Guarantees

The promises on the externally observable behavior of the public functions, methods, classes and endpoints are written as a `Guarantee: <one English sentence>` comment right before the test that holds them. Internal implementation that needs a connection to a real DB or real LLM (processing tied directly to Npgsql, the Gemini API call itself, etc.) is outside the guarantees. Behavior not in the list is not a promise and may change without notice. The list `docs/guarantees.md` ranks equal to a document equivalent to design-decisions.md.

- Before adding, changing or removing a guarantee, put the English sentence and its Japanese translation in the issue's 保証 section and get the user's approval
- After editing the comments, regenerate `docs/guarantees.md` with `python3 .claude/scripts/guarantees.py list --write`. Do not edit the list by hand
- Before committing, run `python3 .claude/scripts/guarantees.py changed` and ask the user about any existing guarantee it reports that was not approved

> Prohibitions and enforcement (blocking of docker / ssh / rsync / git push etc.) are managed by deny in `.claude/settings.json`. Do not write them in this file.
