# CLAUDE.md

Claude Code は本ファイルを最優先の指示として実行すること。

## コマンド
- API ビルド（構文・型チェック）: `dotnet build src/Api`
- API テスト: `dotnet test src/Api.Tests`（xUnit）
- フロントエンド型チェック/ビルド: `cd src/Web && npm ci && npm run build`
- Agent 構文チェック: `cd src/Agent && python -m py_compile *.py`
- Agent テスト: `cd src/Agent && python -m pytest`（LLM/DB はモック）

## アーキテクチャの要点
- 3 サービス構成: .NET 10 Minimal API（`src/Api`）/ React フロント（`src/Web`）/ Python AI Agent（`src/Agent`）。
- AI 自然言語インターフェースは LangGraph + Text-to-SQL（`src/Agent/agent.py`）。発行する SQL は SELECT のみ許可、実行は AgentLog に監査記録する。
- オブジェクトストレージは LocalStack（AWS S3 互換）。`AWS__ServiceURL` の差し替えのみで本番 S3 へ移行可能。

## 規約

- C# は `dotnet format` でフォーマットを統一する。Nullable 参照型を有効にした前提で書く。
- ドメイン計算（税計算・受注ロジック）は `Services/TaxService.cs`・`OrderService.cs` に集約し、エンドポイントから切り離してテスト可能に保つ。
- 受注操作は「取り消し」と「登録」の2アクションに明示分離する。誤操作による不整合を避けるため、既存受注の直接修正処理は実装しない。
- Python Agent は Text-to-SQL で **SELECT 文のみ許可**。生成・実行した SQL は AgentLog に監査記録する。LLM・DB はテストではモックする。
- TypeScript は型を明示し、API レスポンスの型は `src/Web/src/types.ts` に集約する。
- **Nix 環境前提**: ホストは Nix 管理。`pip install` / `npm install -g` 等のグローバルインストールは禁止（環境を汚す）。標準で入っていないツールが要る場合のみ、使い捨てシェル `nix-shell -p {pkg} --run "..."` で実行する。
- `legacy/` は移行元 WinForms の参照用。変更しない。

## 検証手段
- PR 前の Agent 側確認は `dotnet build`/`dotnet test`、フロントの `npm run build`、Agent の `py_compile`/`pytest` まで。
- 動作確認（Docker 起動・ブラウザ確認・LocalStack）は user が Mac ローカルで実施。手順は PR の `## 検証手順` に記載する。

## 保証

公開している関数・メソッド・クラス・エンドポイントの、外部から観測できる振る舞いの約束は、それを守るテストの直前に `Guarantee: <英語の1文>` のコメントで書く。実DB・実LLM への接続を要する内部実装（Npgsql 直結の処理、Gemini API 呼び出しの本体など）は保証の対象外。一覧に載っていない振る舞いは約束ではなく、予告なく変わりうる。一覧 `docs/guarantees.md` は design-decisions.md 相当の文書と同格に扱う。

- 保証を追加・変更・廃止する前に、英文と日本語訳を Issue の保証節に置いて user の承認を受ける
- コメントを直したら `python3 .claude/scripts/guarantees.py list --write` で `docs/guarantees.md` を書き出す。一覧は手で直さない
- commit の前に `python3 .claude/scripts/guarantees.py changed` を実行し、出た既存の保証のうち承認に無いものは user に聞く

> 禁止・強制（docker / ssh / rsync / git push 等の遮断）は `.claude/settings.json` の deny で管理する。本ファイルには書かない。
