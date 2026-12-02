"""이미 저장한 드라마 결과(analyzer.json 3.4.0 header.characters · highlights)를 DramaEpisode.faces · highlights 로 옮긴다.

3.5.0 부터 얼굴 · 추천 장면은 analyzer.json 밖(faces.json · highlights.json)이라, 다시 저장할 때 인물이 그대로인지
DramaEpisode.faces 와 비교한다. 비어 있으면 바뀐 것으로 보고 사람이 고친 얼굴 매칭(Face)까지 지우므로 먼저 채워 둔다.
"""

from django.db import migrations


def forward(apps, schema_editor):
    Video = apps.get_model("matches", "Video")
    DramaEpisode = apps.get_model("drama", "DramaEpisode")
    for v in Video.objects.filter(genre="drama"):
        h = (v.results or {}).get("header") or {}
        if not h.get("characters") and not h.get("highlights"):
            continue
        ep, _ = DramaEpisode.objects.get_or_create(video=v)
        ep.faces = h.get("characters") or []
        ep.highlights = h.get("highlights") or []
        ep.save(update_fields=["faces", "highlights"])


class Migration(migrations.Migration):
    dependencies = [
        ("drama", "0004_dramaepisode_faces_dramaepisode_highlights"),
        ("matches", "0024_video_transitions"),
    ]

    operations = [migrations.RunPython(forward, migrations.RunPython.noop)]
