"""LoL 경기 이벤트·추천 장면 /games/{id}/events (스펙 14번)."""

from django.test import TestCase

from domain.common.models import Video
from domain.esport.models import LolGame

EVENTS = [
    {"id": 1, "type": "kill", "team": "blue", "team_name": "T1", "start_sec": 100.0, "end_sec": 100.0,
     "value_before": 0, "value_after": 1, "game_time": "03:23",
     "players": {"killer": ["Doran"], "victims": ["Bin"]}, "line_ids": [1], "evidence": []},
    {"id": 2, "type": "kill", "team": "red", "team_name": "BLG", "start_sec": 105.0, "end_sec": 105.0,
     "value_before": 0, "value_after": 1, "game_time": "03:30",
     "players": {"killer": ["Xun"], "victims": ["Doran"]}, "line_ids": [], "evidence": []},
    {"id": 3, "type": "tower", "team": "red", "team_name": "BLG", "start_sec": 2.0, "end_sec": 4.0,
     "value_before": 0, "value_after": 1, "game_time": None, "players": {}, "line_ids": [], "evidence": []},
]
LINES = [{"id": 1, "start_sec": 97.0, "end_sec": 99.0, "speaker": None, "language": "ko", "text": "캐리아 들어갑니다"},
         {"id": 2, "start_sec": 300.0, "end_sec": 302.0, "speaker": None, "language": "ko", "text": "구간 밖"}]


def stage(name, result, created_at="2026-11-20T00:00:00Z"):
    return {"schema_version": 1, "stage": name, "episode": "t", "created_at": created_at, "params": {}, "result": result}

CLIPS = [
    {"event_id": 11, "t": 1320.5, "game_time": "15:10", "type": "kill", "team": "red", "killer": "red_jungle",
     "victims": ["blue_bot"], "assists": [], "tags": [], "area": "mid_lane", "start_sec": 1314.0, "end_sec": 1324.0,
     "on_screen": "live", "scene": "c4", "replay": {"start_sec": 1370.7, "end_sec": 1405.5, "cuts": ["cut-45"]},
     "score": {"blue": 3, "red": 4}},
    {"event_id": 12, "t": 1327.7, "game_time": "15:17", "type": "kill", "team": "blue", "killer": "blue_support",
     "victims": ["red_jungle"], "assists": ["blue_bot"], "tags": [], "start_sec": 1323.1, "end_sec": 1330.7,
     "on_screen": "live", "scene": "c4", "replay": None, "score": {"blue": 4, "red": 4}},
    {"event_id": 14, "t": 1452.0, "game_time": "17:22", "type": "tower", "team": "red", "killer": None,
     "start_sec": 1449.4, "end_sec": 1458.1, "on_screen": "live", "scene": None, "replay": None},
]
PLAYERS = {"red_jungle": {"team": "HLE", "name": "Kanavi", "champion": "나피리"},
           "blue_bot": {"team": "GEN", "name": "Ruler", "champion": "루시안"},
           "blue_support": {"team": "GEN", "name": "Duro", "champion": "밀리오"}}


class EventsTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.v = Video.objects.create(
            title="세트", work_name="t", duration=200.0, analyze_status="done",
            results={"asr": stage("asr", {"lines": LINES}),
                     "timeline": stage("timeline", {"events": EVENTS, "teams": {"blue": "T1", "red": "BLG"}})})


    def test_events_and_clip(self):
        body = self.client.get(f"/games/{self.v.id}/events").json()
        events = {e["id"]: e for e in body["events"]}
        self.assertEqual(sorted(events), [1, 2, 3])  # 거르지 않고 전부
        self.assertEqual(events[1]["clip"], {"start_sec": 94.0, "end_sec": 104.0})
        self.assertEqual(events[3]["clip"]["start_sec"], 0.0)  # 영상 시작 앞으로 나가지 않음
        self.assertEqual(body["scenes"], [])  # shorts 단계 결과 없음
        empty = Video.objects.create(title="빈", work_name="empty")
        self.assertEqual(self.client.get(f"/games/{empty.id}/events").status_code, 404)


class EventsClipsTest(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.v = Video.objects.create(
            title="결승", work_name="g", duration=2000.0, analyze_status="done",
            results={"timeline": stage("timeline", {"events": EVENTS}),
                     "context": stage("context", {"players": PLAYERS}),
                     "shorts": stage("shorts", {"candidates": [{"id": "c4", "cuts": ["cut-40", "cut-41"], "start_sec": 1308.1,
                                                                "end_sec": 1342.2, "duration_sec": 34.1, "rank": 1,
                                                                "title": "듀로의 즉시 복수", "titles": ["듀로의 즉시 복수"],
                                                                "clip_start_sec": 1313.5, "clip_end_sec": 1336.5,
                                                                "source": "llm", "warnings": []}],
                                                "clips": CLIPS})})

    def test_events_from_clips_and_scenes(self):
        body = self.client.get(f"/games/{self.v.id}/events").json()
        ev = body["events"][0]
        self.assertEqual((ev["id"], ev["clip"], ev["killer"]["name"], ev["victims"][0]["champion"]),
                         (11, {"start_sec": 1314.0, "end_sec": 1324.0}, "Kanavi", "루시안"))
        self.assertEqual(ev["replay"]["cuts"], ["cut-45"])
        self.assertEqual([(s["id"], [e["id"] for e in s["events"]], s["title"], s["clip"]) for s in body["scenes"]],
                         [("c4", [11, 12], "듀로의 즉시 복수", {"start_sec": 1313.5, "end_sec": 1336.5})])
