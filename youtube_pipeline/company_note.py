"""
company_note.py
YouTube の説明文に入れる会社の紹介文。文を直す時は、ここだけを直す。
（毎朝の投稿＝upload_youtube.py と、過去の動画＝add_company_note.py の両方が使う）
"""

COMPANY_NAME = "株式会社応援バトル"
COMPANY_LINES = [
    "🏢 株式会社応援バトル",
    "Claude Codeの導入と研修、AIO対策（LLMO対策）、AIセキュリティ対策を行う、東京都中央区の会社です。",
    "https://ouen-battle.com/",
]
COMPANY_NOTE = "\n".join(COMPANY_LINES)

MAX_CHARS = 5000  # YouTube の説明文の上限


def add_note(description: str):
    """1行目のすぐ下に紹介文を入れた文を返す。入れない時は None を返す。

    None になるのは、もう社名が入っている時と、入れると上限を超える時。
    元の文は1文字も削らない。
    """
    description = description or ""
    if COMPANY_NAME in description:
        return None
    first, sep, rest = description.partition("\n")
    if not first.strip():
        new = COMPANY_NOTE + ("\n\n" + description.strip("\n") if description.strip() else "")
    else:
        new = first + "\n\n" + COMPANY_NOTE + "\n" + (rest if rest.startswith("\n") else "\n" + rest if sep else "")
    if len(new) > MAX_CHARS:
        return None
    return new
