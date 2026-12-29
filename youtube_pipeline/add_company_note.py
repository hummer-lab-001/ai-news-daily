"""
add_company_note.py
もう公開している動画の説明文に、会社の紹介文を足す（手で動かした時だけ動く）。

守っている事
- 直すのは説明文だけ。題名・タグ・分類・言葉の設定は、読んだ物をそのまま送り返す
- 公開中で、題名が「【AIニュース】」で始まる動画だけ。非公開・限定公開は触らず、題名も記録に出さない
- もう社名が入っている動画は飛ばす＝何回動かしても二重に入らない
- 直す前の説明文を output/description_backup.json に残す（元に戻せるように）
- 直した後に読み直して、入った事と、ほかが変わっていない事を確かめる

環境変数: MODE = check（数えるだけ） / one（1本だけ直す） / all（全部直す）
"""

import json
import os
import sys

from company_note import COMPANY_NAME, add_note

TITLE_HEAD = "【AIニュース】"
MAX_PER_RUN = 150  # 1本の書き換えで50。1日の枠 10,000 のうち 7,500 までにする
KEEP = ("title", "categoryId", "tags", "defaultLanguage", "defaultAudioLanguage")
BACKUP_PATH = "output/description_backup.json"


def list_video_ids(youtube):
    me = youtube.channels().list(part="contentDetails,snippet", mine=True).execute()
    channel = me["items"][0]
    print(f"[チャンネル] {channel['snippet']['title']}")
    playlist = channel["contentDetails"]["relatedPlaylists"]["uploads"]
    ids, token = [], None
    while True:
        res = youtube.playlistItems().list(
            part="contentDetails", playlistId=playlist, maxResults=50, pageToken=token
        ).execute()
        ids += [i["contentDetails"]["videoId"] for i in res.get("items", [])]
        token = res.get("nextPageToken")
        if not token:
            return ids


def read_videos(youtube, ids):
    out = []
    for n in range(0, len(ids), 50):
        res = youtube.videos().list(part="snippet,status", id=",".join(ids[n:n + 50])).execute()
        out += res.get("items", [])
    return out


def pick(videos):
    """直す動画と、飛ばした数を返す"""
    todo, count = [], {"もう入っている": 0, "対象ではない": 0, "長すぎて入らない": 0}
    for v in videos:
        s = v["snippet"]
        if v.get("status", {}).get("privacyStatus") != "public" or not s["title"].startswith(TITLE_HEAD):
            count["対象ではない"] += 1
        elif COMPANY_NAME in s.get("description", ""):
            count["もう入っている"] += 1
        else:
            new = add_note(s.get("description", ""))
            if new is None:
                count["長すぎて入らない"] += 1
            else:
                todo.append((v, new))
    return todo, count


def make_body(video, new_description):
    # 送らなかった物は YouTube 側で消えるので、読んだ値を必ず付ける
    s = video["snippet"]
    snippet = {k: s[k] for k in KEEP if k in s}
    snippet["description"] = new_description
    return {"id": video["id"], "snippet": snippet}


def main(youtube=None):
    mode = os.environ.get("MODE", "check")
    if mode not in ("check", "one", "all"):
        print(f"[エラー] MODE が違います: {mode}")
        sys.exit(1)
    if youtube is None:
        from googleapiclient.discovery import build
        from upload_youtube import get_credentials
        youtube = build("youtube", "v3", credentials=get_credentials())

    videos = read_videos(youtube, list_video_ids(youtube))
    todo, count = pick(videos)
    print(f"[数] 全部 {len(videos)} 本 / これから入れる {len(todo)} 本 / " +
          " / ".join(f"{k} {n} 本" for k, n in count.items()))
    if mode == "check" or not todo:
        if todo:
            print("[見本] 1本目は、こうなります\n" + todo[0][0]["snippet"]["title"] + "\n" + todo[0][1][:500])
        print("[完了] 何も書き換えていません")
        return

    batch = todo[:1] if mode == "one" else todo[:MAX_PER_RUN]
    os.makedirs(os.path.dirname(BACKUP_PATH), exist_ok=True)
    with open(BACKUP_PATH, "w", encoding="utf-8") as f:
        json.dump([{"id": v["id"], "snippet": {k: v["snippet"].get(k) for k in KEEP + ("description",)}}
                   for v, _ in batch], f, ensure_ascii=False, indent=1)

    done, bad = 0, 0
    for video, new in batch:
        url = f"https://youtube.com/watch?v={video['id']}"
        try:
            youtube.videos().update(part="snippet", body=make_body(video, new)).execute()
            after = read_videos(youtube, [video["id"]])[0]["snippet"]
            same = all(after.get(k) == video["snippet"].get(k) for k in KEEP)
            if COMPANY_NAME not in after.get("description", "") or not same:
                raise RuntimeError("読み直したら、思った形になっていません")
            done += 1
            print(f"  OK {url}")
        except Exception as e:
            bad += 1
            print(f"  [失敗] {url} {e}")
            if done == 0 or bad >= 3:
                print("[中止] 続けて失敗しないように、ここで止めます")
                break
    print(f"[結果] 入れた {done} 本 / 失敗 {bad} 本 / 残り {len(todo) - done} 本")
    if bad:
        sys.exit(1)


if __name__ == "__main__":
    main()
