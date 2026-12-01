"""
prepare_dialogue.py
news.txt を読み込み、記号や英単語を整えた上で Claude API で「2人の掛け合い形式」に変換する。
出力: output/dialogue.json
"""

import os
import re
import json
import sys


def clean_text(text: str) -> str:
    """markdown記号・URL・HTMLタグなど読み上げに不適切な文字を除去"""
    # markdown
    text = re.sub(r"\*+", "", text)
    text = re.sub(r"#+\s*", "", text)
    text = re.sub(r"`+", "", text)
    text = re.sub(r"_{2,}", "", text)
    text = re.sub(r"~~", "", text)
    text = re.sub(r">\s*", "", text)
    text = re.sub(r"-{3,}", "", text)
    # markdownリンク [text](url) → text
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    # HTMLタグ
    text = re.sub(r"<[^>]+>", "", text)
    # URL
    text = re.sub(r"https?://\S+", "", text)
    # 連続する空白・改行
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r"[ \t]+", " ", text)
    return text.strip()


def convert_to_dialogue(text: str) -> dict:
    api_key = os.environ.get("ANTHROPIC_API_KEY", "")
    if not api_key:
        print("[エラー] ANTHROPIC_API_KEY が設定されていません")
        sys.exit(1)

    try:
        import anthropic
    except ImportError:
        print("[エラー] anthropic がインストールされていません: pip install anthropic")
        sys.exit(1)

    # 🔴2026-12-01: claude-sonnet-4-5 は 2026-11-30 で提供終了（この日から要約が3回とも失敗した）→ claude-sonnet-5-5 へ。
    # 5.5 は答えの前に thinking の部分が付く事がある＝先頭でなく種類（text）で選ぶ。thinking も max_tokens に数えるので 16000。
    # 考えすぎて遅くならないよう effort は low（extra_body＝SDK の版に左右されない渡し方）。
    model = os.environ.get("CLAUDE_MODEL", "claude-sonnet-5-5")
    # 🔴2026-08-20: タイムアウト未指定だと待ち続けてハングするため、3分で切る（上と同じ理由）
    client = anthropic.Anthropic(api_key=api_key, timeout=180.0, max_retries=1)

    prompt = f"""あなたはAIニュース番組の構成作家です。
以下のニュース原稿を、テンポの良い「2人キャスターの掛け合い形式」に書き直してください。

【話者設定】
- キャスターA = Aoi：メインキャスター・29歳・落ち着いた知的な大人女性・ニュースの主軸を正確に伝える・専門用語にも詳しい
- キャスターB = Hina：サブキャスター・24歳の新卒ビジネス女子・明るく素直・視聴者の代弁者として「それって何ですか？」と素直に質問する役

【番組コンセプト】
通勤中の20〜30代IT男性が、毎朝3分でAIニュースを聴きながら**1日1つAI用語を覚えられる**学習型ニュース番組。

【厳守ルール】
1. 全体を「トピック」に分ける（1ニュース = 1トピック）
2. 各トピックに 15文字以内の短いタイトルを付ける
3. アップテンポで歯切れよく、1セリフは80文字以内
4. 英単語・略語は読み方をカタカナで併記
   例: OpenAI → オープンAI / ChatGPT → チャットGPT / GPT-5 → ジーピーティーファイブ
5. 記号（: * # 〜 など）は一切使わず、自然な口語のみ
6. 【★最重要】数字・日付は必ず日本語の自然な読み方の文字に置換すること
   - 日付: 「5月1日」→「ごがつ ついたち」「5/1」→「ごがつ ついたち」
   - 「5月12日」→「ごがつ じゅうににち」
   - 年: 「2026年」→「にせんにじゅうろくねん」
   - 「2026/5/10」→「にせんにじゅうろくねん ごがつ とおか」
   - 数字単独: 「1000人」→「せんにん」「1.5倍」→「いってんごばい」
   - 「100億円」→「ひゃくおくえん」「3割」→「さんわり」
   - 半角数字をそのまま残すと音声が「ゼロゴーゼロイチ」のように一文字ずつ読んでしまうので、ぜったいに数字をひらがなまたは漢数字で書く
   - 数字の混じった製品名（GPT-5など）はカタカナ読みで（ジーピーティーファイブ）
7. 冒頭に明るいオープニング、最後にクロージングを入れる
8. 【重要】「今日は〇月〇日です」「本日〇月〇日」のような**具体的な日付の発言は一切入れない**
   - 日付に依存せず、いつ見ても自然な台本にする

【★オープニングの構成（必ず以下を含める）】
オープニングは6〜8セリフ程度で以下の要素を**自然に**入れること：
1) 元気な挨拶（「みなさんおはようございます！」など）
2) 番組紹介（「毎日AIニュースです」）
3) **チャンネル登録の呼びかけ**（「まだ登録されていない方は、ぜひチャンネル登録お願いします」）
4) **高評価のお願い**（「動画が役立ったら高評価ボタンも嬉しいです」）
5) **コメントの呼びかけ＋返信宣言**（「コメントもお待ちしてます。いただいたコメントには可能な限りお返しします」）
6) 今日も最新情報を、という導入

オープニング例：
- A:「みなさんおはようございます！毎日AIニュースです」
- B:「このチャンネルではAIの最新情報を毎朝コンパクトにお届けしています」
- A:「まだチャンネル登録されていない方は、ぜひ登録ボタンお願いします」
- B:「動画が役に立ったら高評価もすごく励みになります！」
- A:「そしてコメントもお待ちしています。いただいたものには可能な限りお返ししますので、お気軽にどうぞ」
- B:「それでは今日も注目のAIニュース、見ていきましょう！」

【★クロージングの構成（軽めに）】
クロージングは2〜4セリフ程度で：
1) 「以上、本日のAIニュースでした」
2) **軽く再度お願い**（「もしよろしければチャンネル登録と高評価お願いします」）
3) コメント・明日への期待
4) 「また明日お会いしましょう！」

【★最重要：AI用語学習コーナー】
全トピックの中から、**最も重要なAI関連用語を1つだけ**ピックアップしてください。
そのトピック内で、以下のような「自然な掛け合い」を必ず入れてください：

  Aoi: 「（ニュース文脈で用語を使う）例えば、〇〇とAPIで連携できるようになって…」
  Hina: 「ちょっと待ってください、APIって何ですか？私もよく聞くんですけど…」
  Aoi: 「いい質問ですね。APIっていうのは、〇〇のことなんです。例えば…」
  Hina: 「なるほど！〇〇ってことですね。よく分かりました！」
  Aoi: 「そうなんです。これを覚えておくと、今後のニュースもグッと理解しやすくなりますよ」

ポイント：
- Hina の質問は自然な驚き・素直さを表現（「えーっと」「なんとなくわかるんですけど」など）
- Aoi の解説は20〜30代男性向けに、専門的すぎず、でも本質を突く
- 解説後は「これは覚えておくと得です」のような視聴者へのメッセージで締める
- 用語選定基準：その日のニュースで複数回出てくる or 今後も使う重要語

【出力形式】
以下のJSONのみを出力。説明文・前置き・コードブロックは一切不要。

{{
  "opening": [
    {{"speaker": "A", "text": "..."}},
    {{"speaker": "B", "text": "..."}}
  ],
  "topics": [
    {{
      "title": "短いタイトル",
      "lines": [
        {{"speaker": "A", "text": "..."}},
        {{"speaker": "B", "text": "..."}}
      ]
    }}
  ],
  "closing": [
    {{"speaker": "A", "text": "..."}},
    {{"speaker": "B", "text": "..."}}
  ]
}}

【元のニュース原稿】
{text}
"""

    print(f"[Claude] {model} でダイアログ変換中...")
    response = client.messages.create(
        model=model,
        max_tokens=16000,
        messages=[{"role": "user", "content": prompt}],
        extra_body={"output_config": {"effort": "low"}},
    )

    raw = "".join(b.text for b in response.content if getattr(b, "type", "") == "text").strip()
    # コードブロックを削除
    raw = re.sub(r"^```(?:json)?\s*", "", raw)
    raw = re.sub(r"\s*```$", "", raw)
    # 最初の { から最後の } までを取り出し
    m = re.search(r"\{.*\}", raw, re.DOTALL)
    if not m:
        print(f"[エラー] Claude応答からJSONが取れません:\n{raw[:500]}")
        sys.exit(1)
    try:
        return json.loads(m.group(0))
    except json.JSONDecodeError as e:
        print(f"[エラー] JSONパース失敗: {e}\n応答先頭: {raw[:500]}")
        sys.exit(1)


def main() -> None:
    text_path = os.environ.get("NEWS_TEXT_PATH", "output/news.txt")
    out_path  = os.environ.get("DIALOGUE_JSON_PATH", "output/dialogue.json")

    if not os.path.exists(text_path):
        print(f"[エラー] {text_path} が見つかりません")
        sys.exit(1)

    with open(text_path, encoding="utf-8") as f:
        raw = f.read()

    cleaned = clean_text(raw)
    print(f"[クリーニング] {len(raw)}文字 → {len(cleaned)}文字")

    dialogue = convert_to_dialogue(cleaned)

    n_topics = len(dialogue.get("topics", []))
    n_lines  = len(dialogue.get("opening", [])) + len(dialogue.get("closing", []))
    n_lines += sum(len(t.get("lines", [])) for t in dialogue.get("topics", []))
    print(f"[ダイアログ生成完了] {n_topics}トピック / {n_lines}セリフ")

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(dialogue, f, ensure_ascii=False, indent=2)
    print(f"[保存] {out_path}")


if __name__ == "__main__":
    main()
