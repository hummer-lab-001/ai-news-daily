import copy, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "youtube_pipeline"))
import add_company_note as m
from company_note import COMPANY_NAME, COMPANY_NOTE, add_note


def video(i, title="【AIニュース】題 | 2026年12月01日", desc="1行目\n\n本文", privacy="public"):
    return {"id": f"v{i}", "status": {"privacyStatus": privacy},
            "snippet": {"title": title, "description": desc, "categoryId": "28", "tags": ["AI"],
                        "defaultLanguage": "ja", "defaultAudioLanguage": "ja", "channelId": "c"}}


class Call:
    def __init__(self, fn): self.execute = fn


class Fake:
    """送らなかった物は消える、という YouTube の動きをまねる"""
    def __init__(self, vs, fail=False): self.vs, self.fail, self.updates = {v["id"]: v for v in vs}, fail, 0
    def channels(self): return self
    def playlistItems(self): return self
    def videos(self): return self
    def list(self, part, mine=None, playlistId=None, maxResults=None, pageToken=None, id=None):
        if mine: return Call(lambda: {"items": [{"snippet": {"title": "t"}, "contentDetails": {"relatedPlaylists": {"uploads": "u"}}}]})
        if playlistId:
            ids, s = list(self.vs), int(pageToken or 0)
            r = {"items": [{"contentDetails": {"videoId": x}} for x in ids[s:s + 50]]}
            if s + 50 < len(ids): r["nextPageToken"] = str(s + 50)
            return Call(lambda: r)
        return Call(lambda: {"items": [copy.deepcopy(self.vs[x]) for x in id.split(",")]})
    def update(self, part, body):
        def go():
            if self.fail: raise RuntimeError("x")
            self.updates += 1
            self.vs[body["id"]]["snippet"] = dict(body["snippet"])
        return Call(go)


def run(fake, mode, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path); monkeypatch.setenv("MODE", mode); m.main(fake)


def test_add_note():
    assert add_note("1行目\n\n本文") == "1行目\n\n" + COMPANY_NOTE + "\n\n本文"
    assert add_note("1行だけ") == "1行だけ\n\n" + COMPANY_NOTE + "\n"
    assert add_note("") == COMPANY_NOTE
    assert add_note(add_note("a\nb")) is None
    assert add_note("あ" * 4990) is None


def test_modes(tmp_path, monkeypatch):
    vs = [video(i) for i in range(160)] + [video(900, privacy="private"), video(901, title="別の動画")]
    before = copy.deepcopy(vs); f = Fake(vs)
    run(f, "check", tmp_path, monkeypatch); assert f.updates == 0
    run(f, "one", tmp_path, monkeypatch); assert f.updates == 1
    run(f, "all", tmp_path, monkeypatch); assert f.updates == 151
    run(f, "all", tmp_path, monkeypatch); assert f.updates == 160
    run(f, "all", tmp_path, monkeypatch); assert f.updates == 160
    for b in before[:160]:
        s = f.vs[b["id"]]["snippet"]
        assert s["description"].count(COMPANY_NOTE) == 1
        assert all(s[k] == b["snippet"][k] for k in m.KEEP)
    assert f.vs["v900"] == before[160] and f.vs["v901"] == before[161]


def test_stops_on_failure(tmp_path, monkeypatch):
    import pytest
    with pytest.raises(SystemExit): run(Fake([video(1), video(2)], fail=True), "all", tmp_path, monkeypatch)


class Slow(Fake):
    """書き換えた直後の2回は前の値を返し、タグは並べ替えて返す"""
    stale = None
    def list(self, part, id=None, **kw):
        if id and self.stale and self.stale[1] > 0:
            old, n = self.stale; self.stale = (old, n - 1)
            return Call(lambda: {"items": [copy.deepcopy(old)]})
        return super().list(part, id=id, **kw)
    def update(self, part, body):
        def go():
            old = copy.deepcopy(self.vs[body["id"]])
            Fake.update(self, part, body).execute()
            self.vs[body["id"]]["snippet"]["tags"] = sorted(body["snippet"]["tags"])
            self.stale = (old, 2)
        return Call(go)


def test_waits_for_youtube(tmp_path, monkeypatch):
    m.time.sleep = lambda s: None
    v = video(1); v["snippet"]["tags"] = ["B", "A"]
    f = Slow([v]); run(f, "one", tmp_path, monkeypatch); assert f.updates == 1


def test_still_catches_real_loss(tmp_path, monkeypatch):
    import pytest
    m.time.sleep = lambda s: None
    class Lose(Fake):
        def update(self, part, body):
            body["snippet"].pop("tags"); return super().update(part, body)
    f = Lose([video(1), video(2)])
    with pytest.raises(SystemExit): run(f, "all", tmp_path, monkeypatch)
    assert f.updates == 1
