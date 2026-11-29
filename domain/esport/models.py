"""LoL 중계 전용 모델: 경기 정보(Video 와 1:1)와 선수 이름 사전."""
from django.db import models

from domain.common.models import Video


class LolGame(models.Model):
    """LoL 세트 영상의 경기 정보. op.gg 경기 번호·세트는 영상 등록 때 받고, header 는 analyzer header 단계 결과."""

    video = models.OneToOneField(Video, on_delete=models.CASCADE, primary_key=True, related_name="lol")
    opgg_match = models.PositiveIntegerField(null=True, blank=True)  # op.gg 경기 번호 (analyzer header 단계에 넘김)
    set_number = models.PositiveIntegerField(null=True, blank=True)  # 세트 번호
    header = models.JSONField(default=dict, blank=True)  # analyzer work/header.json 의 result (경기 기본 정보)

    @classmethod
    def of(cls, video: Video) -> "LolGame":
        """영상의 경기 정보. 없으면 빈 값 (저장 안 함)."""
        return getattr(video, "lol", None) or cls(video=video)


class Player(models.Model):
    """선수 이름 사전: 영어 이름(op.gg·header) → 한국어 표기. 숏폼 자막을 만들 때 바꿔 쓴다 (Faker → 페이커).

    내용은 코드(domain/esport/lol/lck/players_ko.py)가 기준이고 sync_players 가 넣는다 (손으로 고치지 않음).
    name 은 대소문자를 가리지 않고 찾는다. name_ko 가 비어 있으면 영어 그대로 쓴다.
    """

    name = models.CharField(max_length=50, unique=True)      # Faker
    name_ko = models.CharField(max_length=50, blank=True)    # 페이커
    team = models.CharField(max_length=20, blank=True)       # 참고용 (T1)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["team", "name"]
        db_table = "matches_player"  # 예전 matches 앱에서 옮김

    def __str__(self):
        return f"{self.name} → {self.name_ko or '?'}"

    @staticmethod
    def ko_map() -> dict[str, str]:
        """{영어 이름 소문자: 한국어} (한국어가 있는 것만)."""
        return {p.name.lower(): p.name_ko for p in Player.objects.exclude(name_ko="")}
